# -*- coding: utf-8 -*-
"""AETHERMIND — Full Baseline + Lambda-RLM (Omega-RLM v4.2) Benchmark on All 5 Accessible Distillation Models.

Models (all 5 accessible GGUFs from the user's distillation list):
  1. LFM2.5-2.6B-Fable5-Coding-Agent [Q4_K_M] (1.56 GiB)
  2. Midas-FableAgent-8B [i1-Q4_K_M] (4.68 GiB)
  3. Mythos-Nano 3B [Q5_K_M] (2.07 GiB)
  4. Mythos-Nano-Heretic 3B [Q4_K_M] (1.80 GiB)
  5. Qwythos 9B Claude-Mythos [Q4_K_M] (5.24 GiB)

Protocol (exact parity with run_omega_world_beater_v4.py):
  - Speed probe (TG & PP, 3 runs discarding warmup)
  - Phase A: Baseline Zero-Shot (13 Areas / 39 tests, temp=0, thinking OFF)
  - Phase B: Lambda-RLM (Omega-RLM v4.2 repair on failed 13-area items, budget=768)
  - Phase C: 10 Opus Hard Challenges (Baseline 1024 tok -> Lambda-RLM 3-turn formal repair + fresh rewrite)
  - Saves incremental proof after every model to F:\\data\\proof_distill_5_lambda_rlm.json
"""
from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, r"F:\rotor-llm")
import run_autonomous_lambda_battery as base  # noqa: E402
import run_mythos_bench as mb  # noqa: E402
import run_omega_world_beater_v4 as v4  # noqa: E402
from run_omega_breakthrough_arena import check_ast_and_func, extract_required_func_name  # noqa: E402

SERVER = Path(r"F:\AetherMind_LLM\bin\llama-server.exe")
OUT_JSON = Path(r"F:\data\proof_distill_5_lambda_rlm.json")
LOG = Path(r"F:\data\distill_5_lambda_rlm.log")
SRV_LOG = Path(r"F:\data\distill_5_lambda_rlm_server.log")
PORT = v4.PORT
HF = "https://huggingface.co"

MODELS = [
    {
        "id": "lfm25_26b_fable5_coding_q4km",
        "name": "LFM2.5-2.6B-Fable5-Coding-Agent",
        "quant": "Q4_K_M",
        "params": "2.6B",
        "is_qwen": False,
        "url": f"{HF}/AyoubChLin/lfm2.5-2.6B-fable5-coding-agent-GGUF/resolve/main/lfm2.5-2.6b-fable5-coding-agent-Q4_K_M.gguf",
        "path": Path(r"F:\data\models\fable_distill\lfm2.5-2.6b-fable5-coding-agent-Q4_K_M.gguf"),
        "keep": False,
    },
    {
        "id": "midas_fableagent_8b_i1_q4km",
        "name": "Midas-FableAgent-8B",
        "quant": "i1-Q4_K_M",
        "params": "8B",
        "is_qwen": True,
        "url": f"{HF}/mradermacher/Midas-FableAgent-8B-i1-GGUF/resolve/main/Midas-FableAgent-8B.i1-Q4_K_M.gguf",
        "path": Path(r"F:\data\models\fable_distill\Midas-FableAgent-8B.i1-Q4_K_M.gguf"),
        "keep": False,
    },
    {
        "id": "mythos_nano_3b_q5km",
        "name": "Mythos-Nano 3B",
        "quant": "Q5_K_M",
        "params": "3B",
        "is_qwen": True,
        "url": f"{HF}/squ11z1/Mythos-nano/resolve/main/mythos-nano-Q5_K_M.gguf",
        "path": Path(r"F:\data\models\mythos\mythos-nano-Q5_K_M.gguf"),
        "keep": True,
    },
    {
        "id": "mythos_nano_heretic_3b_q4km",
        "name": "Mythos-Nano-Heretic 3B",
        "quant": "Q4_K_M",
        "params": "3B",
        "is_qwen": True,
        "url": f"{HF}/mradermacher/Mythos-nano-heretic-GGUF/resolve/main/Mythos-nano-heretic.Q4_K_M.gguf",
        "path": Path(r"F:\data\models\mythos\Mythos-nano-heretic.Q4_K_M.gguf"),
        "keep": True,
    },
    {
        "id": "qwythos_9b_q4km",
        "name": "Qwythos 9B Claude-Mythos",
        "quant": "Q4_K_M",
        "params": "9B",
        "is_qwen": True,
        "url": f"{HF}/empero-ai/Qwythos-9B-Claude-Mythos-5-1M-GGUF/resolve/main/Qwythos-9B-Claude-Mythos-5-1M-Q4_K_M.gguf",
        "path": Path(r"F:\data\models\mythos\Qwythos-9B-Claude-Mythos-5-1M-Q4_K_M.gguf"),
        "keep": False,
    },
]


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def boot_with_budget(model: Path) -> subprocess.Popen | None:
    base.kill_llama()
    cmd = [
        str(SERVER), "-m", str(model), "--host", "127.0.0.1", "--port", str(PORT),
        "--device", "none", "-ngl", "0", "-t", "10", "-tb", "12", "-C", "0x5555500",
        "-c", "4096", "-np", "1", "-fa", "1", "-ctk", "q8_0", "-ctv", "q8_0",
        "-b", "512", "-ub", "256", "--cache-reuse", "256",
        "--reasoning-budget", "768", "--metrics", "--jinja", "--fit", "off", "-cram", "0",
    ]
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


