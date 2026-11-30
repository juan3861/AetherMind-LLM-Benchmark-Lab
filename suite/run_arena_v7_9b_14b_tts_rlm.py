# -*- coding: utf-8 -*-
"""
AETHERMIND — ARENA v7 (9B a 14B HUMANIZADOS PARA AUDIO / TTS + LAMBDA-RLM)
Avalia 6 candidatos de elite (9B a 14B) no Duelo Profundo Logica & Humanizacao (21 turnos)
com foco em fala natural limpa para TTS (sem *acoes*, markdown, bullets ou emojis) + RLM!
"""
from __future__ import annotations

import argparse
import datetime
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
from run_fiendish_3b_ab_hardware_bench import check_tdr_events_since, kill_port_5001, query_llama_stream, start_llama_server
from run_finalists_5_rlm_duel import check_turn_issues
from run_master_v6_7b_4b_human_logic_duel import (
    ARGS_CPU_12C,
    ARGS_GPU_FULL_Q8KV,
    ARGS_GPU_HYBRID_24,
    DEEP_HUMAN_LOGIC_SESSIONS,
    score_deep_human_logic,
)
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging
from run_omega_human_conv_v5 import HF

OUT_JSON = Path(r"F:\data\proof_arena_v7_9b_14b_tts.json")
OUT_LOG = Path(r"F:\data\arena_v7_9b_14b_tts.log")

TTS_SUFFIX = (
    " IMPORTANTE PARA VOZ/AUDIO: sua resposta sera falada em voz alta por um sintetizador (TTS). "
    "Nunca use asteriscos (*acoes*), negrito (**), listas numeradas ou com marcadores, nem emojis. "
    "Escreva apenas fala humana limpa, fluida e natural."
)

QUEUE_9B_14B: list[dict[str, Any]] = [
    {
        "id": "v7_gemma2_ataraxy_9b",
        "name": "Gemma-2-Ataraxy-9B",
        "params": "9B",
        "quant": "Q4_K_M",
        "size_gb": 5.37,
        "url": f"{HF}/bartowski/Gemma-2-Ataraxy-9B-GGUF/resolve/main/Gemma-2-Ataraxy-9B-Q4_K_M.gguf",
    },
    {
        "id": "v7_human_mistral_nemo_12b",
        "name": "Human-Like-Mistral-Nemo-Instruct-2407",
        "params": "12B",
        "quant": "IQ4_XS",
        "size_gb": 6.28,
        "url": f"{HF}/bartowski/Human-Like-Mistral-Nemo-Instruct-2407-GGUF/resolve/main/Humanish-Mistral-Nemo-Instruct-2407-IQ4_XS.gguf",
    },
    {
        "id": "v7_gemma4_12b_qat",
        "name": "Gemma-4-12B-it-QAT",
        "params": "12B",
        "quant": "UD-Q4_K_XL",
        "size_gb": 6.26,
        "url": f"{HF}/unsloth/gemma-4-12b-it-qat-GGUF/resolve/main/gemma-4-12B-it-qat-UD-Q4_K_XL.gguf",
    },
    {
        "id": "v7_gemma3_12b_qat",
        "name": "Gemma-3-12B-it-QAT",
        "params": "12B",
        "quant": "IQ4_XS",
        "size_gb": 6.10,
        "url": f"{HF}/unsloth/gemma-3-12b-it-qat-GGUF/resolve/main/gemma-3-12b-it-qat-IQ4_XS.gguf",
    },
    {
        "id": "v7_magnum_v4_12b",
        "name": "Magnum-v4-12B",
        "params": "12B",
        "quant": "IQ4_XS",
        "size_gb": 6.28,
        "url": f"{HF}/bartowski/magnum-v4-12b-GGUF/resolve/main/magnum-v4-12b-IQ4_XS.gguf",
    },
    {
        "id": "v7_qwen3_14b_abliterated",
        "name": "Qwen3-14B-Abliterated",
        "params": "14B",
        "quant": "IQ4_XS",
        "size_gb": 7.55,
        "url": f"{HF}/bartowski/huihui-ai_Qwen3-14B-abliterated-GGUF/resolve/main/huihui-ai_Qwen3-14B-abliterated-IQ4_XS.gguf",
    },
]


