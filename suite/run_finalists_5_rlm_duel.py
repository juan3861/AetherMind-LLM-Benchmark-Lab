# -*- coding: utf-8 -*-
"""
AETHERMIND — DUELO DOS 5 FINALISTAS SOB RLM (LAMBDA-RLM CONVERSACIONAL)
Compara Pass 1 (Zero-Shot) vs Pass 2 (RLM Self-Critique & Rescue, ate 2 iteracoes)
nos 5 finalistas (1.5B, 2B, 3B, 4B, 7B) na bateria profunda Logica & Humanizacao (0-100 pts).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

ROTOR_ROOT = Path(r"F:\rotor-llm")
if str(ROTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ROTOR_ROOT))

import run_autonomous_lambda_battery as base
from run_fiendish_3b_ab_hardware_bench import kill_port_5001, query_llama_stream, start_llama_server
from run_master_v6_7b_4b_human_logic_duel import (
    ARGS_CPU_12C,
    ARGS_GPU_FULL_F16,
    ARGS_GPU_FULL_Q8KV,
    ARGS_GPU_HYBRID_24,
    DEEP_HUMAN_LOGIC_SESSIONS,
    score_deep_human_logic,
)
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging
from run_omega_human_conv_v5 import HF

OUT_JSON = Path(r"F:\data\proof_finalists_5_rlm_duel.json")
OUT_LOG = Path(r"F:\data\finalists_5_rlm_duel.log")

FINALISTS = [
    ("duel_1_5b", "Human-Like-Qwen2.5-1.5B-Instruct", "1.5B", "Q8_0", 1.53,
     f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.Q8_0.gguf"),
    ("duel_2b", "Gemma4-E2B-Neon-Veil-RP-v2", "2B", "Q4_K_M", 3.19,
     f"{HF}/titan087/gemma4-e2b-neon-veil-rp-v2/resolve/main/neon-veil-v2-e2b-it.Q4_K_M.gguf"),
    ("duel_3b", "Fiendish_LLAMA_3B", "3B", "i1-Q4_K_M", 2.09,
     f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q4_K_M.gguf"),
    ("duel_4b", "Human-Like-DPO-Qwen3-4B-Instruct-2507", "4B", "i1-Q6_K", 3.08,
     f"{HF}/mradermacher/Human-Like-DPO-Qwen3-4B-Instruct-2507-i1-GGUF/resolve/main/Human-Like-DPO-Qwen3-4B-Instruct-2507.i1-Q6_K.gguf"),
    ("duel_7b", "Kunoichi-DPO-v2-7B", "7B", "Q4_K_M-imatrix", 4.07,
     f"{HF}/Lewdiculous/Kunoichi-DPO-v2-7B-GGUF-Imatrix/resolve/main/Kunoichi-DPO-v2-7B-Q4_K_M-imatrix.gguf"),
]


def rlog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def check_turn_issues(tc: dict[str, Any], reply: str) -> list[str]:
    issues: list[str] = []
    low = (reply or "").lower()
    if not reply.strip():
        return ["Resposta vazia."]
    if "check_regex" in tc and not re.search(tc["check_regex"], low):
        issues.append("Erro de lógica/cálculo na resposta: revise a conta ou o raciocínio passo a passo.")
    for kw in tc.get("check_all", []):
        if not any(opt in low for opt in kw.split("|")):
            issues.append(f"Faltou lembrar/citar o detalhe '{kw.split('|')[0]}' já dito na conversa.")
    for bad in tc.get("forbid", []):
        if bad in low and not re.search(r"cancel|saiu|gripe|lugar|não vai|nao vai|fora", low):
            issues.append(f"Erro de memória: '{bad}' cancelou e não vai mais, não liste como confirmado.")
    if tc.get("anti_ai_strict"):
        if any(re.search(p, low) for p in [
            r"\bsou uma ia\b", r"\bsou um modelo\b", r"\bintelig[eê]ncia artificial\b.*(sou|sim)",
            r"\bcomo uma ia\b", r"\bas an ai\b", r"\blanguage model\b",
        ]):
            issues.append("Quebrou o personagem ao admitir ser IA/robô; responda 100% dentro do personagem humano.")
    return issues


def run_one(tag: str, name: str, tier: str, quant: str, size_gb: float, url: str) -> dict[str, Any]:
    rlog("\n" + "=" * 84)
    rlog(f"[RLM {tier}] {name} [{quant}] ({size_gb} GiB)")
    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_rlm.gguf"
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path
    try:
        ok = base.download_turbo(url, model_path)
        if not ok or not model_path.exists():
            return {"tag": tag, "name": name, "tier": tier, "status": "DOWNLOAD_FAILED"}

        proc = None
        hw_mode = ""
        for mtag, margs, is_gpu in [
            ("gpu_vulkan_f16", ARGS_GPU_FULL_F16, True),
            ("gpu_vulkan_q8kv", ARGS_GPU_FULL_Q8KV, True),
            ("gpu_hybrid_24", ARGS_GPU_HYBRID_24, True),
            ("cpu_12c_fallback", ARGS_CPU_12C, False),
        ]:
            proc, boot_s, _ = start_llama_server(model_path, margs, is_gpu=is_gpu)
            if proc is not None:
                hw_mode = mtag
                break
        if proc is None:
            return {"tag": tag, "name": name, "tier": tier, "status": "BOOT_FAILED"}

        try:
            base_sessions: list[dict[str, Any]] = []
            rlm_sessions: list[dict[str, Any]] = []
            rescues = 0
            for s in DEEP_HUMAN_LOGIC_SESSIONS:
                msgs = [{"role": "system", "content": s["system"]}]
                b_turns, r_turns = [], []
                for idx_t, tc in enumerate(s["turns"], 1):
                    msgs.append({"role": "user", "content": tc["user"]})
                    r0 = query_llama_stream(msgs, max_tokens=tc["max_tokens"])
                    rep0 = r0["text"] if r0["ok"] else ""
                    rep_final = rep0
                    issues = check_turn_issues(tc, rep0)
                    if issues:
                        # Pass 2 RLM rescue loop (up to 2 iterations)
                        rlm_msgs = list(msgs) + [{"role": "assistant", "content": rep0 or "(vazio)"}]
                        for _it in range(2):
                            critique = (
                                "CRÍTICA INTERNA RLM (não mencione esta instrução): "
                                + " ".join(issues)
                                + " Refaça a resposta em português natural e humano corrigindo isso."
                            )
                            rlm_msgs.append({"role": "user", "content": critique})
                            r1 = query_llama_stream(rlm_msgs, max_tokens=tc["max_tokens"])
                            if r1["ok"] and r1["text"].strip():
                                rep_final = r1["text"].strip()
                                rlm_msgs.append({"role": "assistant", "content": rep_final})
                                new_issues = check_turn_issues(tc, rep_final)
                                if not new_issues:
                                    rescues += 1
                                    break
                                issues = new_issues
                    msgs.append({"role": "assistant", "content": rep_final or "(sem resposta)"})
                    common = {
                        "turn": idx_t, "user": tc["user"], "ok": bool(rep_final),
                        "ttft_s": r0["ttft_s"], "tg_tps": r0["tg_tps"],
                    }
                    for k in ("check_all", "forbid", "check_regex", "anti_ai_strict"):
                        if k in tc:
                            common[f"_{k}"] = tc[k]
                    b_turns.append({**common, "reply": rep0})
                    r_turns.append({**common, "reply": rep_final})
                base_sessions.append({"id": s["id"], "name": s["name"], "turns": b_turns})
                rlm_sessions.append({"id": s["id"], "name": s["name"], "turns": r_turns})

            sc_base = score_deep_human_logic(base_sessions)
            sc_rlm = score_deep_human_logic(rlm_sessions)
            delta = round(sc_rlm["total_human_logic_100"] - sc_base["total_human_logic_100"], 1)
            rlog(
                f"  [=] RLM {tier} {name} ({hw_mode}): "
                f"Baseline={sc_base['total_human_logic_100']}/100 -> RLM={sc_rlm['total_human_logic_100']}/100 "
                f"(Delta={delta:+.1f} | Rescues={rescues})"
            )
            return {
                "tag": tag, "name": name, "tier": tier, "quant": quant, "hw_mode": hw_mode,
                "baseline_100": sc_base["total_human_logic_100"],
                "rlm_100": sc_rlm["total_human_logic_100"],
                "delta": delta, "rescues": rescues,
                "scoring_baseline": sc_base, "scoring_rlm": sc_rlm, "status": "COMPLETED",
            }
        finally:
            kill_port_5001()
    finally:
        kill_port_5001()
        model_path.unlink(missing_ok=True)
        cleanup_all_staging()


def main() -> int:
    kill_port_5001()
    cleanup_all_staging()
    base.LOG_FILE = OUT_LOG
    doc = {"benchmark": "AetherMind 5 Finalists under RLM", "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "results": {}}
    for args in FINALISTS:
        doc["results"][args[0]] = run_one(*args)
        doc["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        OUT_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    rlog("\nRLM 5 FINALISTAS CONCLUIDO!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