def bench_model_lambda(m: dict[str, Any]) -> dict[str, Any]:
    path: Path = m["path"]
    is_qwen = bool(m.get("is_qwen", True))
    res: dict[str, Any] = {
        "id": m["id"],
        "name": m["name"],
        "quant": m["quant"],
        "params": m["params"],
        "size_gb": round(path.stat().st_size / 1024**3, 2),
    }
    p = boot_with_budget(path)
    if p is None:
        res["status"] = "BOOT_FAILED"
        return res
    try:
        v4.GOVERNOR.light_mode = False
        res["speed"] = mb.speed_probe()
        log(f"  velocidade: {res['speed']}")

        call_tgs: list[float] = []
        failed_13: list[tuple[str, dict[str, Any], bool, str]] = []
        areas_state: dict[str, Any] = {}
        base_13 = 0

        log("  [*] Fase A: Baseline Zero-Shot (13 Areas / 39 provas)...")
        for area in base.BENCHMARK_SUITE:
            a_id = area["area_id"]
            a_pass = 0
            for test in area["tests"]:
                prompt = test["prompt"]
                validator = test.get("verify") or test.get("validator")
                is_code = (test.get("schema_type") == "python_func" or "Escreva em Python" in prompt or "função `" in prompt)
                np_hint = int(test.get("n_predict", 64))
                eff = prompt.replace("/no_think", "").strip()
                if is_code:
                    eff += "\nResponda APENAS com a funcao Python pura, sem comentarios, sem markdown."
                raw = ""
                try:
                    raw, _, _, tg = v4.chat_call_v4(
                        [{"role": "user", "content": eff}],
                        max_tokens=min(1024, max(640, np_hint * 6)),
                        temperature=0.0,
                        disable_thinking_qwen=True,
                        is_qwen=is_qwen,
                        timeout_s=180.0,
                    )
                    if tg > 0:
                        call_tgs.append(tg)
                    ok = base.eval_area_validator(validator, v4.extract_clean_text(raw) or raw, is_code=is_code)
                except Exception as e:  # noqa: BLE001
                    log(f"    [WARN 13A {test.get('id')}] {e}")
                    ok = False
                if ok:
                    a_pass += 1
                    base_13 += 1
                else:
                    failed_13.append((a_id, test, is_code, raw))
            areas_state[a_id] = {"baseline_passed": a_pass, "passed": a_pass, "total": len(area["tests"])}
            log(f"    [Base 13A] {a_id:30s}: {a_pass}/{len(area['tests'])}")

        final_13 = base_13
        rlm_toks = 0
        rlm_secs = 0.0
        if failed_13:
            log(f"  [*] Fase B: Lambda-RLM (Omega-RLM v4.2) reparando {len(failed_13)} falhas nas 13 Areas...")
            for a_id, test, is_code, prev_raw in failed_13:
                validator = test.get("verify") or test.get("validator")
                try:
                    if is_code:
                        req_fn = extract_required_func_name(test["prompt"])
                        prev_c = v4.clean_model_code(prev_raw)
                        _, fixed, tk, sc, _ = v4.omega_rlm_v4_repair_code(
                            test["prompt"], prev_c, "Saida reprovada no validador funcional da area.",
                            req_fn, is_qwen=is_qwen, area_validator=validator,
                        )
                    else:
                        _, fixed, tk, sc = v4.omega_rlm_v4_repair_text(
                            test["prompt"], v4.extract_clean_text(prev_raw) or prev_raw, validator, is_qwen=is_qwen
                        )
                    rlm_toks += tk
                    rlm_secs += sc
                    if fixed:
                        final_13 += 1
                        areas_state[a_id]["passed"] += 1
                        log(f"    [RLM-OK] {test.get('id')} recuperado!")
                except Exception as e:  # noqa: BLE001
                    log(f"    [WARN RLM 13A {test.get('id')}] {e}")

        log("  [*] Fase C: 10 Desafios Opus Hard (Baseline -> Lambda-RLM 3 Turnos)...")
        opus_base = 0
        opus_final = 0
        opus_det: dict[str, Any] = {}
        for test in base.OPUS_10_TESTS:
            tid = test["id"]
            prompt = test["prompt"]
            asserts = test["assertions"]
            fn = extract_required_func_name(prompt, asserts)
            passed = False
            st = "FAIL"
            try:
                raw_b, _, _, tg = v4.chat_call_v4(
                    [
                        {"role": "system", "content": "Responda APENAS com codigo Python valido e completo dentro de um bloco ```python ... ```, sem texto extra."},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=1024,
                    temperature=0.0,
                    disable_thinking_qwen=True,
                    is_qwen=is_qwen,
                    timeout_s=240.0,
                )
                if tg > 0:
                    call_tgs.append(tg)
                code_b = v4.clean_model_code(raw_b)
                ast_ok, ast_err = check_ast_and_func(code_b, fn)
                ver_b = base.formal_verifier.verify_python_code(code_b, asserts, timeout_s=8.0) if ast_ok else None
                if ver_b is not None and ver_b.passed:
                    opus_base += 1
                    opus_final += 1
                    passed = True
                    st = "PASS (Baseline)"
                else:
                    err_msg = ast_err if not ast_ok else (ver_b.counterexample or ver_b.details or "Falha formal")
                    _, fixed_op, tk, sc, last_err = v4.omega_rlm_v4_repair_code(
                        prompt, code_b, err_msg, fn, is_qwen=is_qwen, assertions=asserts
                    )
                    rlm_toks += tk
                    rlm_secs += sc
                    if fixed_op:
                        opus_final += 1
                        passed = True
                        st = "PASS (Lambda-RLM)"
                    else:
                        st = f"FAIL ({(last_err or err_msg)[:60]})"
            except Exception as e:  # noqa: BLE001
                st = f"ERROR ({str(e)[:50]})"
            opus_det[tid] = {"passed": passed, "result": st}
            log(f"    [Opus] {tid:40s}: {st}")

        pts_base = base_13 + opus_base * 10
        pts_final = final_13 + opus_final * 10
        rlm_wall_tps = round(rlm_toks / rlm_secs, 2) if rlm_secs > 0.2 and rlm_toks > 0 else 0.0
        res.update({
            "baseline_13_areas": base_13,
            "score_13_areas": final_13,
            "baseline_opus": opus_base,
            "score_opus": opus_final,
            "pts_baseline": pts_base,
            "pts_lambda_rlm": pts_final,
            "avg_tg_all_calls": round(statistics.mean(call_tgs), 2) if call_tgs else 0.0,
            "rlm_wall_tps": rlm_wall_tps,
            "areas_detail": areas_state,
            "opus_detail": opus_det,
            "status": "COMPLETED",
        })
        log(
            f"  [=] FINAL {m['name']} [{m['quant']}]: "
            f"13A {base_13}->{final_13}/39 | Opus {opus_base}->{opus_final}/10 | "
            f"Pts {pts_base}->{pts_final} | TG={res['speed']['tg_tps']} t/s (RLM Wall={rlm_wall_tps} t/s)"
        )
        return res
    finally:
        base.kill_llama()


def main() -> int:
    mb.LOG = LOG
    done = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"models": []}
    done_ids = {x["id"] for x in done["models"] if x.get("status") == "COMPLETED"}
    for m in MODELS:
        if m["id"] in done_ids:
            continue
        path: Path = m["path"]
        log(f"=== {m['name']} [{m['quant']}] (Baseline + Lambda-RLM) ===")
        if not path.exists():
            log("  baixando...")
            mb.download(m["url"], path)
        r = bench_model_lambda(m)
        done["models"] = [x for x in done["models"] if x["id"] != m["id"]] + [r]
        OUT_JSON.write_text(json.dumps(done, indent=2, ensure_ascii=False), encoding="utf-8")
        if not m["keep"] and path.exists():
            path.unlink()
            log("  GGUF removido para liberar disco")
    log("[DONE_ALL_5_LAMBDA_RLM]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
