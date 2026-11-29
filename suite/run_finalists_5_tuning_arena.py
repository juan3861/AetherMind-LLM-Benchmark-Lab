# -*- coding: utf-8 -*-
"""
AETHERMIND — ARENA DOS 5 FINALISTAS (QUANTIZACOES + TUNING DE HARDWARE CPU & GPU VULKAN)
Testa os 5 finalistas da Arena Conversacional v5 com diferentes quantizacoes e configuracoes otimizadas:
1) Nano_Imp_1B: Q8_0 (1.49 GiB), f16 (2.80 GiB), i1-Q4_K_M (0.89 GiB) + i1-Q6_K otimizado
2) Gemma4-E2B-Neon-Veil-RP-v2: Q4_K_M (v2, 3.19 GiB) em CPU otimizada + GPU Vulkan (+ v1 Q5_K_M / Q8_0 para comparar quantizacao)
3) Fiendish_LLAMA_3B: i1-IQ4_XS (1.90 GiB), i1-Q3_K_M (1.73 GiB), i1-Q6_K (2.76 GiB) (alem do A/B i1-Q4_K_M)
4) Gemma-3-1B-it-Human-Like: Q4_K_M (0.75 GiB) em CPU -t 7 0x5555555 f16 KV + GPU Vulkan RX 580
5) Human-Like-Qwen2.5-1.5B-Instruct: Q8_0 (1.53 GiB), f16 (2.88 GiB), i1-Q4_K_M (0.92 GiB) + i1-Q6_K otimizado

Monitoramento rigoroso de TDR (Display 4101 / WER 141 / WATCHDOG) em toda rodada GPU Vulkan.
Usa staging em C:\AetherMind_Staging_C com limpeza automatica apos cada candidato.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROTOR_ROOT = Path(r"F:\rotor-llm")
if str(ROTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ROTOR_ROOT))

import run_autonomous_lambda_battery as base
from run_fiendish_3b_ab_hardware_bench import (
    LLAMA_SERVER_BIN,
    PORT,
    check_tdr_events_since,
    kill_port_5001,
    query_llama_stream,
    run_profile,
)
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging
from run_omega_human_conv_v5 import CONVERSATION_SESSIONS, HF, score_conversation

OUT_JSON = Path(r"F:\data\proof_finalists_5_tuning_arena.json")
OUT_LOG = Path(r"F:\data\finalists_5_tuning_arena.log")


def flog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# Configs de hardware reusaveis:
ARGS_CPU_FAST_SMALL = [
    "--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]
ARGS_CPU_12C_F16 = [
    "--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "12", "-tb", "14", "-C", "0x5555550", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]
ARGS_GPU_VULKAN = [
    "-ngl", "99", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]


CANDIDATES: list[dict[str, Any]] = [
    # --- Finalista #1: Nano_Imp_1B ---
    {
        "id": "f1_nano_imp_1b_q4km_cpu",
        "finalist": "1. Nano_Imp_1B",
        "quant": "i1-Q4_K_M",
        "size_gb": 0.89,
        "url": f"{HF}/mradermacher/Nano_Imp_1B-i1-GGUF/resolve/main/Nano_Imp_1B.i1-Q4_K_M.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False)],
    },
    {
        "id": "f1_nano_imp_1b_q6k_tuned",
        "finalist": "1. Nano_Imp_1B",
        "quant": "i1-Q6_K",
        "size_gb": 1.15,
        "url": f"{HF}/mradermacher/Nano_Imp_1B-i1-GGUF/resolve/main/Nano_Imp_1B.i1-Q6_K.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    {
        "id": "f1_nano_imp_1b_q8_0",
        "finalist": "1. Nano_Imp_1B",
        "quant": "Q8_0",
        "size_gb": 1.49,
        "url": f"{HF}/mradermacher/Nano_Imp_1B-GGUF/resolve/main/Nano_Imp_1B.Q8_0.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    {
        "id": "f1_nano_imp_1b_f16",
        "finalist": "1. Nano_Imp_1B",
        "quant": "F16",
        "size_gb": 2.80,
        "url": f"{HF}/mradermacher/Nano_Imp_1B-GGUF/resolve/main/Nano_Imp_1B.f16.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    # --- Finalista #2: Gemma4-E2B-Neon-Veil-RP-v2 (+ v1 Q5_K_M/Q8_0) ---
    {
        "id": "f2_neon_veil_v2_q4km_tuned",
        "finalist": "2. Gemma4-E2B-Neon-Veil-RP-v2",
        "quant": "Q4_K_M (v2)",
        "size_gb": 3.19,
        "url": f"{HF}/titan087/gemma4-e2b-neon-veil-rp-v2/resolve/main/neon-veil-v2-e2b-it.Q4_K_M.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    {
        "id": "f2_neon_veil_v1_q5km",
        "finalist": "2. Gemma4-E2B-Neon-Veil-RP-v1",
        "quant": "Q5_K_M (v1)",
        "size_gb": 3.38,
        "url": f"{HF}/titan087/gemma4-e2b-neon-veil-rp/resolve/main/neon-veil-e2b-it.Q5_K_M.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False)],
    },
    {
        "id": "f2_neon_veil_v1_q8_0",
        "finalist": "2. Gemma4-E2B-Neon-Veil-RP-v1",
        "quant": "Q8_0 (v1)",
        "size_gb": 4.63,
        "url": f"{HF}/titan087/gemma4-e2b-neon-veil-rp/resolve/main/neon-veil-e2b-it.Q8_0.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False)],
    },
    # --- Finalista #3: Fiendish_LLAMA_3B (i1-IQ4_XS, i1-Q3_K_M, i1-Q6_K) ---
    {
        "id": "f3_fiendish_3b_iq4xs",
        "finalist": "3. Fiendish_LLAMA_3B",
        "quant": "i1-IQ4_XS",
        "size_gb": 1.90,
        "url": f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-IQ4_XS.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False)],
    },
    {
        "id": "f3_fiendish_3b_q3km",
        "finalist": "3. Fiendish_LLAMA_3B",
        "quant": "i1-Q3_K_M",
        "size_gb": 1.73,
        "url": f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q3_K_M.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False)],
    },
    {
        "id": "f3_fiendish_3b_q6k",
        "finalist": "3. Fiendish_LLAMA_3B",
        "quant": "i1-Q6_K",
        "size_gb": 2.76,
        "url": f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q6_K.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    # --- Finalista #4: Gemma-3-1B-it-Human-Like ---
    {
        "id": "f4_gemma3_1b_human_q4km_tuned",
        "finalist": "4. Gemma-3-1B-it-Human-Like",
        "quant": "Q4_K_M",
        "size_gb": 0.75,
        "url": f"{HF}/shambhuraje/gemma-3-1b-it-human-like-GGUF/resolve/main/gemma-3-1b-it.Q4_K_M.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    # --- Finalista #5: Human-Like-Qwen2.5-1.5B-Instruct ---
    {
        "id": "f5_human_qwen25_15b_q4km",
        "finalist": "5. Human-Like-Qwen2.5-1.5B-Instruct",
        "quant": "i1-Q4_K_M",
        "size_gb": 0.92,
        "url": f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-i1-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.i1-Q4_K_M.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False)],
    },
    {
        "id": "f5_human_qwen25_15b_q6k_tuned",
        "finalist": "5. Human-Like-Qwen2.5-1.5B-Instruct",
        "quant": "i1-Q6_K",
        "size_gb": 1.19,
        "url": f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-i1-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.i1-Q6_K.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    {
        "id": "f5_human_qwen25_15b_q8_0",
        "finalist": "5. Human-Like-Qwen2.5-1.5B-Instruct",
        "quant": "Q8_0",
        "size_gb": 1.53,
        "url": f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.Q8_0.gguf",
        "runs": [("cpu_7c", ARGS_CPU_FAST_SMALL, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
    {
        "id": "f5_human_qwen25_15b_f16",
        "finalist": "5. Human-Like-Qwen2.5-1.5B-Instruct",
        "quant": "F16",
        "size_gb": 2.88,
        "url": f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.f16.gguf",
        "runs": [("cpu_12c", ARGS_CPU_12C_F16, False), ("gpu_vulkan", ARGS_GPU_VULKAN, True)],
    },
]


def save_out(doc: dict[str, Any]) -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_JSON.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(OUT_JSON)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    kill_port_5001()
    cleanup_all_staging()
    base.LOG_FILE = OUT_LOG

    doc: dict[str, Any] = {
        "benchmark": "AetherMind 5 Finalists Quantization & Hardware Tuning Arena",
        "engine": str(LLAMA_SERVER_BIN),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "entries": {},
    }
    if args.resume and OUT_JSON.exists():
        try:
            loaded = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if isinstance(loaded.get("entries"), dict):
                doc["entries"] = loaded["entries"]
        except Exception:
            pass

    gpu_tdr_locked = False
    for idx, c in enumerate(CANDIDATES, 1):
        cid = c["id"]
        prev = doc["entries"].get(cid, {})
        if args.resume and prev.get("completed"):
            flog(f"[{idx}/{len(CANDIDATES)}] Pulando concluido: {cid}")
            continue

        flog("\n" + "#" * 88)
        flog(f"[{idx}/{len(CANDIDATES)}] {c['finalist']} [{c['quant']}] ({c['size_gb']} GiB)")
        flog("#" * 88)

        C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
        model_path = C_REAL_STAGING_DIR / "_battery_active_finalist.gguf"
        base.STAGING_DIR = C_REAL_STAGING_DIR
        base.TEMP_STAGING_GGUF = model_path

        try:
            ok = base.download_turbo(c["url"], model_path)
            if not ok or not model_path.exists():
                doc["entries"][cid] = {"id": cid, "finalist": c["finalist"], "quant": c["quant"], "status": "DOWNLOAD_FAILED", "completed": False}
                save_out(doc)
                continue

            run_results: list[dict[str, Any]] = []
            for rtag, rargs, is_gpu in c["runs"]:
                if is_gpu and gpu_tdr_locked:
                    flog(f"  [!] Pulando GPU Vulkan em {rtag} (TDR anterior detectado na sessao)")
                    run_results.append({"id": rtag, "status": "SKIPPED_AFTER_TDR"})
                    continue
                res = run_profile(f"{cid}__{rtag}", f"{c['finalist']} [{c['quant']}] {rtag}", rargs, is_gpu, model_path)
                if is_gpu and res.get("status") == "GPU_TDR_ABORTED":
                    gpu_tdr_locked = True
                run_results.append(res)

            doc["entries"][cid] = {
                "id": cid,
                "finalist": c["finalist"],
                "quant": c["quant"],
                "size_gb": c["size_gb"],
                "runs": run_results,
                "completed": True,
                "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            doc["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_out(doc)
        finally:
            kill_port_5001()
            model_path.unlink(missing_ok=True)
            cleanup_all_staging()

    flog("\nARENA DOS 5 FINALISTAS CONCLUIDA!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
