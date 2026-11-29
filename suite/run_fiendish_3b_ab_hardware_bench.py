# -*- coding: utf-8 -*-
"""
AETHERMIND — TESTE A/B HARDWARE & ENGINE NO FIENDISH_LLAMA_3B (i1-Q4_K_M)
Compara empiricamente na mesma bateria conversacional v5 (3 sessoes, 16 turnos):
0) Baseline KoboldCPP v1.125.1 (proof_omega_human_conv_v5.json)
1) CPU Otimizada llama-server b12420 (-t 12 -tb 14 -C 0x5555550 -fa 1 -ctk f16 -ctv f16 --cache-reuse 256 --prio 2 --poll 100)
2) CPU Banda-Otimizada Haswell (-t 7 -tb 14 -C 0x5555555 -fa 1 -ctk q8_0 -ctv f16 --cache-reuse 256 --prio 2 --poll 100)
3) GPU Vulkan RX 580 Offload Total (-ngl 99 + GGML_VK_*, monitorizando TDR Display 4101 / LiveKernelEvent 141 antes e depois)
"""
from __future__ import annotations

import datetime
import json
import os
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
from run_omega_human_conv_v5 import (
    CONVERSATION_SESSIONS,
    HF,
    PORT,
    PROOF_V5,
    score_conversation,
    strip_thoughts,
)

LLAMA_SERVER_BIN = Path(r"F:\AetherMind_LLM\bin\llama-server.exe")
MODEL_URL = f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q4_K_M.gguf"
OUT_JSON = Path(r"F:\data\proof_fiendish_3b_ab_tuning.json")
OUT_LOG = Path(r"F:\data\fiendish_3b_ab_tuning.log")
SERVER_LOG = Path(r"F:\data\fiendish_3b_ab_llama_server.log")
BASE_URL = f"http://127.0.0.1:{PORT}"


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def kill_port_5001() -> None:
    for img in ("koboldcpp.exe", "llama-server.exe"):
        try:
            chk = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {img}", "/NH"], capture_output=True, text=True, timeout=8)
            if img in (chk.stdout or "").lower():
                try:
                    subprocess.run(
                        [
                            "powershell", "-NoProfile", "-Command",
                            f"Get-CimInstance Win32_Process | Where-Object {{ $_.Name -eq '{img}' -and $_.CommandLine -like '*5001*' }} | ForEach-Object {{ taskkill /F /T /PID $_.ProcessId 2>$null | Out-Null }}",
                        ],
                        capture_output=True, text=True, timeout=20,
                    )
                except Exception:
                    pass
        except Exception:
            pass
    time.sleep(0.5)


def check_tdr_events_since(since_dt: datetime.datetime) -> dict[str, Any]:
    since_str = since_dt.strftime("%Y-%m-%dT%H:%M:%S")
    ps = (
        f"$t = [datetime]::Parse('{since_str}'); "
        "$d4101 = @(Get-WinEvent -FilterHashtable @{LogName='System'; Id=4101; StartTime=$t} -EA SilentlyContinue | Select-Object TimeCreated, Message); "
        "$wer = @(Get-WinEvent -FilterHashtable @{LogName='Application'; ProviderName='Windows Error Reporting'; StartTime=$t} -EA SilentlyContinue | Where-Object { $_.Message -match '141|LiveKernel|amdkmdag|watchdog' } | Select-Object TimeCreated, Id); "
        "$wd = @(Get-ChildItem 'C:\\Windows\\LiveKernelReports\\WATCHDOG' -EA SilentlyContinue | Where-Object { $_.LastWriteTime -ge $t } | Select-Object Name, LastWriteTime); "
        "@{ display_4101_count = $d4101.Count; wer_141_count = $wer.Count; watchdog_dmp_count = $wd.Count } | ConvertTo-Json -Compress"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20)
        raw = (r.stdout or "").strip()
        if raw.startswith("{"):
            return json.loads(raw)
    except Exception as e:
        return {"error": str(e), "display_4101_count": -1, "wer_141_count": -1, "watchdog_dmp_count": -1}
    return {"display_4101_count": 0, "wer_141_count": 0, "watchdog_dmp_count": 0}


