# -*- coding: utf-8 -*-
"""AETHERMIND — Mythos family benchmark: 13 areas / 39 tests + 10 Opus Hard + speed.

Zero-shot (temperature 0, thinking OFF), same validators as run_omega_world_beater_v4.py.
CPU-only (Xeon E5-2697 v3), ABOVE_NORMAL priority. Models are downloaded one by one and
removed after the bench if disk is tight. Results: F:\\data\\proof_mythos_bench.json
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, r"F:\rotor-llm")
import run_autonomous_lambda_battery as base  # noqa: E402
import run_omega_world_beater_v4 as v4  # noqa: E402
from run_omega_breakthrough_arena import check_ast_and_func, extract_required_func_name  # noqa: E402

SERVER = Path(r"F:\AetherMind_LLM\bin\llama-server.exe")
MODEL_DIR = Path(r"F:\data\models\mythos")
OUT_JSON = Path(r"F:\data\proof_mythos_bench.json")
LOG = Path(r"F:\data\mythos_bench.log")
SRV_LOG = Path(r"F:\data\mythos_bench_server.log")
PORT = v4.PORT
HF = "https://huggingface.co"

MODELS = [
    {"id": "mythos_nano_3b_q5km", "name": "Mythos-Nano 3B", "quant": "Q5_K_M", "params": "3B",
     "url": f"{HF}/squ11z1/Mythos-nano/resolve/main/mythos-nano-Q5_K_M.gguf", "file": "mythos-nano-Q5_K_M.gguf", "keep": True},
    {"id": "mythos_nano_heretic_3b_q4km", "name": "Mythos-Nano-Heretic 3B", "quant": "Q4_K_M", "params": "3B",
     "url": f"{HF}/mradermacher/Mythos-nano-heretic-GGUF/resolve/main/Mythos-nano-heretic.Q4_K_M.gguf", "file": "Mythos-nano-heretic.Q4_K_M.gguf", "keep": True},
    {"id": "qwythos_9b_q4km", "name": "Qwythos 9B Claude-Mythos", "quant": "Q4_K_M", "params": "9B",
     "url": f"{HF}/empero-ai/Qwythos-9B-Claude-Mythos-5-1M-GGUF/resolve/main/Qwythos-9B-Claude-Mythos-5-1M-Q4_K_M.gguf", "file": "Qwythos-9B-Claude-Mythos-5-1M-Q4_K_M.gguf", "keep": False},
]


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    have = tmp.stat().st_size if tmp.exists() else 0
    req = urllib.request.Request(url, headers={"User-Agent": "AetherMind/1.0", **({"Range": f"bytes={have}-"} if have else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length", 0)) + have
        if r.status == 200 and have:
            have = 0
        mode = "ab" if have else "wb"
        t0 = time.time(); last = t0
        with open(tmp, mode) as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                if time.time() - last > 20:
                    last = time.time()
                    log(f"    download {tmp.stat().st_size/1024**3:.2f}/{total/1024**3:.2f} GiB")
    tmp.replace(dest)


def boot(model: Path) -> subprocess.Popen | None:
    base.kill_llama()
    cmd = [str(SERVER), "-m", str(model), "--host", "127.0.0.1", "--port", str(PORT),
           "--device", "none", "-ngl", "0", "-t", "10", "-tb", "12", "-C", "0x5555500",
           "-c", "4096", "-np", "1", "-fa", "1", "-ctk", "q8_0", "-ctv", "q8_0",
           "-b", "512", "-ub", "256", "--metrics", "--jinja", "--fit", "off", "-cram", "0"]
    flog = open(SRV_LOG, "w", encoding="utf-8")
    p = subprocess.Popen(cmd, stdout=flog, stderr=subprocess.STDOUT, creationflags=0x00008000)
    t0 = time.time()
    while time.time() - t0 < 240:
        if p.poll() is not None:
            return None
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1.0) as r:
                if r.status == 200:
                    log(f"  server online em {time.time()-t0:.1f}s")
                    return p
        except Exception:
            time.sleep(0.5)
    return None


def speed_probe() -> dict:
    tgs, pps = [], []
    for i in range(3):
        body = {"messages": [{"role": "user", "content": "Explique em um paragrafo como funciona o cache de CPU."}],
                "max_tokens": 160, "temperature": 0.0, "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode())
        t = d.get("timings", {})
        if i > 0:  # descarta aquecimento
            tgs.append(float(t.get("predicted_per_second", 0)))
            pps.append(float(t.get("prompt_per_second", 0)))
    return {"tg_tps": round(statistics.mean(tgs), 2), "pp_tps": round(statistics.mean(pps), 2)}


def bench_model(m: dict, path: Path) -> dict:
    res = {"id": m["id"], "name": m["name"], "quant": m["quant"], "params": m["params"],
           "size_gb": round(path.stat().st_size / 1024**3, 2)}
    p = boot(path)
    if p is None:
        res["status"] = "BOOT_FAILED"
        return res
    try:
        res["speed"] = speed_probe()
        log(f"  velocidade: {res['speed']}")
        call_tgs, areas, a_total = [], {}, 0
        for area in base.BENCHMARK_SUITE:
            a_id = area["area_id"]; ok_n = 0
            for test in area["tests"]:
                prompt = test["prompt"]
                validator = test.get("verify") or test.get("validator")
                is_code = (test.get("schema_type") == "python_func" or "Escreva em Python" in prompt or "função `" in prompt)
                np_hint = int(test.get("n_predict", 64))
                eff = prompt.replace("/no_think", "").strip()
                if is_code:
                    eff += "\nResponda APENAS com a funcao Python pura, sem comentarios, sem markdown."
                try:
                    raw, _, _, tg = v4.chat_call_v4([{"role": "user", "content": eff}],
                                                    max_tokens=min(1024, max(640, np_hint * 6)), temperature=0.0,
                                                    disable_thinking_qwen=True, is_qwen=True, timeout_s=240.0)
                    if tg > 0:
                        call_tgs.append(tg)
                    ok = base.eval_area_validator(validator, v4.extract_clean_text(raw) or raw, is_code=is_code)
                except Exception as e:  # noqa: BLE001
                    log(f"    [WARN {test.get('id')}] {e}")
                    ok = False
                ok_n += int(bool(ok))
            a_total += ok_n
            areas[a_id] = {"passed": ok_n, "total": len(area["tests"])}
            log(f"    [13A] {a_id:30s}: {ok_n}/{len(area['tests'])}")
        res["areas_score"] = a_total
        res["areas_detail"] = areas
        opus, opus_n = {}, 0
        for test in base.OPUS_10_TESTS:
            tid = test["id"]; prompt = test["prompt"]; asserts = test["assertions"]
            fn = extract_required_func_name(prompt, asserts)
            st, passed = "FAIL", False
            try:
                raw, _, _, tg = v4.chat_call_v4(
                    [{"role": "system", "content": "Responda APENAS com codigo Python valido e completo dentro de um bloco ```python ... ```, sem texto extra."},
                     {"role": "user", "content": prompt}],
                    max_tokens=1024, temperature=0.0, disable_thinking_qwen=True, is_qwen=True, timeout_s=300.0)
                if tg > 0:
                    call_tgs.append(tg)
                code = v4.clean_model_code(raw)
                ast_ok, ast_err = check_ast_and_func(code, fn)
                ver = base.formal_verifier.verify_python_code(code, asserts, timeout_s=8.0) if ast_ok else None
                if ver is not None and ver.passed:
                    passed, st = True, "PASS"
                else:
                    st = "FAIL (" + str(ast_err if not ast_ok else (ver.counterexample or ver.details or "formal"))[:60] + ")"
            except Exception as e:  # noqa: BLE001
                st = f"ERROR ({str(e)[:50]})"
            opus_n += int(passed)
            opus[tid] = {"passed": passed, "result": st}
            log(f"    [Opus] {tid:40s}: {st}")
        res["opus_score"] = opus_n
        res["opus_detail"] = opus
        res["pts"] = a_total + opus_n * 10
        res["avg_tg_all_calls"] = round(statistics.mean(call_tgs), 2) if call_tgs else 0.0
        res["status"] = "COMPLETED"
        log(f"  [=] {m['name']} [{m['quant']}]: 13A {a_total}/39 | Opus {opus_n}/10 | Pts={res['pts']} | TG={res['speed']['tg_tps']} t/s")
        return res
    finally:
        base.kill_llama()


def main() -> int:
    done = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"models": []}
    done_ids = {x["id"] for x in done["models"] if x.get("status") == "COMPLETED"}
    only = sys.argv[1:]
    for m in MODELS:
        if m["id"] in done_ids or (only and m["id"] not in only):
            continue
        path = MODEL_DIR / m["file"]
        log(f"=== {m['name']} [{m['quant']}] ===")
        if not path.exists():
            log("  baixando...")
            download(m["url"], path)
        r = bench_model(m, path)
        done["models"] = [x for x in done["models"] if x["id"] != m["id"]] + [r]
        OUT_JSON.write_text(json.dumps(done, indent=2, ensure_ascii=False), encoding="utf-8")
        if not m["keep"] and path.exists():
            path.unlink()
            log("  GGUF removido para liberar disco")
    log("[DONE]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
