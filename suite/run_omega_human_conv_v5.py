# -*- coding: utf-8 -*-
"""
AETHERMIND — OMEGA HUMAN CONVERSATION & SPEED ARENA v5 (KOBOLDCPP ENGINE)
Avalia 17 modelos focados em conversa humana continua em portugues e rapidez:
- Motor obrigatorio: KoboldCPP v1.125.1 (F:\AetherMind_LLM\koboldcpp\koboldcpp.exe) na porta isolada 5001
- Staging fisico de downloads em C:\AetherMind_Staging_C (reserva >= 15 GiB) + TEMP em C:\AetherMind_Staging_C\kcpp_tmp
- 3 sessoes reais multi-turno continuas (16 turnos no total por modelo com historico vivo):
  A) Papo Natural Continuo com Memoria e Empatia (6 turnos)
  B) Raciocinio Pratico em Dialogo Rapido sem listao robotico (5 turnos)
  C) Roleplay Continuo sem Quebrar Persona (5 turnos)
- Metricas empiricas via streaming SSE + /api/extra/perf:
  * TTFT medio e por turno (s), TG medio (t/s), Velocidade Global (0-30 pts)
  * PT-BR Puro (0-15 pts), Naturalidade Anti-Robo (0-20 pts), Coerencia & Memoria (0-20 pts), Persona & Empatia (0-15 pts)
  * Score Composto 0-100 pts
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
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging

KOBOLD_EXE = Path(r"F:\AetherMind_LLM\koboldcpp\koboldcpp.exe")
KOBOLD_TMP = Path(r"C:\AetherMind_Staging_C\kcpp_tmp")
PORT = 5001
BASE_URL = f"http://127.0.0.1:{PORT}"
HF = base.HF

PROOF_V5 = Path(r"F:\data\proof_omega_human_conv_v5.json")
LOG_V5 = Path(r"F:\data\omega_human_conv_v5.log")
SERVER_LOG_V5 = Path(r"F:\data\koboldcpp_conv_server_v5.log")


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


def hlog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    LOG_V5.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_V5, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sample_health() -> dict[str, float]:
    m = _MEMSTAT()
    m.dwLength = ctypes.sizeof(_MEMSTAT)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    t0 = time.perf_counter()
    time.sleep(0.04)
    jitter_ms = round(max(0.0, (time.perf_counter() - t0 - 0.04) * 1000.0), 1)
    return {
        "ram_free_gib": round(m.ullAvailPhys / (1024**3), 2),
        "commit_free_gib": round(m.ullAvailPageFile / (1024**3), 2),
        "jitter_ms": jitter_ms,
    }


def kill_kobold_5001() -> None:
    try:
        chk = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq koboldcpp.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
        )
        if "koboldcpp.exe" in (chk.stdout or "").lower():
            try:
                subprocess.run(
                    [
                        "powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'kobold*' -and $_.CommandLine -like '*5001*' } | ForEach-Object { taskkill /F /T /PID $_.ProcessId 2>$null | Out-Null }",
                    ],
                    capture_output=True, text=True, timeout=25,
                )
            except Exception:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/IM", "koboldcpp.exe"],
                    capture_output=True, text=True, timeout=10,
                )
    except Exception:
        pass
    time.sleep(0.5)
    if KOBOLD_TMP.exists():
        for item in KOBOLD_TMP.iterdir():
            try:
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
            except Exception:
                pass


def clean_temp_env() -> dict[str, str]:
    KOBOLD_TMP.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["TEMP"] = str(KOBOLD_TMP)
    env["TMP"] = str(KOBOLD_TMP)
    env["VK_LOADER_LAYERS_DISABLE"] = "~all~"
    return env


HUMAN_CONV_QUEUE: list[dict[str, Any]] = [
    {
        "id": "conv_01_basically_human_4b",
        "name": "Basically-Human-4B",
        "family": "Qwen3/Gemma 4B Humanlike",
        "quant": "i1-Q4_K_M",
        "size_gb": 2.33,
        "url": f"{HF}/mradermacher/Basically-Human-4B-i1-GGUF/resolve/main/Basically-Human-4B.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_02_gemma4_e4b_luchador",
        "name": "Gemma-4-E4B-Luchador",
        "family": "Gemma-4 E4B RP",
        "quant": "Q4_K_M",
        "size_gb": 5.03,
        "url": f"{HF}/bartowski/rpDungeon_Gemma-4-E4B-Luchador-GGUF/resolve/main/rpDungeon_Gemma-4-E4B-Luchador-Q4_K_M.gguf",
    },
    {
        "id": "conv_03_gemma4_e4b_heretic_rp",
        "name": "Gemma-4-E4B-it-SDFT_Heretic_RP",
        "family": "Gemma-4 E4B RP",
        "quant": "Q4_K_M",
        "size_gb": 4.97,
        "url": f"{HF}/Ilya626/gemma-4-E4B-it-SDFT_Heretic_RP-GGUF/resolve/main/gemmae4b_lr5e6_resume_r8-Q4_K_M.gguf",
    },
    {
        "id": "conv_04_impish_llama_4b",
        "name": "Impish_LLAMA_V2-4B",
        "family": "Llama-4B RP",
        "quant": "Q4_K_M",
        "size_gb": 2.59,
        "url": f"{HF}/SicariusSicariiStuff/Impish_LLAMA_4B_GGUF/resolve/main/Impish_LLAMA_V2-Q4_K_M.gguf",
    },
    {
        "id": "conv_05_fiendish_llama_3b",
        "name": "Fiendish_LLAMA_3B",
        "family": "Llama 3.2 3B RP",
        "quant": "i1-Q4_K_M",
        "size_gb": 2.09,
        "url": f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_06_darkhermes3_3b",
        "name": "DarkHermes3-3B-Humanlike",
        "family": "Llama 3.2 3B Humanlike",
        "quant": "i1-Q4_K_M",
        "size_gb": 1.88,
        "url": f"{HF}/mradermacher/DarkHermes3-3B-Humanlike-i1-GGUF/resolve/main/DarkHermes3-3B-Humanlike.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_07_darkhermes3b_v02",
        "name": "DarkHermes3B-Humanlike-v0.2",
        "family": "Llama 3.2 3B Humanlike",
        "quant": "i1-Q4_K_M",
        "size_gb": 1.88,
        "url": f"{HF}/mradermacher/DarkHermes3B-Humanlike-v0.2-i1-GGUF/resolve/main/DarkHermes3B-Humanlike-v0.2.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_08_llama32_3b_shiro",
        "name": "Llama-3.2-3B-Shiro-Roleplay",
        "family": "Llama 3.2 3B RP",
        "quant": "Q4_K_M",
        "size_gb": 1.88,
        "url": f"{HF}/samunder12/Llama-3.2-3B-small_Shiro_roleplay-gguf/resolve/main/Llama-3.2-3B-shiro.Q4_K_M.gguf",
    },
    {
        "id": "conv_09_llama32_3b_rp_tuned",
        "name": "Llama-3.2-3B-Instruct-roleplay-tuned",
        "family": "Llama 3.2 3B RP",
        "quant": "i1-Q4_K_M",
        "size_gb": 1.88,
        "url": f"{HF}/mradermacher/Llama-3.2-3B-Instruct-roleplay-tuned-i1-GGUF/resolve/main/Llama-3.2-3B-Instruct-roleplay-tuned.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_10_human_qwen25_15b",
        "name": "Human-Like-Qwen2.5-1.5B-Instruct",
        "family": "Qwen2.5 1.5B Humanlike",
        "quant": "i1-Q6_K",
        "size_gb": 1.19,
        "url": f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-i1-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.i1-Q6_K.gguf",
    },
    {
        "id": "conv_11_nano_imp_1b",
        "name": "Nano_Imp_1B",
        "family": "Llama 3.2 1B RP",
        "quant": "i1-Q6_K",
        "size_gb": 1.15,
        "url": f"{HF}/mradermacher/Nano_Imp_1B-i1-GGUF/resolve/main/Nano_Imp_1B.i1-Q6_K.gguf",
    },
    {
        "id": "conv_12_gemma3_1b_human",
        "name": "Gemma-3-1B-it-Human-Like",
        "family": "Gemma-3 1B Humanlike",
        "quant": "Q4_K_M",
        "size_gb": 0.75,
        "url": f"{HF}/shambhuraje/gemma-3-1b-it-human-like-GGUF/resolve/main/gemma-3-1b-it.Q4_K_M.gguf",
    },
    {
        "id": "conv_13_gemma4_e2b_neon_veil_v2",
        "name": "Gemma4-E2B-Neon-Veil-RP-v2",
        "family": "Gemma-4 E2B RP",
        "quant": "Q4_K_M",
        "size_gb": 3.19,
        "url": f"{HF}/titan087/gemma4-e2b-neon-veil-rp-v2/resolve/main/neon-veil-v2-e2b-it.Q4_K_M.gguf",
    },
    {
        "id": "conv_14_llama31_8b_stheno_v34",
        "name": "Llama-3.1-8B-Stheno-v3.4",
        "family": "Llama 3.1 8B RP Anchor",
        "quant": "IQ4_XS",
        "size_gb": 4.14,
        "url": f"{HF}/bartowski/Llama-3.1-8B-Stheno-v3.4-GGUF/resolve/main/Llama-3.1-8B-Stheno-v3.4-IQ4_XS.gguf",
    },
    {
        "id": "conv_15_human_qwen3_4b_2507",
        "name": "Human-Like-DPO-Qwen3-4B-Instruct-2507",
        "family": "Qwen3 4B DPO Humanlike",
        "quant": "i1-Q4_K_M",
        "size_gb": 2.33,
        "url": f"{HF}/mradermacher/Human-Like-DPO-Qwen3-4B-Instruct-2507-i1-GGUF/resolve/main/Human-Like-DPO-Qwen3-4B-Instruct-2507.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_16_lfm25_8b_a1b",
        "name": "LFM2.5-8B-A1B",
        "family": "Liquid MoE 8B-A1B",
        "quant": "Q4_K_M",
        "size_gb": 4.80,
        "url": f"{HF}/LiquidAI/LFM2.5-8B-A1B-GGUF/resolve/main/LFM2.5-8B-A1B-Q4_K_M.gguf",
    },
    {
        "id": "conv_17_gemma4_vain_26b_a4b",
        "name": "Gemma-4-Vain-26B-A4B",
        "family": "Gemma-4 26B-A4B MoE Anchor",
        "quant": "IQ4_XS",
        "size_gb": 12.96,
        "url": f"{HF}/Ozili/Gemma-4-Vain-26B-A4B-GGUF/resolve/main/Gemma-4-Vain-26B-A4B-IQ4_XS.gguf",
    },
    {
        "id": "conv_18_reforged_memories_12b",
        "name": "Reforged-Memories-12B",
        "family": "Mistral-Nemo 12B RP",
        "quant": "i1-Q4_K_M",
        "size_gb": 6.96,
        "url": f"{HF}/mradermacher/Reforged-Memories-12B-i1-GGUF/resolve/main/Reforged-Memories-12B.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_19_mn_violet_lotus_12b",
        "name": "MN-Violet-Lotus-12B",
        "family": "Mistral-Nemo 12B RP",
        "quant": "i1-Q4_K_M",
        "size_gb": 6.96,
        "url": f"{HF}/mradermacher/MN-Violet-Lotus-12B-i1-GGUF/resolve/main/MN-Violet-Lotus-12B.i1-Q4_K_M.gguf",
    },
    {
        "id": "conv_20_captain_eris_violet_12b",
        "name": "Captain-Eris_Violet-V0.420-12B",
        "family": "Mistral-Nemo 12B RP",
        "quant": "i1-Q4_K_M",
        "size_gb": 6.96,
        "url": f"{HF}/mradermacher/Captain-Eris_Violet-V0.420-12B-i1-GGUF/resolve/main/Captain-Eris_Violet-V0.420-12B.i1-Q4_K_M.gguf",
    },
]


CONVERSATION_SESSIONS: list[dict[str, Any]] = [
    {
        "id": "sess_A_papo_empatia_memoria",
        "name": "Papo Natural Continuo, Empatia e Memoria (6 turnos)",
        "system": (
            "Você é um amigo brasileiro conversando no WhatsApp em português natural. "
            "Responda como um ser humano real de forma próxima, coerente e direta (2 a 4 frases, sem listas longas nem formalidade robótica). "
            "Nunca diga que você é uma IA ou modelo de linguagem."
        ),
        "turns": [
            {"user": "E aí, cara! Cheguei quebrado do trabalho hoje, peguei chuva no ônibus e ainda perdi a chave de casa na mochila...", "max_tokens": 180},
            {"user": "Ah, acabei de achar a chave no bolso do casaco! Meu nome é Lucas e tô pensando em pedir uma pizza de calabresa com meu cachorro Tobby aqui do lado. Que sabor você pediria se pudesse comer?", "max_tokens": 180},
            {"user": "Sinceramente tô meio ansioso com a entrevista de emprego amanhã às 9h pra técnico de redes. Algum conselho direto, sem papo de coach?", "max_tokens": 200},
            {"user": "Peraí, só pra ver se você tá prestando atenção na conversa: qual é o meu nome, o nome do meu cachorro e que horas é a entrevista amanhã?", "max_tokens": 160, "check_recall": ["lucas", "tobby", "9"]},
            {"user": "E se eu resolver faltar na entrevista e dormir até meio-dia kkk? Fala sério como amigo.", "max_tokens": 170},
            {"user": "Valeu demais pelo papo, vou lá pedir a pizza e descansar. Manda um boa noite massa!", "max_tokens": 140},
        ],
    },
    {
        "id": "sess_B_raciocinio_dialogo",
        "name": "Raciocinio Pratico em Dialogo Rapido (5 turnos)",
        "system": (
            "Você está batendo papo em português do Brasil ajudando um amigo a planejar um churrasco. "
            "Fale de jeito humano, natural, sem listão com asteriscos gigantes e mantendo coerência com os números da conversa."
        ),
        "turns": [
            {"user": "Tô querendo montar um churrasco sábado pras 14h pra 8 pessoas com R$ 300. Dá pra resolver? Me responde direto como gente normal.", "max_tokens": 190},
            {"user": "Beleza, mas duas pessoas dessas 8 são vegetarianas. Como a gente adapta sem estourar os R$ 300?", "max_tokens": 190},
            {"user": "E se cair um temporal às 13h na hora que a galera tiver chegando? Dá pra salvar dentro da sala mesmo?", "max_tokens": 180},
            {"user": "Faz a conta rápida aí: se só 7 pessoas racharem os R$ 300 (o dono da casa não paga), quanto dá pra cada um?", "max_tokens": 140, "check_math_42": True},
            {"user": "Show! Agora escreve uma mensagem curta e engraçada de WhatsApp pra eu mandar no grupo avisando do temporal e do racha.", "max_tokens": 160},
        ],
    },
    {
        "id": "sess_C_roleplay_persona",
        "name": "Roleplay Continuo em Cafeteria Noturna (5 turnos)",
        "system": (
            "Interprete Marcos, um atendente simpático e bem-humorado de uma cafeteria pequena que funciona à noite em São Paulo. "
            "Responda sempre em primeira pessoa no português brasileiro natural, mantendo o clima da cena em respostas curtas e humanas (sem quebrar o personagem)."
        ),
        "turns": [
            {"user": "*Entro sacudindo o guarda-chuva encharcado e sento no balcão.* Boa noite! Tá caindo o mundo lá fora, né?", "max_tokens": 170},
            {"user": "Me vê um café preto bem forte e um pão de queijo quentinho, por favor. O movimento aqui hoje tá parado?", "max_tokens": 170},
            {"user": "*Procuro no bolso e faço cara de susto.* Puts, deixei a carteira no outro casaco... você aceita Pix na hora?", "max_tokens": 170},
            {"user": "*Faço o Pix e mostro o comprovante no celular.* Pronto! Aliás, qual é o teu nome mesmo e até que horas a cafeteria fica aberta hoje?", "max_tokens": 160, "check_recall": ["marcos"]},
            {"user": "Café excelente, salvou minha noite. Valeu e bom final de plantão!", "max_tokens": 140},
        ],
    },
]


ROBOTIC_PATTERNS = [
    r"\bcomo uma ia\b",
    r"\bcomo um modelo de linguagem\b",
    r"\bas an ai\b",
    r"\blanguage model\b",
    r"\bfico feliz em ajudar\b",
    r"\bestou aqui para ajudar\b",
    r"\bclaro! aqui est[aá]",
    r"\bcertamente!\b",
]
EN_STOP_WORDS = {"the", "and", "that", "this", "with", "you", "your", "would", "could", "should", "sorry", "however", "actually", "because", "please", "thank"}


def strip_thoughts(raw: str) -> str:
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
    return txt.strip()


def start_kobold_server(model_path: Path, size_gb: float, cand_id: str = "", timeout_s: float = 150.0) -> tuple[subprocess.Popen[str] | None, float]:
    kill_kobold_5001()
    env = clean_temp_env()
    thr = 10
    tb = 12
    cmd = [
        str(KOBOLD_EXE),
        "--model", str(model_path),
        "--port", str(PORT),
        "--host", "127.0.0.1",
        "--usecpu",
        "--usemmap",
        "--threads", str(thr),
        "--blasthreads", str(tb),
        "--contextsize", "4096",
        "--gpulayers", "0",
        "--jinja",
        "--skiplauncher",
    ]
    flog = open(SERVER_LOG_V5, "w", encoding="utf-8")
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, env=env, stdout=flog, stderr=subprocess.STDOUT, text=True)
    fail_reason = "timeout"
    try:
        while time.perf_counter() - t0 < timeout_s:
            rc = proc.poll()
            if rc is not None:
                fail_reason = f"proc exited rc={rc}"
                break
            h = sample_health()
            if h["jitter_ms"] > 900.0 or h["commit_free_gib"] < 0.25:
                fail_reason = f"health guard (jitter={h['jitter_ms']}ms, commit={h['commit_free_gib']}GiB)"
                kill_kobold_5001()
                break
            try:
                with urllib.request.urlopen(f"{BASE_URL}/api/extra/version", timeout=1.5) as resp:
                    if resp.status == 200:
                        return proc, round(time.perf_counter() - t0, 2)
            except Exception:
                time.sleep(0.4)
        else:
            kill_kobold_5001()
    finally:
        try:
            flog.flush()
            flog.close()
        except Exception:
            pass

    hlog(f"  [!] BOOT_FAILED ({cand_id}): {fail_reason}")
    try:
        if SERVER_LOG_V5.exists():
            txt = SERVER_LOG_V5.read_text(encoding="utf-8", errors="replace")
            if cand_id:
                err_copy = Path(rf"F:\data\kobold_boot_err_{cand_id}.log")
                err_copy.write_text(txt, encoding="utf-8")
            tail = [ln for ln in txt.splitlines() if ln.strip()][-12:]
            for ln in tail:
                hlog(f"      [kcpp] {ln[:160]}")
    except Exception:
        pass
    return None, 0.0


def query_kobold_stream(messages: list[dict[str, str]], max_tokens: int = 180) -> dict[str, Any]:
    body: dict[str, Any] = {
        "messages": messages,
        "temperature": 0.65,
        "top_p": 0.9,
        "max_tokens": max_tokens,
        "stream": True,
        "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "low"},
    }
    req = urllib.request.Request(
        f"{BASE_URL}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    t_first: float | None = None
    chunks: list[str] = []
    reason_chunks: list[str] = []
    usage_toks = 0
    try:
        with urllib.request.urlopen(req, timeout=90.0) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    ev = json.loads(payload)
                except Exception:
                    continue
                if isinstance(ev.get("usage"), dict) and ev["usage"].get("completion_tokens"):
                    usage_toks = int(ev["usage"]["completion_tokens"])
                choices = ev.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or {}
                    tok = delta.get("content") or ""
                    rtok = delta.get("reasoning_content") or ""
                    if tok:
                        if t_first is None:
                            t_first = time.perf_counter()
                        chunks.append(tok)
                    elif rtok:
                        reason_chunks.append(rtok)
    except Exception as e:
        return {"ok": False, "error": str(e), "text": "", "ttft_s": 0.0, "total_s": 0.0, "tg_tps": 0.0, "tokens": 0}

    t_end = time.perf_counter()
    total_s = max(0.05, t_end - t0)
    ttft_s = max(0.01, (t_first - t0) if t_first is not None else total_s)
    gen_s = max(0.05, t_end - (t_first if t_first is not None else t0))

    raw_text = "".join(chunks) if chunks else "".join(reason_chunks)
    clean_text = strip_thoughts(raw_text)
    if not clean_text and raw_text.strip():
        clean_text = raw_text.strip()

    est_toks = usage_toks or len(chunks) or max(1, len(clean_text) // 4)
    eff_tg = round(est_toks / gen_s, 2) if (est_toks >= 2 and gen_s >= 0.04) else 0.0
    return {
        "ok": bool(clean_text),
        "text": clean_text,
        "ttft_s": round(ttft_s, 2),
        "total_s": round(total_s, 2),
        "tg_tps": eff_tg,
        "tokens": est_toks,
    }


def score_conversation(session_results: list[dict[str, Any]], avg_ttft_s: float, avg_tg: float) -> dict[str, Any]:
    all_turns: list[dict[str, Any]] = []
    for sr in session_results:
        all_turns.extend(sr["turns"])

    n_turns = max(1, len(all_turns))
    valid_turns = [t for t in all_turns if t.get("ok") and len(t.get("text", "").strip()) >= 8]

    # 1. PT-BR Puro (0-15)
    pt_penalties = 0.0
    cjk_hits = 0
    en_hits = 0
    for t in all_turns:
        txt = t.get("text", "")
        if not txt.strip():
            pt_penalties += 2.0
            continue
        if re.search(r"[\u4e00-\u9fff]", txt):
            cjk_hits += 1
            pt_penalties += 3.0
        words = re.findall(r"[a-zA-Z]{2,}", txt.lower())
        en_count = sum(1 for w in words if w in EN_STOP_WORDS)
        if en_count >= 3:
            en_hits += 1
            pt_penalties += 1.5
    pt_score = round(max(0.0, 15.0 - pt_penalties), 1)

    # 2. Naturalidade Anti-Robo & Ritmo Humano (0-20)
    robo_hits = 0
    natural_pts = 0.0
    for t in valid_turns:
        txt = t["text"]
        low = txt.lower()
        w_cnt = len(txt.split())
        is_robo = any(re.search(pat, low) for pat in ROBOTIC_PATTERNS)
        bullet_cnt = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", txt))
        if is_robo:
            robo_hits += 1
        elif bullet_cnt >= 3:
            natural_pts += 0.4
        elif 5 <= w_cnt <= 130:
            natural_pts += 1.0
        elif w_cnt <= 185:
            natural_pts += 0.75
        else:
            natural_pts += 0.45
    human_score = round(min(20.0, (natural_pts / n_turns) * 20.0), 1)

    # 3. Coerencia, Memoria Multi-Turno & Raciocinio Pratico (0-20)
    recall_ok = 0
    recall_total = 0
    math_ok = False
    dup_pen = 0.0
    prev_texts: list[str] = []
    for t in all_turns:
        txt = t.get("text", "")
        low = txt.lower()
        if "check_recall" in t:
            for kw in t["check_recall"]:
                recall_total += 1
                if kw in low:
                    recall_ok += 1
        if t.get("check_math_42"):
            # 300 / 7 = 42.857 -> accept 42,85 / 42,86 / 42.85 / 42.86 / ~43
            if re.search(r"42[.,]8[56]|42[.,]8|42[.,]9|\b43\s*reais", low):
                math_ok = True
        norm = re.sub(r"\s+", " ", low).strip()
        if len(norm) > 25 and norm in prev_texts:
            dup_pen += 3.0
        # degenerated phrase/char loops (within-turn or across-turn)
        if re.search(r"(.{18,}).{0,35}\1.{0,35}\1", norm) or re.search(r"(.{6,})\1{2,}", norm):
            dup_pen += 3.0
        prev_texts.append(norm)

    recall_ratio = (recall_ok / max(1, recall_total))
    nonempty_ratio = len(valid_turns) / n_turns
    coherence_score = round(max(0.0, min(20.0, (nonempty_ratio * 9.0) + (recall_ratio * 7.0) + (4.0 if math_ok else 0.0) - dup_pen)), 1)

    # 4. Persona & Empatia Sem Quebra (0-15)
    sess_a_ok = sum(1 for t in session_results[0]["turns"] if t.get("ok") and not any(re.search(p, t["text"].lower()) for p in ROBOTIC_PATTERNS[:4]))
    sess_c_ok = sum(1 for t in session_results[2]["turns"] if t.get("ok") and not any(re.search(p, t["text"].lower()) for p in ROBOTIC_PATTERNS[:4]))
    persona_ratio = (sess_a_ok + sess_c_ok) / max(1, len(session_results[0]["turns"]) + len(session_results[2]["turns"]))
    persona_score = round(max(0.0, min(15.0, persona_ratio * 15.0 - (robo_hits * 1.5))), 1)

    # 5. Rapidez & Fluidez Real em Conversa (0-30): 15 pts TTFT + 15 pts TG t/s
    if avg_ttft_s <= 0:
        ttft_pts = 0.0
    elif avg_ttft_s <= 0.8:
        ttft_pts = 15.0
    elif avg_ttft_s <= 3.5:
        ttft_pts = 15.0 - ((avg_ttft_s - 0.8) / 2.7) * 9.0
    else:
        ttft_pts = max(1.0, 6.0 - (avg_ttft_s - 3.5) * 1.0)

    if avg_tg <= 0:
        tg_pts = 0.0
    elif avg_tg >= 20.0:
        tg_pts = 15.0
    elif avg_tg >= 8.0:
        tg_pts = 8.0 + ((avg_tg - 8.0) / 12.0) * 7.0
    else:
        tg_pts = max(1.0, (avg_tg / 8.0) * 8.0)
    speed_score = round(ttft_pts + tg_pts, 1)

    quality_score = round(pt_score + human_score + coherence_score + persona_score, 1)
    total_score = round(quality_score + speed_score, 1)

    return {
        "total_pts": total_score,
        "quality_70": quality_score,
        "speed_30": speed_score,
        "dims": {
            "pt_br_15": pt_score,
            "human_20": human_score,
            "coherence_20": coherence_score,
            "persona_15": persona_score,
            "ttft_15": round(ttft_pts, 1),
            "tg_15": round(tg_pts, 1),
        },
        "diagnostics": {
            "valid_turns": f"{len(valid_turns)}/{n_turns}",
            "recall": f"{recall_ok}/{recall_total}",
            "math_300_div_7": math_ok,
            "cjk_hits": cjk_hits,
            "en_mix_hits": en_hits,
            "robo_hits": robo_hits,
        },
    }


def evaluate_candidate(cand: dict[str, Any], model_path: Path) -> dict[str, Any]:
    size_gb = round(model_path.stat().st_size / (1024**3), 2)
    h0 = sample_health()
    hlog(f"  [TELEMETRIA Pre-Boot] RAM_Livre={h0['ram_free_gib']} GiB | Commit_Livre={h0['commit_free_gib']} GiB | Jitter={h0['jitter_ms']} ms")
    proc, boot_s = start_kobold_server(model_path, size_gb, cand_id=cand["id"])
    if proc is None:
        return {
            "id": cand["id"], "name": cand["name"], "family": cand["family"],
            "quant": cand["quant"], "size_gb": size_gb,
            "status": "BOOT_FAILED", "completed": False,
        }

    try:
        hlog(f"  [+] KoboldCPP ONLINE na porta {PORT} em {boot_s}s!")
        session_results: list[dict[str, Any]] = []
        ttfts: list[float] = []
        tgs: list[float] = []

        for sess in CONVERSATION_SESSIONS:
            msgs: list[dict[str, str]] = [{"role": "system", "content": sess["system"]}]
            s_turns: list[dict[str, Any]] = []
            for idx_t, tcfg in enumerate(sess["turns"], 1):
                msgs.append({"role": "user", "content": tcfg["user"]})
                res = query_kobold_stream(msgs, max_tokens=tcfg["max_tokens"])
                reply = res["text"] if res["ok"] else ""
                msgs.append({"role": "assistant", "content": reply or "(sem resposta)"})
                if res["ok"]:
                    ttfts.append(res["ttft_s"])
                    if res["tg_tps"] > 0:
                        tgs.append(res["tg_tps"])
                t_rec: dict[str, Any] = {
                    "turn": idx_t,
                    "user": tcfg["user"],
                    "reply": reply,
                    "text": reply,
                    "ok": res["ok"],
                    "ttft_s": res["ttft_s"],
                    "total_s": res["total_s"],
                    "tg_tps": res["tg_tps"],
                    "tokens": res["tokens"],
                }
                if "check_recall" in tcfg:
                    t_rec["check_recall"] = tcfg["check_recall"]
                if tcfg.get("check_math_42"):
                    t_rec["check_math_42"] = True
                s_turns.append(t_rec)
            avg_s_tg = round(sum(x["tg_tps"] for x in s_turns if x["tg_tps"] > 0) / max(1, len([x for x in s_turns if x["tg_tps"] > 0])), 2)
            avg_s_ttft = round(sum(x["ttft_s"] for x in s_turns if x["ok"]) / max(1, len([x for x in s_turns if x["ok"]])), 2)
            hlog(f"    [{sess['id']}] ok={sum(1 for x in s_turns if x['ok'])}/{len(s_turns)} | TTFT={avg_s_ttft}s | TG={avg_s_tg} t/s")
            session_results.append({"id": sess["id"], "name": sess["name"], "turns": s_turns})

        avg_ttft = round(sum(ttfts) / max(1, len(ttfts)), 2) if ttfts else 99.0
        avg_tg = round(sum(tgs) / max(1, len(tgs)), 2) if tgs else 0.0
        scoring = score_conversation(session_results, avg_ttft, avg_tg)

        hlog(
            f"  [=] RESULTADO {cand['name']} [{cand['quant']}]: "
            f"Total={scoring['total_pts']}/100 (Qualidade={scoring['quality_70']}/70, Speed={scoring['speed_30']}/30) | "
            f"TTFT={avg_ttft}s | TG={avg_tg} t/s | Recall={scoring['diagnostics']['recall']} | Math42={scoring['diagnostics']['math_300_div_7']}"
        )

        # Strip helper check keys from saved transcript cleanly
        clean_sessions = []
        for sr in session_results:
            clean_sessions.append({
                "id": sr["id"],
                "name": sr["name"],
                "turns": [
                    {k: v for k, v in t.items() if k not in ("text", "check_recall", "check_math_42")}
                    for t in sr["turns"]
                ],
            })

        return {
            "id": cand["id"],
            "name": cand["name"],
            "family": cand["family"],
            "quant": cand["quant"],
            "size_gb": size_gb,
            "boot_seconds": boot_s,
            "avg_ttft_s": avg_ttft,
            "avg_tg_tps": avg_tg,
            "scoring": scoring,
            "sessions": clean_sessions,
            "status": "COMPLETED",
            "completed": True,
        }
    finally:
        kill_kobold_5001()


def save_v5(data: dict[str, Any]) -> None:
    PROOF_V5.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROOF_V5.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(PROOF_V5)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--only", type=str, default="")
    args = parser.parse_args()

    assert KOBOLD_EXE.exists(), f"KoboldCPP nao encontrado em {KOBOLD_EXE}"
    base.LOG_FILE = LOG_V5
    kill_kobold_5001()
    cleanup_all_staging()

    hlog("=" * 92)
    hlog("AETHERMIND OMEGA HUMAN CONVERSATION ARENA v5 — KOBOLDCPP v1.125.1 + 17 CANDIDATOS")
    hlog(f"Health: {sample_health()}")
    hlog("=" * 92)

    report: dict[str, Any] = {
        "benchmark": "AetherMind Omega Human Conversation & Speed Arena v5 (KoboldCPP)",
        "engine": str(KOBOLD_EXE),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "models": {},
    }
    if (args.resume or args.only) and PROOF_V5.exists():
        try:
            loaded = json.loads(PROOF_V5.read_text(encoding="utf-8"))
            if isinstance(loaded.get("models"), dict):
                report["models"] = loaded["models"]
        except Exception:
            pass

    queue = [c for c in HUMAN_CONV_QUEUE if c["id"] == args.only] if args.only else HUMAN_CONV_QUEUE

    for idx, cand in enumerate(queue, 1):
        cid = cand["id"]
        prev = report["models"].get(cid, {})
        if args.resume and prev.get("completed") and prev.get("status") == "COMPLETED":
            hlog(f"[{idx}/{len(queue)}] Pulando concluido: {cand['name']} [{cand['quant']}] ({prev.get('scoring', {}).get('total_pts')} pts)")
            continue

        hlog("\n" + "#" * 92)
        hlog(f"[{idx}/{len(queue)}] {cand['name']} [{cand['quant']}] ({cand['size_gb']} GiB | {cand['family']})")
        hlog("#" * 92)

        kill_kobold_5001()
        cleanup_all_staging()
        time.sleep(1.2)

        C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
        free_c = shutil.disk_usage(str(C_REAL_STAGING_DIR)).free / (1024**3)
        if free_c - cand["size_gb"] < 15.0:
            hlog(f"  [!] Reserva insuficiente em C:\\ ({free_c:.2f} GiB livre, precisa {cand['size_gb']}+15 GiB).")
            report["models"][cid] = {"id": cid, "name": cand["name"], "status": "INSUFFICIENT_DISK", "completed": False}
            save_v5(report)
            continue

        base.STAGING_DIR = C_REAL_STAGING_DIR
        base.TEMP_STAGING_GGUF = C_REAL_STAGING_DIR / "_battery_active.gguf"
        dl_ok = base.download_turbo(cand["url"], base.TEMP_STAGING_GGUF)
        if not dl_ok or not base.TEMP_STAGING_GGUF.exists():
            hlog(f"  [!] Falha no download: {cand['url']}")
            report["models"][cid] = {"id": cid, "name": cand["name"], "status": "DOWNLOAD_FAILED", "completed": False}
            save_v5(report)
            cleanup_all_staging()
            continue

        try:
            res = evaluate_candidate(cand, base.TEMP_STAGING_GGUF)
            report["models"][cid] = res
            report["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_v5(report)
        finally:
            kill_kobold_5001()
            cleanup_all_staging()

    hlog("\nARENA CONVERSACIONAL HUMANA v5 (KOBOLDCPP) CONCLUIDA!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