def start_llama_server(model_path: Path, extra_args: list[str], is_gpu: bool, timeout_s: float = 90.0) -> tuple[subprocess.Popen[str] | None, float, str]:
    kill_port_5001()
    env = os.environ.copy()
    if is_gpu:
        env["VK_LOADER_LAYERS_DISABLE"] = "~all~"
        env["GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM"] = "1"
        env["GGML_VK_ALLOW_SYSMEM_FALLBACK"] = "1"
    else:
        env["VK_LOADER_LAYERS_DISABLE"] = "~all~"

    cmd = [
        str(LLAMA_SERVER_BIN),
        "-m", str(model_path),
        "--host", "127.0.0.1",
        "--port", str(PORT),
        *extra_args,
    ]
    flog = open(SERVER_LOG, "w", encoding="utf-8")
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, env=env, stdout=flog, stderr=subprocess.STDOUT, text=True)
    reason = "timeout"
    try:
        while time.perf_counter() - t0 < timeout_s:
            rc = proc.poll()
            if rc is not None:
                reason = f"exited rc={rc}"
                break
            try:
                with urllib.request.urlopen(f"{BASE_URL}/health", timeout=1.5) as resp:
                    if resp.status == 200:
                        return proc, round(time.perf_counter() - t0, 2), "ok"
            except Exception:
                time.sleep(0.35)
        else:
            kill_port_5001()
    finally:
        try:
            flog.flush()
            flog.close()
        except Exception:
            pass
    return None, 0.0, reason


