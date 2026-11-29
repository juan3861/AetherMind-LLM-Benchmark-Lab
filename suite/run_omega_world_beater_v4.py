# -*- coding: utf-8 -*-
"""
AETHERMIND — OMEGA WORLD-BEATER ARENA v4
Caca ao #1 Mundial (> 98 pts) em Staging Fisico C:\AetherMind_Staging_C
- Fila Tier-1 MoE 30B-35B-A3B (apenas 3B ativos em Xeon 10c mmap + KV q8_0 + ngram/MTP)
- Omega-RLM v4 com <think> profundo destravado para TODOS os modelos >= 6.0 t/s (sem trava de 12 t/s!)
- Contexto 4096, Opus Baseline 1024 tok/180s, 3 turnos reais de reparo formal com reescrita limpa no Turno 3
- Governador Anti-Travamento estrito em tempo real + reserva obrigatoria >= 15.0 GiB livres em C:\
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

ROTOR_ROOT = Path(r"F:\rotor-llm")
if str(ROTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ROTOR_ROOT))

import run_autonomous_lambda_battery as base
from run_omega_breakthrough_arena import (
    BELOW_NORMAL_PRIORITY_CLASS,
    C_REAL_STAGING_DIR,
    SERVER_NEW,
    check_ast_and_func,
    cleanup_all_staging,
    extract_required_func_name,
    pick_best_staging_dir,
)

PORT = 8089
BASE_URL = f"http://127.0.0.1:{PORT}"
HF = base.HF

PROOF_V4 = Path(r"F:\data\proof_omega_world_beater_v4.json")
LOG_V4 = Path(r"F:\data\omega_world_beater_v4.log")
SERVER_LOG_V4 = Path(r"F:\data\omega_world_beater_server_v4.log")


class _MEMSTAT(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def olog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    LOG_V4.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_V4, "a", encoding="utf-8") as f:
        f.write(line + "\n")


class SystemSafetyGovernorV4:
    """Monitora RAM, Commit Charge, C:\\ livre e Jitter do SO em tempo real para MoEs mmap ate 22 GiB."""

    WARN_COMMIT_GIB = 1.65
    CRIT_COMMIT_GIB = 1.45
    RECOVER_COMMIT_GIB = 2.80
    WARN_RAM_GIB = 2.50
    CRIT_RAM_GIB = 1.50
    RECOVER_RAM_GIB = 5.50
    WARN_JITTER_MS = 260.0
    CRIT_JITTER_MS = 850.0

    def __init__(self) -> None:
        self.light_mode: bool = False
        self.skip_heavy_above_gib: float = 22.0
        self.events: list[str] = []

    def sample_telemetry(self) -> dict[str, float]:
        m = _MEMSTAT()
        m.dwLength = ctypes.sizeof(_MEMSTAT)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        t0 = time.perf_counter()
        time.sleep(0.040)
        jitter_ms = round(max(0.0, (time.perf_counter() - t0 - 0.040) * 1000.0), 1)
        return {
            "ram_free_gib": round(m.ullAvailPhys / (1024**3), 2),
            "commit_free_gib": round(m.ullAvailPageFile / (1024**3), 2),
            "ram_load_pct": float(m.dwMemoryLoad),
            "jitter_ms": jitter_ms,
        }

    def format_status(self, tel: dict[str, float] | None = None) -> str:
        t = tel or self.sample_telemetry()
        mode = "LEVE(CPU -t 4 mmap)" if self.light_mode else "MESTRE-MOE(Xeon 10c 0x5555500 mmap c=4096)"
        return (
            f"[TELEMETRIA] Modo={mode} | RAM_Livre={t['ram_free_gib']:.2f} GiB ({t['ram_load_pct']:.0f}%) | "
            f"Commit_Livre={t['commit_free_gib']:.2f} GiB | Jitter_SO={t['jitter_ms']:.1f} ms"
        )

    def evaluate_before_model(self, cand: dict[str, Any]) -> bool:
        for attempt in range(5):
            t = self.sample_telemetry()
            if (
                t["commit_free_gib"] >= self.RECOVER_COMMIT_GIB
                and t["ram_free_gib"] >= self.RECOVER_RAM_GIB
                and t["jitter_ms"] < 120.0
            ):
                if self.light_mode or self.skip_heavy_above_gib < 22.0:
                    olog(
                        f"  [+] [GOVERNADOR RECUPERADO] Memoria normalizada "
                        f"(Commit={t['commit_free_gib']:.2f}GiB, RAM={t['ram_free_gib']:.2f}GiB). Restaurando Modo MESTRE-MOE!"
                    )
                self.light_mode = False
                self.skip_heavy_above_gib = 22.0
                return True
            if t["commit_free_gib"] >= self.WARN_COMMIT_GIB and t["ram_free_gib"] >= self.WARN_RAM_GIB:
                self.light_mode = True
                self.skip_heavy_above_gib = 22.0
                return cand["size_gb"] <= self.skip_heavy_above_gib
            if attempt < 4:
                olog(
                    f"  [*] [GOVERNADOR ESPERA {attempt+1}/4] Commit={t['commit_free_gib']:.2f}GiB, "
                    f"RAM={t['ram_free_gib']:.2f}GiB — aguardando 5s para Windows liberar memoria..."
                )
                time.sleep(5.0)

        self.light_mode = True
        self.skip_heavy_above_gib = 22.0
        t = self.sample_telemetry()
        if (
            t["commit_free_gib"] < self.CRIT_COMMIT_GIB + 0.25
            or t["ram_free_gib"] < self.CRIT_RAM_GIB
            or cand["size_gb"] > self.skip_heavy_above_gib
        ):
            olog(
                f"  [!] [GOVERNADOR PRE-CHECK] Pulando {cand['name']} ({cand['size_gb']} GiB) SEM baixar "
                f"(Commit={t['commit_free_gib']:.2f}GiB, RAM={t['ram_free_gib']:.2f}GiB)."
            )
            return False
        return True

    def check_health(self, context: str, log_always: bool = False, booting: bool = False) -> str:
        t = self.sample_telemetry()
        if log_always:
            olog(f"  {self.format_status(t)} [{context}]")

        # Windows hospeda apenas ~2.64 GiB de pagefile em E:, logo modelos MoE 30B-35B mmap reservam ~3.5-4.0 GiB
        # de Commit transitorio por 3-5s durante load com 8-12+ GiB de RAM fisica livre e Jitter < 1ms.
        if booting and t["ram_free_gib"] >= 6.0 and t["jitter_ms"] < 150.0:
            eff_crit_commit = 0.20
        elif t["ram_free_gib"] >= 5.0 and t["jitter_ms"] < 220.0:
            eff_crit_commit = 0.45
        else:
            eff_crit_commit = self.CRIT_COMMIT_GIB

        # Modelos mmap 13-20 GiB mantem o arquivo mapeado em cache/WorkingSet reduzindo ullAvailPhys para 0.3-2.5 GiB
        # com Commit_Livre = 8-14 GiB e Jitter < 1ms. So abortar por RAM fisica se Commit/Jitter tambem pressionarem.
        eff_crit_ram = 0.25 if (t["commit_free_gib"] >= 3.0 and t["jitter_ms"] < 180.0) else self.CRIT_RAM_GIB
        eff_warn_ram = 0.45 if (t["commit_free_gib"] >= 4.0 and t["jitter_ms"] < 120.0) else self.WARN_RAM_GIB

        if (
            t["commit_free_gib"] < eff_crit_commit
            or t["ram_free_gib"] < eff_crit_ram
            or t["jitter_ms"] > self.CRIT_JITTER_MS
        ):
            time.sleep(0.6)
            t2 = self.sample_telemetry()
            if booting and t2["ram_free_gib"] >= 6.0 and t2["jitter_ms"] < 150.0:
                eff2 = 0.20
            elif t2["ram_free_gib"] >= 5.0 and t2["jitter_ms"] < 220.0:
                eff2 = 0.45
            else:
                eff2 = self.CRIT_COMMIT_GIB
            eff2_ram = 0.25 if (t2["commit_free_gib"] >= 3.0 and t2["jitter_ms"] < 180.0) else self.CRIT_RAM_GIB
            if (
                t2["commit_free_gib"] < eff2
                or t2["ram_free_gib"] < eff2_ram
                or t2["jitter_ms"] > self.CRIT_JITTER_MS
            ):
                msg = (
                    f"[DISJUNTOR CRITICO ANTI-TRAVAMENTO] ({context}) "
                    f"Commit={t2['commit_free_gib']:.2f}GiB, RAM={t2['ram_free_gib']:.2f}GiB, Jitter={t2['jitter_ms']:.1f}ms! "
                    f"Suspendendo teste na hora e ativando MODO LEVE!"
                )
                olog(f"  [!!!] {msg}")
                self.events.append(msg)
                self.light_mode = True
                self.skip_heavy_above_gib = 22.0
                base.kill_llama()
                time.sleep(10.0)
                return "ABORT_CRITICAL"

        if not booting and not self.light_mode and (
            (t["commit_free_gib"] < 0.60 if t["ram_free_gib"] >= 6.0 else t["commit_free_gib"] < self.WARN_COMMIT_GIB)
            or t["ram_free_gib"] < eff_warn_ram
            or t["jitter_ms"] > self.WARN_JITTER_MS
        ):
            msg = (
                f"[CAUTELA -> MESTRIA-10C] ({context}) Pressao moderada "
                f"(Commit={t['commit_free_gib']:.2f}GiB, RAM={t['ram_free_gib']:.2f}GiB, Jitter={t['jitter_ms']:.1f}ms). "
                f"Mantendo MESTRE-MOE 10c c/ <think>!"
            )
            olog(f"  [!] {msg}")
            self.events.append(msg)
            # v4.2: pressao de RAM fisica por mmap NAO derruba para MODO LEVE; apenas o disjuntor critico ativa light_mode.
            return "STEP_DOWN"

        if self.light_mode:
            time.sleep(0.35)
        return "OK"


GOVERNOR = SystemSafetyGovernorV4()

WORLD_BEATER_QUEUE: list[dict[str, Any]] = [
    {
        "id": "v4_qwen36_35b_a3b_opus47_apex_mtp_imini_rlm4",
        "phase": "Phase 5 World-Beater #0a (APEX-MTP I-Mini Baseline-Run)",
        "name": "Qwen3.6-35B-A3B-Claude-4.7-Opus-APEX-MTP [Omega-v4]",
        "quant": "I-Mini",
        "size_gb": 13.29,
        "params": "35B-A3B MoE",
        "has_mtp": True,
        "thinking": True,
        "is_qwen": True,
        "source_type": "hf_download",
        "url": f"{HF}/mudler/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled-APEX-MTP-GGUF/resolve/main/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled-APEX-MTP-I-Mini.gguf",
        "note": "Registro concluido (88 pts @ 11.38 t/s em MODO LEVE sem T2/T3 <think>)",
    },
    {
        "id": "v4_yoyo_v2_30b_a3b_opus46_i1_iq3m_rlm4",
        "phase": "Phase 5 World-Beater #0b (YOYO-V2 IQ3_M c/ Omega-RLM v4 <think>)",
        "name": "Qwen3-30B-A3B-YOYO-V2-Claude-4.6-Opus [Omega-v4]",
        "quant": "i1-IQ3_M",
        "size_gb": 12.58,
        "params": "30B-A3B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": True,
        "source_type": "hf_download",
        "url": f"{HF}/mradermacher/Qwen3-30B-A3B-YOYO-V2-Claude-4.6-Opus-High-INSTRUCT-i1-GGUF/resolve/main/Qwen3-30B-A3B-YOYO-V2-Claude-4.6-Opus-High-INSTRUCT.i1-IQ3_M.gguf",
        "note": "Atual #3 (97 pts sem think/RLM v4) em reteste Omega-RLM v4 3 turnos + <think>",
    },
    {
        "id": "v4_qwen36_35b_a3b_opus47_apex_mtp_imini_rlm4_r2",
        "phase": "Phase 5 World-Beater #1 (APEX-MTP I-Mini v4.2: budget=768 + c=4096)",
        "name": "Qwen3.6-35B-A3B-Claude-4.7-Opus-APEX-MTP [Omega-v4.2]",
        "quant": "I-Mini",
        "size_gb": 13.29,
        "params": "35B-A3B MoE",
        "has_mtp": True,
        "thinking": True,
        "is_qwen": True,
        "source_type": "hf_download",
        "url": f"{HF}/mudler/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled-APEX-MTP-GGUF/resolve/main/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled-APEX-MTP-I-Mini.gguf",
        "note": "APEX-MTP 35B-A3B (11.38 t/s, 38/39 + 5/10 zero-shot) c/ --reasoning-budget 768 + DP/LRU fix p/ superar 98 pts",
    },
    {
        "id": "v4_gemma4_26b_a4b_opus_apex_imini",
        "phase": "Phase 5 World-Beater #2 (Gemma-4-26B-A4B Claude Opus APEX I-Mini)",
        "name": "gemma-4-26B-A4B-it-Claude-Opus-Distill-APEX",
        "quant": "I-Mini",
        "size_gb": 12.09,
        "params": "26B-A4B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": False,
        "source_type": "hf_download",
        "url": f"{HF}/mudler/gemma-4-26B-A4B-it-Claude-Opus-Distill-APEX-GGUF/resolve/main/gemma-4-26B-A4B-Claude-Distill-APEX-I-Mini.gguf",
        "note": "Arquitetura Gemma-4 MoE (26B total / 4B ativos) destilada do Claude Opus — sucessor direto do campeao Gemma4-12B (98 pts)",
    },
    {
        "id": "v4_gpt_oss_20b_opus45_i1_iq4xs",
        "phase": "Phase 5 World-Beater #3 (GPT-OSS-20B Claude 4.5 Opus Heretic i1-IQ4_XS)",
        "name": "OpenAI-gpt-oss-20B-Claude-4.5-Opus-Heretic-i1",
        "quant": "i1-IQ4_XS",
        "size_gb": 11.27,
        "params": "21B-A3.6B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": False,
        "source_type": "hf_download",
        "url": f"{HF}/mradermacher/OpenAI-gpt-oss-20B-Claude-4.5-Opus-Heretic-Uncensored-i1-GGUF/resolve/main/OpenAI-gpt-oss-20B-Claude-4.5-Opus-Heretic-Uncensored.i1-IQ4_XS.gguf",
        "note": "Arquitetura GPT-OSS-20B (base do #2 mundial 97 pts) destilada Claude 4.5 Opus c/ imatrix + RLM v4.2",
    },
    {
        "id": "v4_glm47_flash_opus45_v2_i1_iq3xs",
        "phase": "Phase 5 World-Beater #4 (GLM-4.7-Flash Claude Opus 4.5 v2 i1-IQ3_XS)",
        "name": "GLM-4.7-Flash-Claude-Opus-4.5-High-Reasoning-Distill-v2",
        "quant": "i1-IQ3_XS",
        "size_gb": 11.50,
        "params": "30B-A3B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": False,
        "source_type": "hf_download",
        "url": f"{HF}/mradermacher/GLM-4.7-Flash-Claude-Opus-4.5-High-Reasoning-Distill-v2-heretic-i1-GGUF/resolve/main/GLM-4.7-Flash-Claude-Opus-4.5-High-Reasoning-Distill-v2-heretic.i1-IQ3_XS.gguf",
        "note": "Arquitetura GLM-4.7-Flash (pedido do Mestre Ruan) destilada Claude Opus 4.5 v2 c/ imatrix, 100% CPU mmap",
    },
    {
        "id": "v4_gemma4_26b_a4b_opus47_q3km",
        "phase": "Phase 5 World-Beater #5 (Gemma-4-26B-A4B Opus 4.7 Q3_K_M)",
        "name": "gemma-4-26b-a4b-opus-4.7-distilled",
        "quant": "Q3_K_M",
        "size_gb": 12.37,
        "params": "26B-A4B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": False,
        "source_type": "hf_download",
        "url": f"{HF}/glyphsoftware/gemma-4-26b-a4b-opus-4.7-distilled-gguf/resolve/main/gemma-4-26b-a4b-opus-4.7-distilled.Q3_K_M.gguf",
        "note": "Gemma-4-26B-A4B destilada do Claude Opus 4.7 em Q3_K_M (12.37 GiB) + RLM v4.2",
    },
    {
        "id": "v4_qwen36_35b_a3b_opus47_i1_iq3xs_13g",
        "phase": "Phase 5 World-Beater #6 (Qwen3.6-35B-A3B Opus 4.7 i1-IQ3_XS 13.49 GiB)",
        "name": "Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled",
        "quant": "i1-IQ3_XS",
        "size_gb": 13.49,
        "params": "35B-A3B MoE",
        "has_mtp": False,
        "thinking": True,
        "is_qwen": True,
        "source_type": "hf_download",
        "url": f"{HF}/mradermacher/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled-i1-GGUF/resolve/main/Qwen3.6-35B-A3B-Claude-4.7-Opus-Reasoning-Distilled.i1-IQ3_XS.gguf",
        "note": "iMatrix i1-IQ3_XS (13.49 GiB ideal p/ RAM fisica) da destilacao Qwen3.6-35B-A3B Claude 4.7 Opus",
    },
]


def safe_cpu_mmap_env() -> dict[str, str]:
    env = os.environ.copy()
    env["LLAMA_ARG_REPACK"] = "0"
    env["LLAMA_ARG_LOAD_MODE"] = "mmap"
    env["VK_LOADER_LAYERS_DISABLE"] = "~all~"
    env["DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1"] = "1"
    env.pop("GGML_VK_FORCE_MMVQ", None)
    return env


def save_v4(data: dict[str, Any]) -> None:
    PROOF_V4.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROOF_V4.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(PROOF_V4)


def build_moe_profiles(model_path: Path, cand: dict[str, Any], force_light: bool = False) -> list[tuple[str, list[str], dict[str, str]]]:
    light = force_light or GOVERNOR.light_mode
    env_cpu = safe_cpu_mmap_env()
    thr = 4 if light else 10
    tb = 4 if light else 12
    aff = "0x5500" if light else "0x5555500"
    ctx = 3072 if light else 4096

    def base_args() -> list[str]:
        return [
            str(SERVER_NEW), "-m", str(model_path),
            "--host", "127.0.0.1", "--port", str(PORT),
            "--device", "none", "-ngl", "0",
            "--load-mode", "mmap", "--no-repack", "-cram", "0",
            "-t", str(thr), "-tb", str(tb), "-C", aff,
            "-c", str(ctx), "-np", "1", "-fa", "1", "--fit", "off",
            "-ctk", "q8_0", "-ctv", "q8_0", "-b", "256", "-ub", "128",
            "--cache-reuse", "256", "--poll", "0", "--prio", "-1",
            "--reasoning-budget", "768", "--metrics", "--jinja",
        ]

    if light:
        return [(
            "MODO LEVE CPU MoE mmap (-t 4 -C 0x5500 KV q8_0 c=3072 + ngram-mod)",
            base_args() + ["--spec-type", "ngram-mod"],
            env_cpu,
        )]

    profiles: list[tuple[str, list[str], dict[str, str]]] = []
    # v4.1: GPU RX 580 desligada por padrao (LiveKernelEvent 141 = timeouts de GPU recorrentes no Windows).
    if cand.get("rx580_moe_hybrid") and os.environ.get("AETHER_ALLOW_GPU") == "1":
        vk_env = safe_cpu_mmap_env()
        vk_env["GGML_VK_FORCE_MMVQ"] = "1"
        vk_env["AMD_VULKAN_FORCE_GPU_MEMORY_PRIORITY"] = "1"
        profiles.append((
            "MASTER RX580+CPU MoE Hybrid (-ngl 18 + MMVQ KV q8_0 -t 10 0x5555500 c=4096)",
            [
                str(SERVER_NEW), "-m", str(model_path),
                "--host", "127.0.0.1", "--port", str(PORT),
                "--device", "Vulkan0", "-ngl", "18",
                "--load-mode", "mmap", "--no-repack", "-cram", "0",
                "-t", str(thr), "-tb", str(tb), "-C", aff,
                "-c", str(ctx), "-np", "1", "-fa", "1", "--fit", "off",
                "-ctk", "q8_0", "-ctv", "q8_0", "-b", "256", "-ub", "128",
                "--cache-reuse", "256", "--poll", "0", "--prio", "-1",
                "--reasoning-budget", "768", "--spec-type", "ngram-mod", "--metrics", "--jinja",
            ],
            vk_env,
        ))
    profiles.append((
        "CPU 10c MoE mmap (-t 10 -tb 12 0x5555500 KV q8_0 c=4096 + ngram-mod)",
        base_args() + ["--spec-type", "ngram-mod"],
        env_cpu,
    ))
    if cand.get("has_mtp"):
        profiles.append((
            "CPU 10c MoE mmap + MTP (-t 10 -tb 12 0x5555500 KV q8_0 c=4096 draft-mtp n=2)",
            base_args() + ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"],
            env_cpu,
        ))
    return profiles


def boot_single_profile(lbl: str, cmd: list[str], env: dict[str, str], timeout_s: float = 150.0) -> tuple[subprocess.Popen[str] | None, float]:
    base.kill_llama()
    for _ in range(8):
        tel_pre = GOVERNOR.sample_telemetry()
        if tel_pre["commit_free_gib"] >= 4.10:
            break
        olog(f"  [*] Aguardando estabilizacao de Commit pre-boot (Commit={tel_pre['commit_free_gib']:.2f}GiB)...")
        time.sleep(3.0)
    if GOVERNOR.check_health(f"Pre-Boot {lbl[:35]}", log_always=True, booting=True) == "ABORT_CRITICAL":
        return None, 0.0

    flog = open(SERVER_LOG_V4, "w", encoding="utf-8")
    t0 = time.time()
    proc = subprocess.Popen(
        cmd, env=env, stdout=flog, stderr=subprocess.STDOUT, text=True,
        creationflags=BELOW_NORMAL_PRIORITY_CLASS,
    )
    last_tel = t0
    last_log = t0
    while time.time() - t0 < timeout_s:
        if proc.poll() is not None:
            return None, 0.0
        now = time.time()
        if now - last_tel >= 1.5:
            last_tel = now
            do_log = (now - last_log >= 4.5)
            if do_log:
                last_log = now
            if GOVERNOR.check_health("Durante Boot", log_always=do_log, booting=True) == "ABORT_CRITICAL":
                base.kill_llama()
                return None, 0.0
        try:
            with urllib.request.urlopen(f"{BASE_URL}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    GOVERNOR.check_health("Pos-Boot ONLINE", log_always=True, booting=False)
                    return proc, round(time.time() - t0, 2)
        except Exception:
            time.sleep(0.35)
    base.kill_llama()
    return None, 0.0


def probe_chat_speed(is_qwen_tpl: bool) -> dict[str, Any]:
    prompts = [
        "Escreva em Python apenas uma funcao `busca_binaria(arr, alvo)` iterativa dentro de ```python```.",
        "Escreva em Python apenas uma funcao `merge_sort(lista)` recursiva limpa dentro de ```python```.",
    ]
    tgs: list[float] = []
    pps: list[float] = []
    for p in prompts:
        if GOVERNOR.check_health("Speed Probe") == "ABORT_CRITICAL":
            return {"tg": 0.0, "pp": 0.0, "corrupted": True, "aborted_safety": True}
        body: dict[str, Any] = {
            "messages": [{"role": "user", "content": p}],
            "temperature": 0.0,
            "max_tokens": 384,
            "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "low"},
        }
        req = urllib.request.Request(
            f"{BASE_URL}/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=110.0) as r:
                data = json.loads(r.read().decode("utf-8"))
            el = max(0.01, time.perf_counter() - t0)
            msg = data["choices"][0]["message"]
            txt = (msg.get("content") or "").strip() or (msg.get("reasoning_content") or "").strip()
            if not txt or (len(txt) >= 12 and len(set(txt)) <= 4):
                return {"tg": 0.0, "pp": 0.0, "corrupted": True}
            tim = data.get("timings", {})
            tg = float(tim.get("predicted_per_second", 0.0))
            pp = float(tim.get("prompt_per_second", 0.0))
            comp_toks = int(data.get("usage", {}).get("completion_tokens", 0))
            wall_tg = comp_toks / el if comp_toks > 0 else 0.0
            tgs.append(max(tg, wall_tg))
            if pp > 0:
                pps.append(pp)
        except Exception as e:
            olog(f"      [probe warn] {e}")
            return {"tg": 0.0, "pp": 0.0, "corrupted": True}
    return {
        "tg": round(sum(tgs) / max(1, len(tgs)), 2),
        "pp": round(sum(pps) / max(1, len(pps)), 2) if pps else 0.0,
        "corrupted": False,
    }


def select_fastest_moe_server(model_path: Path, cand: dict[str, Any]) -> tuple[subprocess.Popen[str] | None, float, str, dict[str, float], list[dict[str, Any]]]:
    is_qwen = bool(cand.get("is_qwen", True))
    profiles = build_moe_profiles(model_path, cand)
    tested: list[dict[str, Any]] = []
    best_tuple: tuple[str, list[str], dict[str, str]] | None = None
    best_spd = {"tg": 0.0, "pp": 0.0}

    for idx, (lbl, cmd, env) in enumerate(profiles):
        olog(f"  [*] Testando perfil MoE [{idx+1}/{len(profiles)}]: {lbl}...")
        proc, boot_s = boot_single_profile(lbl, cmd, env)
        if proc is None:
            olog("      -> NAO SUBIU / SUSPENSO PELO GOVERNADOR")
            tested.append({"profile": lbl, "boot_ok": False, "tg": 0.0, "pp": 0.0})
            if GOVERNOR.light_mode:
                break
            continue
        spd = probe_chat_speed(is_qwen_tpl=is_qwen)
        base.kill_llama()
        if spd.get("aborted_safety"):
            tested.append({"profile": lbl, "boot_ok": True, "aborted_safety": True, "tg": 0.0, "pp": 0.0})
            break
        if spd["corrupted"] or spd["tg"] <= 0:
            olog("      -> SAIDA INVALIDA / CORROMPIDA")
            tested.append({"profile": lbl, "boot_ok": True, "corrupted": True, "tg": 0.0, "pp": 0.0})
            continue
        olog(f"      -> APROVADO! TG={spd['tg']:.2f} t/s | PP={spd['pp']:.2f} t/s (boot {boot_s}s)")
        tested.append({"profile": lbl, "boot_ok": True, "tg": spd["tg"], "pp": spd["pp"], "boot_s": boot_s})
        if spd["tg"] > best_spd["tg"]:
            best_spd = {"tg": spd["tg"], "pp": spd["pp"]}
            best_tuple = (lbl, cmd, env)

    if best_tuple is None and GOVERNOR.light_mode and cand["size_gb"] <= GOVERNOR.skip_heavy_above_gib:
        light_profs = build_moe_profiles(model_path, cand, force_light=True)
        lbl, cmd, env = light_profs[0]
        olog(f"  [*] Tentando recuperacao em {lbl}...")
        proc, boot_s = boot_single_profile(lbl, cmd, env)
        if proc is not None:
            spd = probe_chat_speed(is_qwen_tpl=is_qwen)
            base.kill_llama()
            if not spd["corrupted"] and spd["tg"] > 0:
                best_tuple = (lbl, cmd, env)
                best_spd = {"tg": spd["tg"], "pp": spd["pp"]}

    if best_tuple is None:
        return None, 0.0, "NONE", {"tg": 0.0, "pp": 0.0}, tested

    win_lbl, win_cmd, win_env = best_tuple
    olog(f"  [+] CONFIGURACAO VENCEDORA MOE: {win_lbl} ({best_spd['tg']:.2f} t/s)")
    proc, boot_s = boot_single_profile(win_lbl, win_cmd, win_env)
    return proc, boot_s, win_lbl, best_spd, tested


def extract_clean_text(raw: str) -> str:
    txt = str(raw or "")
    for pat in (
        r"<think>.*?</think>",
        r"^.*?</think>",
        r"<\|thought\|>.*?<\|thought\|>",
        r"^.*?<\|thought\|>",
        r"<\|channel>thought.*?<channel\|>",
        r"^.*?<channel\|>",
    ):
        txt = re.sub(pat, "", txt, flags=re.DOTALL)
    return base.extract_text_after_think(txt)


def clean_model_code(raw: str) -> str:
    return base.clean_python_code(extract_clean_text(raw))


def chat_call_v4(
    messages: list[dict[str, str]],
    max_tokens: int = 1024,
    temperature: float = 0.0,
    disable_thinking_qwen: bool = False,
    is_qwen: bool = True,
    timeout_s: float = 180.0,
) -> tuple[str, int, float, float]:
    body: dict[str, Any] = {"messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if disable_thinking_qwen:
        body["chat_template_kwargs"] = {"enable_thinking": False, "reasoning_effort": "low"}
    elif is_qwen:
        body["chat_template_kwargs"] = {"enable_thinking": True}
    req = urllib.request.Request(
        f"{BASE_URL}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    el = max(0.01, time.perf_counter() - t0)
    msg = data["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    if not content:
        content = (msg.get("reasoning_content") or "").strip()
    comp_toks = int(data.get("usage", {}).get("completion_tokens", 0))
    tg = float(data.get("timings", {}).get("predicted_per_second", 0.0))
    if comp_toks <= 0 and tg > 0:
        comp_toks = int(tg * el)
    return content, comp_toks, el, tg


def omega_rlm_v4_repair_code(
    prompt: str,
    prev_code: str,
    error_feedback: str,
    req_func: str | None,
    is_qwen: bool,
    assertions: list[str] | None = None,
    area_validator: Any = None,
) -> tuple[str, bool, int, float, str]:
    """
    Omega-RLM v4.2 (3 Estagios c/ --reasoning-budget 768 e diagnostico de Timeout/AST):
    - Turn 1: reparo formal rapido sem thinking (1280 tok, 180s)
    - Turn 2: raciocinio profundo <think> limitado pelo budget (1920 tok, temp 0.15, 300s)
    - Turn 3: reescrita limpa do zero evitando o contraexemplo/timeout do Turn 2 (1920 tok, temp 0.25, 300s)
    """
    clean_p = prompt.replace("/no_think", "").strip()
    sig_rule = f"A função DEVE se chamar exatamente `{req_func}`." if req_func else "Mantenha a assinatura exata pedida."
    total_toks = 0
    total_secs = 0.0
    cur_code = prev_code
    cur_err = error_feedback

    turns: list[dict[str, Any]] = [
        {"turn": 1, "disable_think": True, "max_tok": 1280, "temp": 0.0, "timeout": 180.0, "fresh_rewrite": False},
    ]
    if not GOVERNOR.light_mode:
        turns.extend([
            {"turn": 2, "disable_think": False, "max_tok": 1920, "temp": 0.15, "timeout": 300.0, "fresh_rewrite": False},
            {"turn": 3, "disable_think": False, "max_tok": 1920, "temp": 0.25, "timeout": 300.0, "fresh_rewrite": True},
        ])

    for cfg in turns:
        tnum = cfg["turn"]
        if GOVERNOR.check_health(f"RLM4 Code T{tnum}") == "ABORT_CRITICAL":
            raise RuntimeError("SUSPENDED_SAFETY_GUARD")
        deep_hint = (
            "Pense de forma concisa dentro de <think> nos invariantes, complexidade de tempo/espaço e todos os casos de borda antes de responder. "
            if not cfg["disable_think"] else ""
        )
        algo_diag = ""
        if "Timeout excedido" in cur_err:
            algo_diag = (
                "\nATENCAO CRITICA DE COMPLEXIDADE: A tentativa anterior travou ou estourou 8s! "
                "PROIBIDO usar backtracking exponencial, recursao sem memoizacao ou laco `while` sem avanco garantido de indice. "
                "Use Programacao Dinamica bottom-up (tabela O(N*M)) ou `@functools.lru_cache(None)` estritamente polinomial em estados finitos."
            )
        elif "Codigo vazio" in cur_err or "SyntaxError" in cur_err:
            algo_diag = (
                "\nATENCAO DE FORMATO: A tentativa anterior retornou codigo vazio ou sintaxe incompleta. "
                "Emita imediatamente a funcao Python completa e auto-contida dentro de ```python ... ``` sem truncar o final."
            )

        sys_msg = (
            "Você é um sintetizador formal de algoritmos Python de nível olímpico. "
            f"{deep_hint}"
            "Ao final, entregue código Python válido, auto-contido e completo dentro de um bloco ```python ... ```."
        )
        if cfg["fresh_rewrite"]:
            user_msg = (
                f"Problema:\n{clean_p}\n\n"
                f"A tentativa anterior falhou no verificador formal com:\n{cur_err}{algo_diag}\n\n"
                f"Código anterior rejeitado (NÃO repita a mesma lógica defeituosa):\n```python\n{cur_code[:1300]}\n```\n\n"
                f"Instrução: REESCREVA a solução limpa DO ZERO com estratégia algorítmica sólida, garantindo evitar explicitamente a falha acima.\n"
                f"Regras:\n1. {sig_rule}\n2. Inclua todos os imports necessários dentro do módulo (ex.: heapq, math, collections, functools).\n3. Entregue apenas a solução final em ```python ... ```."
            )
        else:
            user_msg = (
                f"Problema:\n{clean_p}\n\n"
                f"Código anterior com defeito:\n```python\n{cur_code[:1400]}\n```\n\n"
                f"Falha detectada pelo verificador formal:\n{cur_err}{algo_diag}\n\n"
                f"Regras:\n1. {sig_rule}\n2. Corrija todos os casos de borda e complexidade.\n3. Entregue a solução final em ```python ... ```."
            )
        raw, toks, el, _ = chat_call_v4(
            messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
            max_tokens=cfg["max_tok"],
            temperature=cfg["temp"],
            disable_thinking_qwen=cfg["disable_think"],
            is_qwen=is_qwen,
            timeout_s=cfg["timeout"],
        )
        total_toks += toks
        total_secs += el
        cand_code = clean_model_code(raw)
        ast_ok, ast_msg = check_ast_and_func(cand_code, req_func)
        if not ast_ok:
            cur_code = cand_code
            cur_err = ast_msg
            continue
        if assertions is not None:
            ver = base.formal_verifier.verify_python_code(cand_code, assertions, timeout_s=8.0)
            if ver.passed:
                return cand_code, True, total_toks, total_secs, "OK"
            cur_code = cand_code
            cur_err = ver.counterexample or ver.details or "Falha formal"
        elif area_validator is not None:
            cleaned_raw = extract_clean_text(raw)
            if base.eval_area_validator(area_validator, cleaned_raw, is_code=True):
                return cand_code, True, total_toks, total_secs, "OK"
            cur_code = cand_code
            cur_err = "Saida reprovada no validador funcional da area."
    return cur_code, False, total_toks, total_secs, cur_err


def omega_rlm_v4_repair_text(prompt: str, prev_out: str, area_validator: Any, is_qwen: bool) -> tuple[str, bool, int, float]:
    """Turn 1 sem thinking + Turn 2 com <think> limitado (1536 tok, 180s) para fechar 39/39 nas 13 Areas."""
    clean_p = prompt.replace("/no_think", "").strip()
    total_toks = 0
    total_secs = 0.0
    cur_out = prev_out
    turns = [{"turn": 1, "disable_think": True, "max_tok": 896, "temp": 0.0, "timeout": 120.0}]
    if not GOVERNOR.light_mode:
        turns.append({"turn": 2, "disable_think": False, "max_tok": 1536, "temp": 0.1, "timeout": 180.0})

    for cfg in turns:
        tnum = cfg["turn"]
        if GOVERNOR.check_health(f"RLM4 Text T{tnum}") == "ABORT_CRITICAL":
            raise RuntimeError("SUSPENDED_SAFETY_GUARD")
        raw, toks, el, _ = chat_call_v4(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Raciocine com rigor matemático passo a passo antes de responder e siga estritamente o formato, JSON, chaves e cálculos exigidos."
                        if not cfg["disable_think"]
                        else "Siga estritamente o formato, JSON, chaves e cálculos exigidos, sem texto extra."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Enunciado:\n{clean_p}\n\nResposta anterior reprovada:\n{cur_out[:800]}\n\nRefaça conferindo todas as restrições e entregue APENAS a resposta final exata.",
                },
            ],
            max_tokens=cfg["max_tok"],
            temperature=cfg["temp"],
            disable_thinking_qwen=cfg["disable_think"],
            is_qwen=is_qwen,
            timeout_s=cfg["timeout"],
        )
        total_toks += toks
        total_secs += el
        cleaned_raw = extract_clean_text(raw)
        if base.eval_area_validator(area_validator, cleaned_raw, is_code=False) or base.eval_area_validator(area_validator, raw, is_code=False):
            return cleaned_raw or raw, True, total_toks, total_secs
        cur_out = cleaned_raw
    return cur_out, False, total_toks, total_secs


def run_world_beater_candidate(cand: dict[str, Any], model_path: Path) -> dict[str, Any]:
    name = cand["name"]
    quant = cand["quant"]
    size_gb = round(model_path.stat().st_size / (1024**3), 2)
    is_qwen = bool(cand.get("is_qwen", True))

    if size_gb > GOVERNOR.skip_heavy_above_gib:
        olog(f"  [GOVERNADOR] Pulando modelo pesado ({size_gb} GiB > limite {GOVERNOR.skip_heavy_above_gib} GiB).")
        return {
            "id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant,
            "size_gb": size_gb, "params": cand["params"], "status": "SUSPENDED_SAFETY_GUARD", "completed": False,
        }

    proc, boot_s, win_lbl, win_spd, matrix = select_fastest_moe_server(model_path, cand)
    if proc is None:
        return {
            "id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant,
            "size_gb": size_gb, "params": cand["params"], "profiles_tested": matrix,
            "status": "SUSPENDED_OR_BOOT_FAILED", "completed": False,
        }

    try:
        tg = win_spd["tg"]
        pp = win_spd["pp"]
        if tg < base.MIN_SPEED_TPS:
            olog(f"  [FILTRO < 6.0 t/s] TG={tg:.2f} t/s abaixo de {base.MIN_SPEED_TPS} t/s.")
            return {
                "id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant,
                "size_gb": size_gb, "params": cand["params"], "boot_seconds": boot_s,
                "hardware_profile": win_lbl, "profiles_tested": matrix,
                "pp_tok_s": pp, "tg_tok_s": tg, "used_rlm": False,
                "status": "SKIPPED_SLOW_UNDER_6_TPS", "completed": True,
            }

        olog("  [*] Fase A: Baseline Zero-Shot (13 Areas / 39 testes)...")
        prom_t0, prom_s0 = base.read_prom_metrics()
        call_tgs: list[float] = []
        failed_13: list[tuple[str, dict[str, Any], bool, str]] = []
        areas_state: dict[str, Any] = {}
        base_13 = 0

        for idx_a, area in enumerate(base.BENCHMARK_SUITE, 1):
            a_id = area.get("area_id", str(idx_a))
            a_name = area.get("area_name", f"Area_{idx_a}")
            a_pass = 0
            if GOVERNOR.check_health(f"Area {idx_a}/13", log_always=(idx_a % 3 == 1)) == "ABORT_CRITICAL":
                return {"id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant, "size_gb": size_gb, "status": "SUSPENDED_SAFETY_GUARD", "completed": False}
            for test in area["tests"]:
                if GOVERNOR.check_health(f"13A {test.get('id')}") == "ABORT_CRITICAL":
                    return {"id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant, "size_gb": size_gb, "status": "SUSPENDED_SAFETY_GUARD", "completed": False}
                p = test["prompt"]
                validator = test.get("verify") or test.get("validator")
                is_code = (test.get("schema_type") == "python_func" or "Escreva em Python" in p or "função `" in p)
                np_hint = int(test.get("n_predict", 64))
                t_max = min(1024, max(640, np_hint * 6))
                raw_out = ""
                try:
                    clean_p_13 = p.replace("/no_think", "").strip()
                    eff_p = (
                        f"{clean_p_13}\nResponda APENAS com a funcao Python pura, sem comentarios, sem markdown."
                        if is_code else clean_p_13
                    )
                    raw_out, _, _, ctg = chat_call_v4(
                        messages=[{"role": "user", "content": eff_p}],
                        max_tokens=t_max,
                        temperature=0.0,
                        disable_thinking_qwen=True,
                        is_qwen=is_qwen,
                        timeout_s=150.0,
                    )
                    if ctg > 0:
                        call_tgs.append(ctg)
                    cleaned_out = extract_clean_text(raw_out)
                    ok = base.eval_area_validator(validator, cleaned_out or raw_out, is_code=is_code)
                except Exception as e:
                    olog(f"    [WARN 13A {test.get('id')}] {e}")
                    ok = False
                if ok:
                    a_pass += 1
                    base_13 += 1
                else:
                    failed_13.append((a_id, test, is_code, raw_out))
            areas_state[a_id] = {"name": a_name, "baseline_passed": a_pass, "passed": a_pass, "total": len(area["tests"])}
            olog(f"    [Base 13A] {a_id:28s}: {a_pass}/{len(area['tests'])}")

        prom_t1, prom_s1 = base.read_prom_metrics()
        prom_norm = round((prom_t1 - prom_t0) / (prom_s1 - prom_s0), 2) if (prom_s1 - prom_s0) > 0.1 else 0.0
        norm_tg = round(prom_norm or (sum(call_tgs) / max(1, len(call_tgs))) or tg, 2)
        best_speed = round(max(tg, norm_tg), 2)
        olog(f"  [+] Baseline 13 Areas = {base_13}/39 | Norm TG = {norm_tg:.2f} t/s | Best Speed = {best_speed:.2f} t/s")

        rlm_t0, rlm_s0 = base.read_prom_metrics()
        rlm_toks = 0
        rlm_secs = 0.0
        final_13 = base_13

        if failed_13:
            olog(f"  [*] Fase B: Omega-RLM v4.2 reparando {len(failed_13)} itens nas 13 Areas (<think> c/ budget=768)...")
            GOVERNOR.check_health("Inicio Fase B RLM4", log_always=True)
            for a_id, test, is_code, prev_raw in failed_13:
                validator = test.get("verify") or test.get("validator")
                try:
                    if is_code:
                        req_fn = extract_required_func_name(test["prompt"])
                        prev_c = clean_model_code(prev_raw)
                        _, fixed, tk, sc, _ = omega_rlm_v4_repair_code(
                            test["prompt"], prev_c, "Saida reprovada no validador funcional da area.",
                            req_fn, is_qwen=is_qwen, area_validator=validator,
                        )
                    else:
                        _, fixed, tk, sc = omega_rlm_v4_repair_text(
                            test["prompt"], extract_clean_text(prev_raw), validator, is_qwen=is_qwen
                        )
                    rlm_toks += tk
                    rlm_secs += sc
                    if fixed:
                        areas_state[a_id]["passed"] += 1
                        final_13 += 1
                        olog(f"    [Omega-RLM v4.2 13A FIX] {test.get('id')} PASSOU!")
                except RuntimeError as re_err:
                    if "SUSPENDED_SAFETY_GUARD" in str(re_err):
                        return {"id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant, "size_gb": size_gb, "status": "SUSPENDED_SAFETY_GUARD", "completed": False}
                except Exception as e:
                    olog(f"    [WARN RLM4 13A {test.get('id')}] {e}")

        olog("  [*] Fase C: 10 Desafios Opus Hard (Baseline 1024tok -> Omega-RLM v4.2 3 Turnos c/ budget=768 + Reescrita Limpa)...")
        GOVERNOR.check_health("Inicio Fase C Opus", log_always=True)
        opus_base = 0
        opus_final = 0
        opus_det: dict[str, Any] = {}

        for test in base.OPUS_10_TESTS:
            tid = test["id"]
            if GOVERNOR.check_health(f"Opus {tid}", log_always=True) == "ABORT_CRITICAL":
                return {"id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant, "size_gb": size_gb, "status": "SUSPENDED_SAFETY_GUARD", "completed": False}
            prompt = test["prompt"]
            assertions = test["assertions"]
            req_fn = extract_required_func_name(prompt, assertions)
            passed = False
            st = "FAIL"
            try:
                raw_b, _, _, ctg = chat_call_v4(
                    messages=[
                        {"role": "system", "content": "Responda APENAS com codigo Python valido e completo dentro de um bloco ```python ... ```, sem texto extra."},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=1024,
                    temperature=0.0,
                    disable_thinking_qwen=True,
                    is_qwen=is_qwen,
                    timeout_s=180.0,
                )
                if ctg > 0:
                    call_tgs.append(ctg)
                code_b = clean_model_code(raw_b)
                ast_ok, ast_err = check_ast_and_func(code_b, req_fn)
                ver_b = base.formal_verifier.verify_python_code(code_b, assertions, timeout_s=8.0) if ast_ok else None

                if ver_b is not None and ver_b.passed:
                    opus_base += 1
                    opus_final += 1
                    passed = True
                    st = "PASS (Baseline)"
                else:
                    err_msg = ast_err if not ast_ok else (ver_b.counterexample or ver_b.details or "Falha formal")
                    _, fixed_op, tk, sc, last_err = omega_rlm_v4_repair_code(
                        prompt, code_b, err_msg, req_fn, is_qwen=is_qwen, assertions=assertions
                    )
                    rlm_toks += tk
                    rlm_secs += sc
                    if fixed_op:
                        opus_final += 1
                        passed = True
                        st = "PASS (Omega-RLM v4.2)"
                    else:
                        st = f"FAIL ({(last_err or err_msg)[:60]})"
            except RuntimeError as re_err:
                if "SUSPENDED_SAFETY_GUARD" in str(re_err):
                    return {"id": cand["id"], "phase": cand["phase"], "name": name, "quant": quant, "size_gb": size_gb, "status": "SUSPENDED_SAFETY_GUARD", "completed": False}
            except Exception as e:
                st = f"ERROR ({str(e)[:45]})"
            opus_det[tid] = {"name": test["name"], "passed": passed, "result": st}
            olog(f"    [Opus] {tid:36s}: {st}")

        rlm_t1, rlm_s1 = base.read_prom_metrics()
        prom_rlm = round((rlm_t1 - rlm_t0) / (rlm_s1 - rlm_s0), 2) if (rlm_s1 - rlm_s0) > 0.1 else 0.0
        wall_tps = round(rlm_toks / rlm_secs, 2) if rlm_secs > 0.2 and rlm_toks > 0 else norm_tg
        lmb_raw = prom_rlm or wall_tps
        best_speed = round(max(best_speed, lmb_raw), 2)
        pts = final_13 + (opus_final * 10)

        olog(
            f"  [=] FINAL {name} [{quant}]: 13A {base_13}->{final_13}/39 | Opus {opus_base}->{opus_final}/10 | "
            f"Pts={pts} | Speed={best_speed:.2f} t/s (RLM Raw={lmb_raw:.2f} / Wall={wall_tps:.2f})"
        )
        return {
            "id": cand["id"],
            "phase": cand["phase"],
            "name": name,
            "quant": quant,
            "size_gb": size_gb,
            "params": cand["params"],
            "boot_seconds": boot_s,
            "hardware_profile": win_lbl,
            "profiles_tested": matrix,
            "governor_light_mode": GOVERNOR.light_mode,
            "governor_events": list(GOVERNOR.events),
            "pp_tok_s": pp,
            "tg_tok_s": best_speed,
            "norm_tg_tok_s": norm_tg,
            "lambda_raw_tg_tok_s": lmb_raw,
            "lambda_wall_tps": wall_tps,
            "baseline_13_areas": base_13,
            "score_13_areas": final_13,
            "baseline_opus": opus_base,
            "score_opus": opus_final,
            "pts": pts,
            "used_rlm": True,
            "status": "COMPLETED",
            "areas_detail": areas_state,
            "opus_detail": opus_det,
            "completed": True,
        }
    finally:
        base.kill_llama()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--only", type=str, default="")
    args = parser.parse_args()

    base.LOG_FILE = LOG_V4
    cleanup_all_staging()

    olog("=" * 92)
    olog("AETHERMIND OMEGA WORLD-BEATER ARENA v4 — C:\\ STAGING FISICO + 30B-35B MOE + OMEGA-RLM v4 (<THINK>)")
    olog(GOVERNOR.format_status())
    olog("=" * 92)

    report: dict[str, Any] = {
        "benchmark": "AetherMind Omega World-Beater Arena v4 (30B-35B MoE + C: Physical Staging + Omega-RLM v4)",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "governor_events": GOVERNOR.events,
        "models": {},
    }
    if (args.resume or args.only) and PROOF_V4.exists():
        try:
            loaded = json.loads(PROOF_V4.read_text(encoding="utf-8"))
            if isinstance(loaded.get("models"), dict):
                report["models"] = loaded["models"]
        except Exception:
            pass

    queue = [c for c in WORLD_BEATER_QUEUE if c["id"] == args.only] if args.only else WORLD_BEATER_QUEUE

    for idx, cand in enumerate(queue, 1):
        cid = cand["id"]
        prev = report["models"].get(cid, {})
        if args.resume and (
            (prev.get("completed") and prev.get("status") in ("COMPLETED", "SKIPPED_SLOW_UNDER_6_TPS"))
            or prev.get("status") == "SUSPENDED_OR_BOOT_FAILED"
        ):
            olog(f"[{idx}/{len(queue)}] Pulando concluido: {cand['name']} [{cand['quant']}]")
            continue

        olog("\n" + "#" * 92)
        olog(f"[{idx}/{len(queue)}] [{cand['phase']}] {cand['name']} [{cand['quant']}] ({cand['size_gb']} GiB)")
        olog(f"    Nota: {cand['note']}")
        olog("#" * 92)

        base.kill_llama()
        cleanup_all_staging()
        time.sleep(2.0)

        if not GOVERNOR.evaluate_before_model(cand):
            report["models"][cid] = {
                "id": cid, "phase": cand["phase"], "name": cand["name"], "quant": cand["quant"],
                "size_gb": cand["size_gb"], "params": cand["params"],
                "status": "SUSPENDED_SAFETY_GUARD", "completed": False,
            }
            report["governor_events"] = list(GOVERNOR.events)
            save_v4(report)
            continue

        stg = pick_best_staging_dir(cand["size_gb"])
        base.STAGING_DIR = stg
        base.TEMP_STAGING_GGUF = stg / "_battery_active.gguf"

        real_stg = os.path.realpath(str(stg)).upper()
        free_gib = shutil.disk_usage(str(stg)).free / (1024**3)
        if not real_stg.startswith("C:\\") or (free_gib - cand["size_gb"]) < 15.0:
            olog(
                f"  [!] Espaco fisico insuficiente em C:\\ ({stg} -> {real_stg} | "
                f"free={free_gib:.2f} GiB, need={cand['size_gb']:.2f} GiB + 15.0 GiB reserva)."
            )
            report["models"][cid] = {
                "id": cid, "phase": cand["phase"], "name": cand["name"], "quant": cand["quant"],
                "size_gb": cand["size_gb"], "status": "INSUFFICIENT_DISK", "completed": False,
            }
            save_v4(report)
            continue

        saved_local = C_REAL_STAGING_DIR / f"_saved_{cid}.gguf"
        if saved_local.exists() and saved_local.stat().st_size > 100 * 1024 * 1024:
            olog(f"  [+] Reaproveitando cache salvo em C:\\: {saved_local}")
            model_path, should_delete = saved_local, True
        else:
            model_path, should_delete = base.acquire_model_path(cand)
        if model_path is None:
            report["models"][cid] = {
                "id": cid, "phase": cand["phase"], "name": cand["name"], "quant": cand["quant"],
                "size_gb": cand["size_gb"], "status": "ACQUIRE_FAILED", "completed": False,
            }
            save_v4(report)
            cleanup_all_staging()
            continue

        try:
            res = run_world_beater_candidate(cand, model_path)
            report["models"][cid] = res
            report["governor_events"] = list(GOVERNOR.events)
            report["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_v4(report)
        finally:
            base.kill_llama()
            time.sleep(2.0)
            if should_delete:
                if saved_local.exists():
                    try:
                        saved_local.unlink(missing_ok=True)
                    except Exception:
                        pass
                cleanup_all_staging()

    olog("\nOMEGA WORLD-BEATER ARENA v4 CONCLUIDA COM SEGURANCA!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
