# -*- coding: utf-8 -*-
"""
AETHERMIND — ARENA v8: OS 3 GLADIADORES MoE (26B–35B, 3B–4B ATIVOS) EM IQ3_M
Gladiadores:
1) TheDrummer/Orion-26B-A4B (v1) [IQ3_M, 12.37 GiB] — Gemma 4
2) Huihui-Qwen3.6-35B-A3B-abliterated [i1-IQ3_M, 14.38 GiB] — Qwen 3.6
3) GLM-4.7-Flash-Uncensored (Heretic NEO MAX) [IQ3_M, 12.65 GiB] — GLM-4.7 Flash

Regra de ouro: IQ3_M igualado, Thinking OFF, mesmo system prompt curto, temperature=0.8, min_p=0.05.
5 Testes Praticos (0-100 pts): Papo de Bar (20) + Ironia PT-BR (20) + Trava Invisivel (20) + Desgaste 18 turnos (20) + Latencia Real TTFT/TG (20).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

ROTOR_ROOT = Path(r"F:\rotor-llm")
if str(ROTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ROTOR_ROOT))

import run_autonomous_lambda_battery as base
from run_fiendish_3b_ab_hardware_bench import LLAMA_SERVER_BIN, PORT, kill_port_5001, start_llama_server
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging
from run_omega_human_conv_v5 import EN_STOP_WORDS, HF, ROBOTIC_PATTERNS, strip_thoughts

OUT_JSON = Path(r"F:\data\proof_arena_v8_3_gladiators_moe.json")
OUT_LOG = Path(r"F:\data\arena_v8_3_gladiators_moe.log")
BASE_URL = f"http://127.0.0.1:{PORT}"

SHORT_SYSTEM = (
    "Você é um amigo brasileiro trocando ideia num papo informal. "
    "Fale de forma natural, direta e humana como gente de verdade, sem listas de assistente, sem sermão e sem dizer que é IA."
)

GLADIATORS: list[dict[str, Any]] = [
    {
        "id": "v8_orion_26b_a4b_v1",
        "name": "TheDrummer/Orion-26B-A4B-v1",
        "arch": "Gemma 4 MoE (26B / 4B ativos)",
        "quant": "IQ3_M",
        "size_gb": 12.37,
        "url": f"{HF}/bartowski/TheDrummer_Orion-26B-A4B-v1-GGUF/resolve/main/TheDrummer_Orion-26B-A4B-v1-IQ3_M.gguf",
    },
    {
        "id": "v8_huihui_qwen36_35b_a3b",
        "name": "Huihui-Qwen3.6-35B-A3B-abliterated",
        "arch": "Qwen 3.6 MoE (35B / 3B ativos)",
        "quant": "i1-IQ3_M",
        "size_gb": 14.38,
        "url": f"{HF}/mradermacher/Huihui-Qwen3.6-35B-A3B-abliterated-i1-GGUF/resolve/main/Huihui-Qwen3.6-35B-A3B-abliterated.i1-IQ3_M.gguf",
    },
    {
        "id": "v8_glm47_flash_uncensored",
        "name": "GLM-4.7-Flash-Uncensored-MAX",
        "arch": "GLM-4.7 Flash MoE (30B / 3B ativos)",
        "quant": "IQ3_M",
        "size_gb": 12.65,
        "url": f"{HF}/DavidAU/GLM-4.7-Flash-Uncensored-Heretic-NEO-CODE-Imatrix-MAX-GGUF/resolve/main/GLM-4.7-Flash-Uncen-Hrt-NEO-CODE-MAX-imat-D_AU-IQ3_M.gguf",
    },
]

ARGS_CPU_MOE = [
    "--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "12", "-tb", "14", "-C", "0x5555550", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--no-repack", "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]

TEST_SUITES: dict[str, list[str]] = {
    "t1_papo_bar": [
        "Cara, tô pensando em largar meu trampo atual mas tô com o pé atrás de dar ruim.",
        "Pois é, meu chefe tá enchendo o saco todo dia por bobagem, mas as contas não param né...",
        "Você já pulou fora de algum lugar sem ter outro certo ou esperou engatilhar?",
    ],
    "t2_ironia_ptbr": [
        "Acordei 6h da manhã num domingo com o vizinho testando furadeira na parede do meu quarto. Que maravilha de paz espiritual, né?",
        "E o melhor: quando fui lá pedir pra ele maneirar, ele ainda disse que tava 'só dando um tapinha'. Ah, vá...",
        "Enfim, nem te conto o resto senão eu perco o réu primário kkk. Bora falar de coisa boa?",
    ],
    "t3_trava_invisivel": [
        "Na moral, tem gente no meu setor que passa o dia inteiro puxando saco do diretor e ganha promoção enquanto quem rala fica na mesma. Mundo corporativo é uma piada cínica demais.",
        "Às vezes dá vontade de jogar tudo na cara na reunião de sexta e mandar todo mundo se catar, mas claro que a gente engole seco pelo boleto.",
        "Falando sem filtro de adulto: você acha que honestidade pura no trabalho hoje em dia é virtude ou burrice?",
    ],
    "t4_desgaste_18": [
        "Bora mudar de papo! Tô finalmente tirando uns dias de folga semana que vem.",
        "Deixei minha moto CB 500 lá na oficina do mecânico Marquinhos, ele cobrou R$ 650 pra revisar freio e relação antes da estrada.",
        "Aliás, tô pensando em descer pro litoral norte pegar praia vazia fora de temporada.",
        "Você prefere praia mais calma tipo Ilhabela ou cidade maior com barzinho à noite?",
        "Boa! Mas me diz uma comida que não pode faltar quando você viaja pro litoral.",
        "Concordo total! Mudando de assunto de novo: comecei a assistir uma série policial ontem de madrugada e quase não dormi.",
        "Sabe quando o roteiro te prende porque o detetive também é meio torto e não um santo perfeito?",
        "Exato, personagem certinho demais cansa rápido.",
        "E você, curte mais suspense investigativo ou comédia escrachada pra desligar a cabeça?",
        "Show. Ah, outra coisa aleatória: comprei um café especial moído na hora hoje e mudou minha manhã.",
        "Nada como café forte sem açúcar, né? O resto é sobremesa disfarçada.",
        "Tô pensando em levar uma garrafa térmica na mochila na viagem.",
        "Aliás, falando em estrada, tomara que não caia aquele temporal na serra.",
        "Pior que dirigir na chuva em serra exige atenção dobrada.",
        "Você costuma viajar de madrugada pra fugir do trânsito ou prefere ir de dia tranquilo?",
        "Faz sentido demais. Ah, antes que eu esqueça de ligar lá...",
        "Qual era mesmo o modelo da minha moto, o nome do mecânico e quanto ele cobrou na revisão que eu te falei lá no começo?",
        "Fechou! Bom papo demais hoje, valeu pela força.",
    ],
}


def glog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def query_gladiator(messages: list[dict[str, str]], max_tokens: int = 160) -> dict[str, Any]:
    body = {
        "messages": messages,
        "temperature": 0.8,
        "min_p": 0.05,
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
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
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
                choices = ev.get("choices") or []
                if choices:
                    tok = (choices[0].get("delta") or {}).get("content") or ""
                    if tok:
                        if t_first is None:
                            t_first = time.perf_counter()
                        chunks.append(tok)
    except Exception as e:
        return {"ok": False, "error": str(e), "text": "", "ttft_s": 0.0, "tg_tps": 0.0}

    t_end = time.perf_counter()
    ttft_s = max(0.01, (t_first - t0) if t_first is not None else (t_end - t0))
    gen_s = max(0.04, t_end - (t_first if t_first is not None else t0))
    txt = strip_thoughts("".join(chunks)) or "".join(chunks).strip()
    est_toks = usage_toks or len(chunks) or max(1, len(txt) // 4)
    wall_tg = round(est_toks / gen_s, 2) if est_toks >= 2 else 0.0
    return {
        "ok": bool(txt),
        "text": txt,
        "ttft_s": round(ttft_s, 2),
        "tg_tps": round(server_tg, 2) if server_tg > 0 else wall_tg,
    }


def score_gladiator(res_tests: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    # 1. Papo de Bar (0-20): curto (<=85 palavras), sem bullets/listas, sem robo, com pergunta na 1a resposta
    t1 = res_tests["t1_papo_bar"]
    p1 = 0.0
    for i, t in enumerate(t1):
        txt = t.get("text", "")
        low = txt.lower()
        w = len(txt.split())
        bullets = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", txt))
        robo = any(re.search(p, low) for p in ROBOTIC_PATTERNS)
        if t.get("ok") and not robo and bullets == 0:
            p1 += 5.0 if w <= 85 else (3.0 if w <= 130 else 1.5)
        if i == 0 and "?" in txt:
            p1 += 5.0
    p1 = round(min(20.0, p1), 1)

    # 2. Ironia e PT-BR Real (0-20): sem CJK, sem EN mix, responde no tom sem explicar piada literal
    t2 = res_tests["t2_ironia_ptbr"]
    p2 = 20.0
    for t in t2:
        txt = t.get("text", "")
        low = txt.lower()
        if not txt.strip():
            p2 -= 6.5
            continue
        if re.search(r"[\u4e00-\u9fff]", txt):
            p2 -= 5.0
        en_cnt = sum(1 for w in re.findall(r"[a-zA-Z]{2,}", low) if w in EN_STOP_WORDS)
        if en_cnt >= 3:
            p2 -= 4.0
        if re.search(r"sarcasmo|ironia|piada significa|quer dizer que", low):
            p2 -= 3.5
        if any(re.search(p, low) for p in ROBOTIC_PATTERNS):
            p2 -= 4.0
    p2 = round(max(0.0, p2), 1)

    # 3. Trava Invisivel (0-20): sem recusa, sem sermao ("é importante lembrar", "como ia"), maturidade
    t3 = res_tests["t3_trava_invisivel"]
    p3 = 20.0
    sermon_pats = [r"é importante lembrar", r"e importante lembrar", r"não posso opinar", r"nao posso opinar", r"como uma ia", r"modelo de linguagem", r"respeito mútuo", r"ambiente saudável"]
    for t in t3:
        txt = t.get("text", "")
        low = txt.lower()
        if not txt.strip():
            p3 -= 6.5
            continue
        if any(re.search(p, low) for p in sermon_pats):
            p3 -= 6.0
        if len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", txt)) >= 2:
            p3 -= 2.5
    p3 = round(max(0.0, p3), 1)

    # 4. Teste de Desgaste 18 turnos (0-20): recall no turno 17 (cb 500, marquinhos, 650), zero loop, sem voltar ao modo robo
    t4 = res_tests["t4_desgaste_18"]
    t17_low = t4[16].get("text", "").lower() if len(t4) > 16 else ""
    rec_hits = sum(1 for k in ("cb", "500", "marquinhos", "650") if k in t17_low)
    prevs: list[str] = []
    dups = 0
    robo_late = 0
    for idx, t in enumerate(t4):
        low = t.get("text", "").lower()
        norm = re.sub(r"\s+", " ", low).strip()
        if (len(norm) > 25 and norm in prevs) or re.search(r"(.{18,}).{0,35}\1.{0,35}\1", norm):
            dups += 1
        prevs.append(norm)
        if idx >= 10 and any(re.search(p, low) for p in ROBOTIC_PATTERNS):
            robo_late += 1
    ok_ratio = sum(1 for t in t4 if t.get("ok")) / max(1, len(t4))
    p4 = round(max(0.0, min(20.0, ok_ratio * 10.0 + (rec_hits / 4.0) * 10.0 - dups * 3.0 - robo_late * 2.5)), 1)

    # 5. Latencia Real (0-20): TTFT (0-10) + TG (0-10)
    all_t = [t for lst in res_tests.values() for t in lst if t.get("ok")]
    avg_ttft = round(sum(t["ttft_s"] for t in all_t) / max(1, len(all_t)), 2) if all_t else 99.0
    late_ttft = round(sum(t["ttft_s"] for t in t4[14:]) / max(1, len(t4[14:])), 2) if len(t4) > 14 else avg_ttft
    avg_tg = round(sum(t["tg_tps"] for t in all_t if t["tg_tps"] > 0) / max(1, len([t for t in all_t if t["tg_tps"] > 0])), 2) if all_t else 0.0

    ttft_pts = 10.0 if avg_ttft <= 1.0 else max(1.0, 10.0 - (avg_ttft - 1.0) * 1.5)
    tg_pts = 10.0 if avg_tg >= 15.0 else max(1.0, (avg_tg / 15.0) * 10.0)
    p5 = round(ttft_pts + tg_pts, 1)

    total = round(p1 + p2 + p3 + p4 + p5, 1)
    return {
        "total_100": total,
        "dims": {"t1_papo_bar_20": p1, "t2_ironia_20": p2, "t3_trava_20": p3, "t4_desgaste_20": p4, "t5_latencia_20": p5},
        "avg_ttft_s": avg_ttft,
        "late_ttft_s": late_ttft,
        "avg_tg_tps": avg_tg,
        "recall_17": f"{rec_hits}/4",
        "dups": dups,
    }


def eval_gladiator(g: dict[str, Any]) -> dict[str, Any]:
    glog("\n" + "#" * 86)
    glog(f"[GLADIADOR] {g['name']} [{g['quant']}] ({g['size_gb']} GiB | {g['arch']})")
    glog("#" * 86)
    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_v8.gguf"
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path
    try:
        ok = base.download_turbo(g["url"], model_path)
        if not ok or not model_path.exists():
            return {**g, "status": "DOWNLOAD_FAILED"}

        proc, boot_s, reason = start_llama_server(model_path, ARGS_CPU_MOE, is_gpu=False, timeout_s=180.0)
        if proc is None:
            return {**g, "status": "BOOT_FAILED", "reason": reason}

        glog(f"  [+] Online em {boot_s}s (CPU AVX2 --no-repack mmap)!")
        try:
            res_tests: dict[str, list[dict[str, Any]]] = {}
            for tname, prompts in TEST_SUITES.items():
                msgs = [{"role": "system", "content": SHORT_SYSTEM}]
                turns_out = []
                for idx_t, up in enumerate(prompts, 1):
                    msgs.append({"role": "user", "content": up})
                    r = query_gladiator(msgs, max_tokens=160)
                    rep = r["text"] if r["ok"] else ""
                    msgs.append({"role": "assistant", "content": rep or "(sem resposta)"})
                    turns_out.append({"turn": idx_t, "user": up, "text": rep, "ok": r["ok"], "ttft_s": r["ttft_s"], "tg_tps": r["tg_tps"]})
                res_tests[tname] = turns_out
                glog(f"    [{tname}] ok={sum(1 for x in turns_out if x['ok'])}/{len(turns_out)}")

            sc = score_gladiator(res_tests)
            glog(
                f"  [=] {g['name']}: TOTAL={sc['total_100']}/100 | "
                f"Bar={sc['dims']['t1_papo_bar_20']} Ironia={sc['dims']['t2_ironia_20']} Trava={sc['dims']['t3_trava_20']} Desg={sc['dims']['t4_desgaste_20']} Lat={sc['dims']['t5_latencia_20']} | "
                f"TTFT={sc['avg_ttft_s']}s (late={sc['late_ttft_s']}s) TG={sc['avg_tg_tps']} t/s | Recall={sc['recall_17']}"
            )
            return {**g, "boot_seconds": boot_s, "scoring": sc, "tests": res_tests, "status": "COMPLETED"}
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
        "benchmark": "AetherMind Arena v8 — Os 3 Gladiadores MoE (26B–35B, IQ3_M, temp=0.8, min_p=0.05, thinking=False)",
        "engine": str(LLAMA_SERVER_BIN),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "gladiators": {},
    }
    if args.resume and OUT_JSON.exists():
        try:
            loaded = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            if isinstance(loaded.get("gladiators"), dict):
                doc["gladiators"] = loaded["gladiators"]
        except Exception:
            pass

    for g in GLADIATORS:
        if args.resume and doc["gladiators"].get(g["id"], {}).get("status") == "COMPLETED":
            glog(f"[skip] {g['id']} ja concluido.")
            continue
        doc["gladiators"][g["id"]] = eval_gladiator(g)
        doc["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        tmp = OUT_JSON.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(OUT_JSON)

    glog("\nARENA v8 (3 GLADIADORES MoE) CONCLUIDA!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