def query_llama_stream(messages: list[dict[str, str]], max_tokens: int = 180) -> dict[str, Any]:
    body: dict[str, Any] = {
        "messages": messages,
        "temperature": 0.65,
        "top_p": 0.9,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
        "cache_prompt": True,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        f"{BASE_URL}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    t_first: float | None = None
    chunks: list[str] = []
    usage_toks = 0
    server_tg = 0.0
    server_pp_ms = 0.0
    try:
        with urllib.request.urlopen(req, timeout=45.0) as resp:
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
                if isinstance(ev.get("timings"), dict):
                    server_tg = float(ev["timings"].get("predicted_per_second") or server_tg or 0.0)
                    server_pp_ms = float(ev["timings"].get("prompt_ms") or server_pp_ms or 0.0)
                choices = ev.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or {}
                    tok = delta.get("content") or ""
                    if tok:
                        if t_first is None:
                            t_first = time.perf_counter()
                        chunks.append(tok)
    except Exception as e:
        return {"ok": False, "error": str(e), "text": "", "ttft_s": 0.0, "total_s": 0.0, "tg_tps": 0.0, "tokens": 0}

    t_end = time.perf_counter()
    total_s = max(0.05, t_end - t0)
    ttft_s = max(0.01, (t_first - t0) if t_first is not None else total_s)
    gen_s = max(0.04, t_end - (t_first if t_first is not None else t0))

    clean_text = strip_thoughts("".join(chunks))
    if not clean_text:
        clean_text = "".join(chunks).strip()
    est_toks = usage_toks or len(chunks) or max(1, len(clean_text) // 4)
    wall_tg = round(est_toks / gen_s, 2) if (est_toks >= 2 and gen_s >= 0.04) else 0.0
    eff_tg = round(server_tg, 2) if server_tg > 0 else wall_tg
    return {
        "ok": bool(clean_text),
        "text": clean_text,
        "ttft_s": round(ttft_s, 2),
        "total_s": round(total_s, 2),
        "tg_tps": eff_tg,
        "wall_tg_tps": wall_tg,
        "prompt_ms": round(server_pp_ms, 1),
        "tokens": est_toks,
    }


def run_profile(pid: str, title: str, extra_args: list[str], is_gpu: bool, model_path: Path) -> dict[str, Any]:
    log("\n" + "-" * 84)
    log(f"INICIANDO PERFIL: {pid} | {title}")
    t_start_dt = datetime.datetime.now() - datetime.timedelta(seconds=2)
    proc, boot_s, reason = start_llama_server(model_path, extra_args, is_gpu=is_gpu)
    if proc is None:
        tdr = check_tdr_events_since(t_start_dt) if is_gpu else {}
        tail = ""
        if SERVER_LOG.exists():
            tail = "\n".join(SERVER_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-12:])
        log(f"  [!] BOOT_FAILED ({pid}): {reason} | TDR={tdr}")
        return {"id": pid, "title": title, "is_gpu": is_gpu, "status": "BOOT_FAILED", "reason": reason, "tdr": tdr, "log_tail": tail}

    log(f"  [+] llama-server ONLINE na porta {PORT} em {boot_s}s!")
    try:
        session_results: list[dict[str, Any]] = []
        ttfts: list[float] = []
        tgs: list[float] = []
        wall_tgs: list[float] = []
        abort_err = ""

        for sess in CONVERSATION_SESSIONS:
            msgs: list[dict[str, str]] = [{"role": "system", "content": sess["system"]}]
            s_turns: list[dict[str, Any]] = []
            for idx_t, tcfg in enumerate(sess["turns"], 1):
                msgs.append({"role": "user", "content": tcfg["user"]})
                res = query_llama_stream(msgs, max_tokens=tcfg["max_tokens"])
                if not res["ok"]:
                    abort_err = res.get("error", "request_failed")
                reply = res["text"] if res["ok"] else ""
                msgs.append({"role": "assistant", "content": reply or "(sem resposta)"})
                if res["ok"]:
                    ttfts.append(res["ttft_s"])
                    if res["tg_tps"] > 0:
                        tgs.append(res["tg_tps"])
                    if res.get("wall_tg_tps", 0) > 0:
                        wall_tgs.append(res["wall_tg_tps"])
                t_rec: dict[str, Any] = {
                    "turn": idx_t, "reply": reply, "text": reply, "ok": res["ok"],
                    "ttft_s": res["ttft_s"], "total_s": res["total_s"], "tg_tps": res["tg_tps"],
                    "wall_tg_tps": res.get("wall_tg_tps", 0.0), "tokens": res["tokens"],
                }
                if "check_recall" in tcfg:
                    t_rec["check_recall"] = tcfg["check_recall"]
                if tcfg.get("check_math_42"):
                    t_rec["check_math_42"] = True
                s_turns.append(t_rec)
                if abort_err and is_gpu:
                    break
            avg_s_tg = round(sum(x["tg_tps"] for x in s_turns if x["tg_tps"] > 0) / max(1, len([x for x in s_turns if x["tg_tps"] > 0])), 2)
            avg_s_ttft = round(sum(x["ttft_s"] for x in s_turns if x["ok"]) / max(1, len([x for x in s_turns if x["ok"]])), 2)
            log(f"    [{sess['id']}] ok={sum(1 for x in s_turns if x['ok'])}/{len(s_turns)} | TTFT={avg_s_ttft}s | TG={avg_s_tg} t/s")
            session_results.append({"id": sess["id"], "name": sess["name"], "turns": s_turns})
            if abort_err and is_gpu:
                break

        tdr = check_tdr_events_since(t_start_dt)
        tdr_hit = (tdr.get("display_4101_count", 0) > 0 or tdr.get("wer_141_count", 0) > 0 or tdr.get("watchdog_dmp_count", 0) > 0)
        avg_ttft = round(sum(ttfts) / max(1, len(ttfts)), 2) if ttfts else 99.0
        avg_tg = round(sum(tgs) / max(1, len(tgs)), 2) if tgs else 0.0
        avg_wall_tg = round(sum(wall_tgs) / max(1, len(wall_tgs)), 2) if wall_tgs else 0.0
        scoring = score_conversation(session_results, avg_ttft, avg_tg) if len(session_results) == 3 else {}
        status = "GPU_TDR_ABORTED" if (is_gpu and (tdr_hit or abort_err)) else ("COMPLETED" if not abort_err else "PARTIAL_ERROR")
        log(f"  [=] {pid}: status={status} | total={scoring.get('total_pts')} (Q={scoring.get('quality_70')}, S={scoring.get('speed_30')}) | TTFT={avg_ttft}s | TG={avg_tg} t/s (wall={avg_wall_tg}) | TDR={tdr}")
        return {
            "id": pid, "title": title, "is_gpu": is_gpu, "status": status, "abort_error": abort_err,
            "boot_seconds": boot_s, "avg_ttft_s": avg_ttft, "avg_tg_tps": avg_tg, "avg_wall_tg_tps": avg_wall_tg,
            "scoring": scoring, "tdr": tdr,
        }
    finally:
        kill_port_5001()


def main() -> int:
    if OUT_LOG.exists():
        OUT_LOG.unlink()
    kill_port_5001()
    cleanup_all_staging()

    v5 = json.loads(PROOF_V5.read_text(encoding="utf-8"))
    base_rec = v5["models"]["conv_05_fiendish_llama_3b"]

    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_fiendish_ab.gguf"
    base.LOG_FILE = OUT_LOG
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path

    try:
        log("Baixando Fiendish_LLAMA_3B.i1-Q4_K_M.gguf (2.09 GiB) para staging temporario...")
        ok = base.download_turbo(MODEL_URL, model_path)
        assert ok and model_path.exists(), "Falha no download do Fiendish_LLAMA_3B"

        profiles = [
            (
                "cpu_opt_12c_f16",
                "CPU Pura AVX2 Otimizada (b12420, -t 12 -tb 14 -C 0x5555550 -fa 1 -ctk f16 -ctv f16 --cache-reuse 256 --prio 2 --poll 100)",
                ["--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1", "-t", "12", "-tb", "14", "-C", "0x5555550", "-fa", "1", "-ctk", "f16", "-ctv", "f16", "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1"],
                False,
            ),
            (
                "cpu_opt_7c_q8k_f16v",
                "CPU Pura Banda DDR4 (-t 7 -tb 14 -C 0x5555555 -fa 1 -ctk q8_0 -ctv f16 --cache-reuse 256 --prio 2 --poll 100)",
                ["--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1", "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "q8_0", "-ctv", "f16", "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1"],
                False,
            ),
            (
                "gpu_vulkan_rx580",
                "GPU RX 580 8GB Vulkan (-ngl 99 --fit off -fa 1 -t 7 -tb 14 -C 0x5555555 -ctk f16 -ctv f16 --cache-reuse 256 + GGML_VK_*)",
                ["-ngl", "99", "--fit", "off", "-c", "4096", "-cb", "-np", "1", "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "f16", "-ctv", "f16", "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1"],
                True,
            ),
        ]

        results: list[dict[str, Any]] = [
            {
                "id": "kobold_v5_baseline",
                "title": "KoboldCPP v1.125.1 Baseline (--usecpu --usemmap --threads 10 --blasthreads 12)",
                "is_gpu": False,
                "status": base_rec["status"],
                "boot_seconds": base_rec["boot_seconds"],
                "avg_ttft_s": base_rec["avg_ttft_s"],
                "avg_tg_tps": base_rec["avg_tg_tps"],
                "scoring": base_rec["scoring"],
                "tdr": {"display_4101_count": 0, "wer_141_count": 0, "watchdog_dmp_count": 0},
            }
        ]
        for pid, title, args, is_gpu in profiles:
            results.append(run_profile(pid, title, args, is_gpu, model_path))

        out_doc = {
            "model": "Fiendish_LLAMA_3B (i1-Q4_K_M, 2.09 GiB)",
            "engine_tuned": str(LLAMA_SERVER_BIN),
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "profiles": results,
        }
        OUT_JSON.write_text(json.dumps(out_doc, indent=2, ensure_ascii=False), encoding="utf-8")
        log(f"\nCONCLUIDO! Prova salva em {OUT_JSON}")
        return 0
    finally:
        kill_port_5001()
        model_path.unlink(missing_ok=True)
        cleanup_all_staging()


if __name__ == "__main__":
    sys.exit(main())