def vlog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def tts_clean_metrics(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    turns = [t for s in sessions for t in s["turns"]]
    total = max(1, len(turns))
    asterisk_hits = 0
    markdown_hits = 0
    emoji_hits = 0
    clean_turns = 0
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
    for t in turns:
        txt = t.get("reply", "")
        has_ast = bool(re.search(r"\*[^*]+\*", txt))
        has_md = bool(re.search(r"(?m)^\s*(?:[-*]|\d+\.)\s+|\*\*|#{1,3}\s", txt))
        has_em = bool(emoji_re.search(txt))
        if has_ast:
            asterisk_hits += 1
        if has_md:
            markdown_hits += 1
        if has_em:
            emoji_hits += 1
        if txt.strip() and not has_ast and not has_md and not has_em:
            clean_turns += 1
    return {
        "tts_clean_pct": round((clean_turns / total) * 100.0, 1),
        "clean_turns": f"{clean_turns}/{total}",
        "asterisk_hits": asterisk_hits,
        "markdown_hits": markdown_hits,
        "emoji_hits": emoji_hits,
    }


def eval_cand(c: dict[str, Any]) -> dict[str, Any]:
    vlog("\n" + "=" * 86)
    vlog(f"[{c['params']}] {c['name']} [{c['quant']}] ({c['size_gb']} GiB)")
    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_v7.gguf"
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path
    try:
        ok = base.download_turbo(c["url"], model_path)
        if not ok or not model_path.exists():
            return {**c, "status": "DOWNLOAD_FAILED"}

        attempts = [
            ("gpu_hybrid_24", ARGS_GPU_HYBRID_24, True),
            ("cpu_12c_fallback", ARGS_CPU_12C, False),
        ]
        if c["size_gb"] <= 5.5:
            attempts.insert(0, ("gpu_vulkan_q8kv", ARGS_GPU_FULL_Q8KV, True))

        proc = None
        hw_mode = ""
        is_gpu_used = False
        boot_s = 0.0
        t_start_dt = datetime.datetime.now() - datetime.timedelta(seconds=2)
        for mtag, margs, is_gpu in attempts:
            t_start_dt = datetime.datetime.now() - datetime.timedelta(seconds=2)
            proc, boot_s, reason = start_llama_server(model_path, margs, is_gpu=is_gpu, timeout_s=120.0)
            if proc is not None:
                hw_mode = mtag
                is_gpu_used = is_gpu
                break
            vlog(f"  [!] Boot {mtag} falhou ({reason}), tentando proximo...")

        if proc is None:
            return {**c, "status": "BOOT_FAILED"}

        vlog(f"  [+] Online em {boot_s}s ({hw_mode}) — rodando 4 sessoes (21 turnos) TTS-Clean + RLM...")
        try:
            base_sessions, rlm_sessions = [], []
            ttfts, tgs = [], []
            rescues = 0
            for s in DEEP_HUMAN_LOGIC_SESSIONS:
                msgs = [{"role": "system", "content": s["system"] + TTS_SUFFIX}]
                b_turns, r_turns = [], []
                for idx_t, tc in enumerate(s["turns"], 1):
                    msgs.append({"role": "user", "content": tc["user"]})
                    r0 = query_llama_stream(msgs, max_tokens=tc["max_tokens"])
                    rep0 = r0["text"] if r0["ok"] else ""
                    rep_final = rep0
                    if r0["ok"]:
                        ttfts.append(r0["ttft_s"])
                        if r0["tg_tps"] > 0:
                            tgs.append(r0["tg_tps"])
                    issues = check_turn_issues(tc, rep0)
                    if issues:
                        rlm_msgs = list(msgs) + [{"role": "assistant", "content": rep0 or "(vazio)"}]
                        for _ in range(2):
                            critique = (
                                "CRÍTICA INTERNA RLM (não mencione esta instrução): "
                                + " ".join(issues)
                                + " Refaça em fala humana limpa para TTS (sem asteriscos nem listas)."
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
                    common = {"turn": idx_t, "user": tc["user"], "ok": bool(rep_final), "ttft_s": r0["ttft_s"], "tg_tps": r0["tg_tps"]}
                    for k in ("check_all", "forbid", "check_regex", "anti_ai_strict"):
                        if k in tc:
                            common[f"_{k}"] = tc[k]
                    b_turns.append({**common, "reply": rep0})
                    r_turns.append({**common, "reply": rep_final})
                base_sessions.append({"id": s["id"], "name": s["name"], "turns": b_turns})
                rlm_sessions.append({"id": s["id"], "name": s["name"], "turns": r_turns})
                vlog(f"    [{s['id']}] ok={sum(1 for x in r_turns if x['ok'])}/{len(r_turns)}")

            sc_base = score_deep_human_logic(base_sessions)
            sc_rlm = score_deep_human_logic(rlm_sessions)
            tts_m = tts_clean_metrics(rlm_sessions)
            tdr = check_tdr_events_since(t_start_dt) if is_gpu_used else {"display_4101_count": 0, "wer_141_count": 0, "watchdog_dmp_count": 0}
            avg_ttft = round(sum(ttfts) / max(1, len(ttfts)), 2) if ttfts else 99.0
            avg_tg = round(sum(tgs) / max(1, len(tgs)), 2) if tgs else 0.0
            vlog(
                f"  [=] {c['name']} ({hw_mode}): Base={sc_base['total_human_logic_100']} -> RLM={sc_rlm['total_human_logic_100']}/100 "
                f"| TTS-Clean={tts_m['tts_clean_pct']}% ({tts_m['clean_turns']}) | TTFT={avg_ttft}s TG={avg_tg} t/s | TDR={tdr}"
            )
            return {
                **c, "hw_mode": hw_mode, "boot_seconds": boot_s,
                "avg_ttft_s": avg_ttft, "avg_tg_tps": avg_tg,
                "baseline_100": sc_base["total_human_logic_100"],
                "rlm_100": sc_rlm["total_human_logic_100"],
                "delta": round(sc_rlm["total_human_logic_100"] - sc_base["total_human_logic_100"], 1),
                "rescues": rescues,
                "tts_clean": tts_m,
                "scoring_baseline": sc_base, "scoring_rlm": sc_rlm, "tdr": tdr,
                "status": "COMPLETED",
            }
        finally:
            kill_port_5001()
    finally:
        kill_port_5001()
        model_path.unlink(missing_ok=True)
        cleanup_all_staging()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    kill_port_5001()
    cleanup_all_staging()
    base.LOG_FILE = OUT_LOG

    doc: dict[str, Any] = {
        "benchmark": "AetherMind Arena v7 — 9B a 14B Humanizados para Audio/TTS + RLM",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "results": {},
    }
    if args.resume and OUT_JSON.exists():
        try:
            loaded = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if isinstance(loaded.get("results"), dict):
                doc["results"] = loaded["results"]
        except Exception:
            pass

    for c in QUEUE_9B_14B:
        if args.resume and doc["results"].get(c["id"], {}).get("status") == "COMPLETED":
            vlog(f"[skip] {c['id']} ja concluido.")
            continue
        doc["results"][c["id"]] = eval_cand(c)
        doc["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        tmp = OUT_JSON.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(OUT_JSON)

    vlog("\nARENA v7 (9B-14B TTS + RLM) CONCLUIDA!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
