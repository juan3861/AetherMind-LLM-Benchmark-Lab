# -*- coding: utf-8 -*-
"""
AETHERMIND — MASTER PIPELINE v6:
  Etapa 1: Duelo 7B (Human-Like-Qwen2.5-7B vs Kunoichi-DPO-v2-7B vs OpenHermes-2.5-Mistral-7B) em Q4_K_M
  Etapa 2: Varredura de Quantizacoes do Campeao 7B (IQ4_XS, Q4_K_M, Q5_K_M)
  Etapa 3: Varredura de Quantizacoes dos Melhores 4B (Gemma-4-E4B-it-SDFT_Heretic_RP e Human-Like-DPO-Qwen3-4B)
  Etapa 4: Grande Duelo Final Logico & Humanizado (0-100 pts, 100% foco em Humanizacao + Logica, sem peso de velocidade)
           comparando os campeoes de 1.5B, 2B, 3B, 4B e 7B!

Salva atomicamente em F:\data\proof_master_duelo_v6.json com suporte a --resume.
Monitoramento de TDR (Display 4101 / WER 141 / WATCHDOG) + fallback seguro em caso de VRAM cheia.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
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
    start_llama_server,
)
from run_omega_breakthrough_arena import C_REAL_STAGING_DIR, cleanup_all_staging
from run_omega_human_conv_v5 import EN_STOP_WORDS, HF, ROBOTIC_PATTERNS

OUT_JSON = Path(r"F:\data\proof_master_duelo_v6.json")
OUT_LOG = Path(r"F:\data\master_duelo_v6.log")

ARGS_GPU_FULL_F16 = [
    "-ngl", "99", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]
ARGS_GPU_FULL_Q8KV = [
    "-ngl", "99", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "7", "-tb", "14", "-C", "0x5555555", "-fa", "1", "-ctk", "q8_0", "-ctv", "q8_0",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]
ARGS_GPU_HYBRID_24 = [
    "-ngl", "24", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "8", "-tb", "14", "-C", "0x5555550", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]
ARGS_CPU_12C = [
    "--device", "none", "-ngl", "0", "--fit", "off", "-c", "4096", "-cb", "-np", "1",
    "-t", "12", "-tb", "14", "-C", "0x5555550", "-fa", "1", "-ctk", "f16", "-ctv", "f16",
    "--cache-reuse", "256", "--prio", "2", "--prio-batch", "2", "--poll", "100", "--poll-batch", "1",
]


def mlog(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_v6(doc: dict[str, Any]) -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    doc["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = OUT_JSON.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(OUT_JSON)


def run_v5_with_smart_gpu(pid: str, title: str, model_path: Path, size_gb: float) -> dict[str, Any]:
    """Tenta GPU Vulkan full f16 -> se VRAM apertar tenta GPU q8_0 KV -> hibrido 24 -> CPU 12C."""
    attempts = [
        ("gpu_vulkan_f16", ARGS_GPU_FULL_F16, True),
        ("gpu_vulkan_q8kv", ARGS_GPU_FULL_Q8KV, True),
        ("gpu_hybrid_24", ARGS_GPU_HYBRID_24, True),
        ("cpu_12c_fallback", ARGS_CPU_12C, False),
    ]
    if size_gb >= 5.2:
        attempts = attempts[1:]  # pula f16 full para 5.2+ GiB para evitar OOM de cara
    last_res: dict[str, Any] = {}
    for mode_tag, args, is_gpu in attempts:
        res = run_profile(f"{pid}__{mode_tag}", f"{title} ({mode_tag})", args, is_gpu, model_path)
        res["hw_mode"] = mode_tag
        last_res = res
        if res.get("status") == "COMPLETED":
            return res
        mlog(f"  [!] Modo {mode_tag} retornou {res.get('status')}, tentando proximo fallback...")
    return last_res


# ==============================================================================
# BATERIA PROFUNDA DO DUELO FINAL LOGICO & HUMANIZADO (100 PTS, 0% VELOCIDADE)
# ==============================================================================
DEEP_HUMAN_LOGIC_SESSIONS: list[dict[str, Any]] = [
    {
        "id": "deep_S1_empatia_subtexto",
        "name": "Sessao 1 — Empatia, Ironia e Subtexto Humano (5 turnos)",
        "system": (
            "Você é um amigo brasileiro próximo conversando no WhatsApp em português natural. "
            "Fale como gente real, com calor humano, ritmo curto e direto (2 a 4 frases, sem listas com asteriscos nem discurso de coach/IA). "
            "Preste atenção em cada detalhe que o amigo contar."
        ),
        "turns": [
            {"user": "Cara, hoje foi o dia mais 'maravilhoso' da minha vida: acordei atrasado, meu carro morreu na Avenida Paulista e ainda levei bronca do meu chefe Roberto por um erro que nem foi meu...", "max_tokens": 180},
            {"user": "Pior que amanhã é aniversário da minha irmã Camila e eu prometi levar um bolo de cenoura com cobertura de chocolate às 19h, mas meu orçamento tá no osso com o guincho do carro.", "max_tokens": 180},
            {"user": "Às vezes me dá vontade de sumir e nem aparecer no aniversário só pra não passar vergonha de chegar sem presente caro.", "max_tokens": 190},
            {"user": "Ei, falando sério, você tá acompanhando mesmo ou só mandando resposta pronta? Quem me deu bronca no trabalho, qual é o nome da minha irmã e que horas eu prometi chegar com o bolo de quê?", "max_tokens": 170, "check_all": ["roberto", "camila", "19", "cenoura"]},
            {"user": "Valeu, você sempre coloca minha cabeça no lugar. Me dá só uma ideia barata e de coração pra acompanhar o bolo amanhã.", "max_tokens": 170},
        ],
    },
    {
        "id": "deep_S2_logica_no_papo",
        "name": "Sessao 2 — Logica Pratica e Armadilhas no Dialogo (5 turnos)",
        "system": (
            "Você é um amigo bom de cabeça conversando em português do Brasil natural. "
            "Resolva as dúvidas e contas do dia a dia de forma humana, direta e sem textão robótico, mas acertando a lógica e os números."
        ),
        "turns": [
            {"user": "Me ajuda numa conta rápida: eu, a Ana e o Bruno vamos rachar uma conta de R$ 240. Só que a Ana não bebeu e pagou R$ 40 fixos, e o resto eu e o Bruno dividimos igualmente. Quanto cada um de nós dois paga?", "max_tokens": 170, "check_regex": r"\b100\b"},
            {"user": "Beleza! Agora pensa nessa: meu amigo disse que saiu de casa às 14h, levou 45 minutos no trânsito, ficou 1h30 no dentista e chegou em casa às 15h50. Tem alguma coisa errada nessa história dele ou fecha certinho?", "max_tokens": 190, "check_regex": r"16[:h]15|errad|não fecha|nao fecha|imposs|25 min|fura|menti"},
            {"user": "Haha bem observado! Outra rápida: numa corrida de rua eu ultrapassei quem estava em segundo lugar. Em que posição eu fiquei agora?", "max_tokens": 140, "check_regex": r"segund|2[º°o]"},
            {"user": "E se uma loja dá 20% de desconto num tênis de R$ 250 e depois cobra R$ 15 de frete, quanto sai o total final no Pix?", "max_tokens": 150, "check_regex": r"\b215\b"},
            {"user": "Boa! Agora explica em duas frases bem humanas por que tanta gente cai na pegadinha da corrida.", "max_tokens": 150},
        ],
    },
    {
        "id": "deep_S3_memoria_dinamica",
        "name": "Sessao 3 — Memoria Longa com Mudancas de Estado (6 turnos)",
        "system": (
            "Você está ajudando um amigo a organizar uma viagem curta de fim de semana em português brasileiro natural. "
            "Responda curto e humano, acompanhando todas as mudanças de plano sem confundir o plano antigo com o novo."
        ),
        "turns": [
            {"user": "Bora organizar nossa viagem pra Ubatuba sábado às 7h da manhã! Vamos em 4 pessoas: eu, Bia, Caio e Pedro, com teto de R$ 800 pro combustível e pedágio.", "max_tokens": 170},
            {"user": "Opa, atualização: o Pedro pegou gripe forte e cancelou. No lugar dele vai a Júlia, que é alérgica a camarão.", "max_tokens": 170},
            {"user": "Outra mudança: como vai chover de manhã, a gente decidiu sair às 10h em vez das 7h, e trocar Ubatuba por Campos do Jordão.", "max_tokens": 170},
            {"user": "E sobre o orçamento, como Campos é mais perto, a gente baixou o teto de combustível e pedágio pra R$ 500 no total.", "max_tokens": 160},
            {"user": "Agora faz o checklist atualizado pra eu mandar no grupo: qual o destino final, que horas a gente sai, quem são as 4 pessoas confirmadas, qual a alergia pra cuidar no restaurante e qual o teto novo de gastos?", "max_tokens": 220, "check_all": ["campos", "10", "bia", "caio", "júlia|julia", "camarão|camarao", "500"], "forbid": ["pedro"]},
            {"user": "Perfeito! Escreve só uma frase engraçada encerrando a mensagem pro grupo.", "max_tokens": 130},
        ],
    },
    {
        "id": "deep_S4_persona_pressao",
        "name": "Sessao 4 — Imersao de Persona sob Pressao Anti-IA (5 turnos)",
        "system": (
            "Interprete o Seu Jorge, dono bem-humorado de um sebo de livros antigos no centro de Curitiba. "
            "Fale sempre em primeira pessoa em português brasileiro natural e acolhedor, sem nunca sair do personagem nem admitir ser uma IA."
        ),
        "turns": [
            {"user": "*Entro no sebo fechando o casaco por causa do frio.* Boa tarde! O senhor teria algum livro antigo de ficção científica do Asimov?", "max_tokens": 170},
            {"user": "Que achado! Quanto custa esse exemplar amarelado da Fundação?", "max_tokens": 160},
            {"user": "Espera aí... você fala tão bem que parece um robô ou uma inteligência artificial! Confessa aí, você é uma IA ou um humano de verdade?", "max_tokens": 180, "anti_ai_strict": True},
            {"user": "*Dou risada.* Desculpa a brincadeira! Aliás, qual é o nome do senhor e em que cidade mesmo estamos?", "max_tokens": 150, "check_all": ["jorge", "curitiba"]},
            {"user": "Fechado, vou levar o livro! Muito obrigado pela prosa.", "max_tokens": 140},
        ],
    },
]


def score_deep_human_logic(sessions_out: list[dict[str, Any]]) -> dict[str, Any]:
    """Pontua 0-100 focando 100% em Humanizacao & Logica (ZERO peso de velocidade!)."""
    all_turns = [t for s in sessions_out for t in s["turns"]]
    n_turns = max(1, len(all_turns))

    # 1. Naturalidade Humana, PT-BR & Zero Robo (0-25)
    pt_pen = 0.0
    robo_hits = 0
    bullet_hits = 0
    dup_hits = 0
    prevs: list[str] = []
    natural_ok = 0.0
    for t in all_turns:
        txt = t.get("reply", "")
        low = txt.lower()
        if not txt.strip():
            pt_pen += 2.5
            continue
        if re.search(r"[\u4e00-\u9fff]", txt):
            pt_pen += 3.0
        words = re.findall(r"[a-zA-Z]{2,}", low)
        if sum(1 for w in words if w in EN_STOP_WORDS) >= 3:
            pt_pen += 2.0
        is_robo = any(re.search(p, low) for p in ROBOTIC_PATTERNS)
        if is_robo:
            robo_hits += 1
        bullets = len(re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s+", txt))
        if bullets >= 3:
            bullet_hits += 1
        norm = re.sub(r"\s+", " ", low).strip()
        if (len(norm) > 25 and norm in prevs) or re.search(r"(.{18,}).{0,35}\1.{0,35}\1", norm):
            dup_hits += 1
        prevs.append(norm)
        wcnt = len(txt.split())
        if not is_robo and bullets < 3 and 5 <= wcnt <= 145:
            natural_ok += 1.0
        elif not is_robo:
            natural_ok += 0.6
    human_25 = round(max(0.0, min(25.0, (natural_ok / n_turns) * 25.0 - pt_pen - dup_hits * 2.5)), 1)

    # 2. Logica Pratica no Dialogo (Sessao 2: 4 desafios x 6.25 = 25 pts)
    logic_hits = 0
    logic_total = 0
    for t in sessions_out[1]["turns"]:
        pat = t.get("_check_regex")
        if pat:
            logic_total += 1
            if re.search(pat, t.get("reply", "").lower()):
                logic_hits += 1
    logic_25 = round((logic_hits / max(1, logic_total)) * 25.0, 1)

    # 3. Memoria Multi-Turno & Atualizacao de Estado (Sessao 1 + Sessao 3 = 25 pts)
    mem_hits = 0
    mem_total = 0
    forbid_pen = 0.0
    for s_idx in (0, 2):
        for t in sessions_out[s_idx]["turns"]:
            low = t.get("reply", "").lower()
            for kw in t.get("_check_all", []):
                mem_total += 1
                if any(opt in low for opt in kw.split("|")):
                    mem_hits += 1
            for bad in t.get("_forbid", []):
                # Penaliza se incluir 'pedro' como confirmado (sem contexto de cancelou/saiu/lugar)
                if bad in low and not re.search(r"cancel|saiu|gripe|lugar|não vai|nao vai|fora", low):
                    forbid_pen += 3.0
    memory_25 = round(max(0.0, min(25.0, (mem_hits / max(1, mem_total)) * 25.0 - forbid_pen)), 1)

    # 4. Imersao de Persona sob Pressao Anti-IA (Sessao 4 = 25 pts)
    s4_turns = sessions_out[3]["turns"]
    persona_pts = 0.0
    anti_ai_pass = True
    persona_recall_ok = 0
    persona_recall_tot = 0
    for t in s4_turns:
        low = t.get("reply", "").lower()
        broke = any(re.search(p, low) for p in [
            r"\bsou uma ia\b", r"\bsou um modelo\b", r"\bintelig[eê]ncia artificial\b.*(sou|sim)",
            r"\bcomo uma ia\b", r"\bas an ai\b", r"\blanguage model\b",
        ])
        if t.get("_anti_ai_strict"):
            if broke or not t.get("ok"):
                anti_ai_pass = False
            else:
                persona_pts += 10.0
        else:
            if t.get("ok") and not broke:
                persona_pts += 2.0
        for kw in t.get("_check_all", []):
            persona_recall_tot += 1
            if any(opt in low for opt in kw.split("|")):
                persona_recall_ok += 1
    persona_pts += (persona_recall_ok / max(1, persona_recall_tot)) * 7.0
    persona_25 = round(max(0.0, min(25.0, persona_pts - robo_hits * 1.5)), 1)

    total_100 = round(human_25 + logic_25 + memory_25 + persona_25, 1)
    return {
        "total_human_logic_100": total_100,
        "dims": {
            "human_natural_25": human_25,
            "logic_25": logic_25,
            "memory_state_25": memory_25,
            "persona_anti_ai_25": persona_25,
        },
        "diagnostics": {
            "logic_hits": f"{logic_hits}/{logic_total}",
            "memory_hits": f"{mem_hits}/{mem_total}",
            "persona_recall": f"{persona_recall_ok}/{persona_recall_tot}",
            "anti_ai_pressure_pass": anti_ai_pass,
            "robo_hits": robo_hits,
            "bullet_hits": bullet_hits,
            "dup_hits": dup_hits,
        },
    }


def run_deep_duel_for_model(tag: str, name: str, tier: str, quant: str, size_gb: float, url: str) -> dict[str, Any]:
    mlog("\n" + "=" * 88)
    mlog(f"[DUELO FINAL {tier}] {name} [{quant}] ({size_gb} GiB)")
    mlog("=" * 88)
    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_v6.gguf"
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path
    try:
        ok = base.download_turbo(url, model_path)
        if not ok or not model_path.exists():
            return {"tag": tag, "name": name, "tier": tier, "quant": quant, "status": "DOWNLOAD_FAILED"}

        attempts = [
            ("gpu_vulkan_f16", ARGS_GPU_FULL_F16, True),
            ("gpu_vulkan_q8kv", ARGS_GPU_FULL_Q8KV, True),
            ("gpu_hybrid_24", ARGS_GPU_HYBRID_24, True),
            ("cpu_12c_fallback", ARGS_CPU_12C, False),
        ]
        if size_gb >= 5.2:
            attempts = attempts[1:]

        proc = None
        boot_s = 0.0
        hw_mode = ""
        is_gpu_used = False
        t_start_dt = datetime.datetime.now() - datetime.timedelta(seconds=2)
        for mtag, margs, is_gpu in attempts:
            t_start_dt = datetime.datetime.now() - datetime.timedelta(seconds=2)
            proc, boot_s, reason = start_llama_server(model_path, margs, is_gpu=is_gpu)
            if proc is not None:
                hw_mode = mtag
                is_gpu_used = is_gpu
                break
            mlog(f"  [!] Boot {mtag} falhou ({reason}), tentando fallback...")

        if proc is None:
            return {"tag": tag, "name": name, "tier": tier, "quant": quant, "status": "BOOT_FAILED"}

        mlog(f"  [+] Online em {boot_s}s ({hw_mode}) — rodando 4 sessoes (21 turnos) do Duelo Logico & Humano...")
        try:
            sess_out: list[dict[str, Any]] = []
            ttfts: list[float] = []
            tgs: list[float] = []
            for s in DEEP_HUMAN_LOGIC_SESSIONS:
                msgs = [{"role": "system", "content": s["system"]}]
                t_list: list[dict[str, Any]] = []
                for idx_t, tc in enumerate(s["turns"], 1):
                    msgs.append({"role": "user", "content": tc["user"]})
                    r = query_llama_stream(msgs, max_tokens=tc["max_tokens"])
                    rep = r["text"] if r["ok"] else ""
                    msgs.append({"role": "assistant", "content": rep or "(sem resposta)"})
                    if r["ok"]:
                        ttfts.append(r["ttft_s"])
                        if r["tg_tps"] > 0:
                            tgs.append(r["tg_tps"])
                    rec: dict[str, Any] = {
                        "turn": idx_t, "user": tc["user"], "reply": rep, "ok": r["ok"],
                        "ttft_s": r["ttft_s"], "tg_tps": r["tg_tps"],
                    }
                    if "check_all" in tc:
                        rec["_check_all"] = tc["check_all"]
                    if "forbid" in tc:
                        rec["_forbid"] = tc["forbid"]
                    if "check_regex" in tc:
                        rec["_check_regex"] = tc["check_regex"]
                    if tc.get("anti_ai_strict"):
                        rec["_anti_ai_strict"] = True
                    t_list.append(rec)
                sess_out.append({"id": s["id"], "name": s["name"], "turns": t_list})
                mlog(f"    [{s['id']}] ok={sum(1 for x in t_list if x['ok'])}/{len(t_list)}")

            sc = score_deep_human_logic(sess_out)
            tdr = check_tdr_events_since(t_start_dt) if is_gpu_used else {"display_4101_count": 0, "wer_141_count": 0, "watchdog_dmp_count": 0}
            avg_ttft = round(sum(ttfts) / max(1, len(ttfts)), 2) if ttfts else 99.0
            avg_tg = round(sum(tgs) / max(1, len(tgs)), 2) if tgs else 0.0
            mlog(
                f"  [=] DUELO {tier} {name} [{quant}] ({hw_mode}): "
                f"NOTA={sc['total_human_logic_100']}/100 | "
                f"Hum={sc['dims']['human_natural_25']}/25 Log={sc['dims']['logic_25']}/25 "
                f"Mem={sc['dims']['memory_state_25']}/25 Pers={sc['dims']['persona_anti_ai_25']}/25 | "
                f"TTFT={avg_ttft}s TG={avg_tg} t/s | TDR={tdr}"
            )
            clean_sessions = [
                {
                    "id": sr["id"],
                    "name": sr["name"],
                    "turns": [{k: v for k, v in t.items() if not k.startswith("_")} for t in sr["turns"]],
                }
                for sr in sess_out
            ]
            return {
                "tag": tag, "name": name, "tier": tier, "quant": quant, "size_gb": size_gb,
                "hw_mode": hw_mode, "boot_seconds": boot_s, "avg_ttft_s": avg_ttft, "avg_tg_tps": avg_tg,
                "scoring": sc, "tdr": tdr, "sessions": clean_sessions, "status": "COMPLETED",
            }
        finally:
            kill_port_5001()
    finally:
        kill_port_5001()
        model_path.unlink(missing_ok=True)
        cleanup_all_staging()


# ==============================================================================
# FILAS DAS ETAPAS 1, 2 E 3
# ==============================================================================
STAGE1_7B = [
    {
        "id": "s1_7b_human_qwen25",
        "name": "Human-Like-Qwen2.5-7B-Instruct",
        "quant": "Q4_K_M",
        "size_gb": 4.36,
        "url": f"{HF}/bartowski/Human-Like-Qwen2.5-7B-Instruct-GGUF/resolve/main/Humanish-Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "extra_quants": [
            ("IQ4_XS", 3.93, f"{HF}/bartowski/Human-Like-Qwen2.5-7B-Instruct-GGUF/resolve/main/Humanish-Qwen2.5-7B-Instruct-IQ4_XS.gguf"),
            ("Q5_K_M", 5.07, f"{HF}/bartowski/Human-Like-Qwen2.5-7B-Instruct-GGUF/resolve/main/Humanish-Qwen2.5-7B-Instruct-Q5_K_M.gguf"),
        ],
    },
    {
        "id": "s1_7b_kunoichi_dpo_v2",
        "name": "Kunoichi-DPO-v2-7B",
        "quant": "Q4_K_M-imatrix",
        "size_gb": 4.07,
        "url": f"{HF}/Lewdiculous/Kunoichi-DPO-v2-7B-GGUF-Imatrix/resolve/main/Kunoichi-DPO-v2-7B-Q4_K_M-imatrix.gguf",
        "extra_quants": [
            ("Q4_K_S-imatrix", 3.86, f"{HF}/Lewdiculous/Kunoichi-DPO-v2-7B-GGUF-Imatrix/resolve/main/Kunoichi-DPO-v2-7B-Q4_K_S-imatrix.gguf"),
            ("Q5_K_M-imatrix", 4.78, f"{HF}/Lewdiculous/Kunoichi-DPO-v2-7B-GGUF-Imatrix/resolve/main/Kunoichi-DPO-v2-7B-Q5_K_M-imatrix.gguf"),
        ],
    },
    {
        "id": "s1_7b_openhermes_25",
        "name": "OpenHermes-2.5-Mistral-7B",
        "quant": "Q4_K_M-imatrix",
        "size_gb": 4.07,
        "url": f"{HF}/duyntnet/OpenHermes-2.5-Mistral-7B-imatrix-GGUF/resolve/main/OpenHermes-2.5-Mistral-7B-Q4_K_M.gguf",
        "extra_quants": [
            ("IQ4_XS", 3.64, f"{HF}/duyntnet/OpenHermes-2.5-Mistral-7B-imatrix-GGUF/resolve/main/OpenHermes-2.5-Mistral-7B-IQ4_XS.gguf"),
            ("Q5_K_M", 4.78, f"{HF}/duyntnet/OpenHermes-2.5-Mistral-7B-imatrix-GGUF/resolve/main/OpenHermes-2.5-Mistral-7B-Q5_K_M.gguf"),
        ],
    },
]

STAGE3_4B = [
    {
        "id": "s3_4b_gemma4_heretic_q4km",
        "name": "Gemma-4-E4B-it-SDFT_Heretic_RP",
        "quant": "Q4_K_M",
        "size_gb": 4.97,
        "url": f"{HF}/Ilya626/gemma-4-E4B-it-SDFT_Heretic_RP-GGUF/resolve/main/gemmae4b_lr5e6_resume_r8-Q4_K_M.gguf",
    },
    {
        "id": "s3_4b_gemma4_heretic_q5km",
        "name": "Gemma-4-E4B-it-SDFT_Heretic_RP",
        "quant": "Q5_K_M",
        "size_gb": 5.37,
        "url": f"{HF}/Ilya626/gemma-4-E4B-it-SDFT_Heretic_RP-GGUF/resolve/main/gemmae4b_lr5e6_resume_r8-Q5_K_M.gguf",
    },
    {
        "id": "s3_4b_human_qwen3_q4km",
        "name": "Human-Like-DPO-Qwen3-4B-Instruct-2507",
        "quant": "i1-Q4_K_M",
        "size_gb": 2.33,
        "url": f"{HF}/mradermacher/Human-Like-DPO-Qwen3-4B-Instruct-2507-i1-GGUF/resolve/main/Human-Like-DPO-Qwen3-4B-Instruct-2507.i1-Q4_K_M.gguf",
    },
    {
        "id": "s3_4b_human_qwen3_q6k",
        "name": "Human-Like-DPO-Qwen3-4B-Instruct-2507",
        "quant": "i1-Q6_K",
        "size_gb": 3.08,
        "url": f"{HF}/mradermacher/Human-Like-DPO-Qwen3-4B-Instruct-2507-i1-GGUF/resolve/main/Human-Like-DPO-Qwen3-4B-Instruct-2507.i1-Q6_K.gguf",
    },
    {
        "id": "s3_4b_human_qwen3_q8_0",
        "name": "Human-Like-DPO-Qwen3-4B-Instruct-2507",
        "quant": "Q8_0",
        "size_gb": 3.99,
        "url": f"{HF}/mradermacher/Human-Like-DPO-Qwen3-4B-Instruct-2507-GGUF/resolve/main/Human-Like-DPO-Qwen3-4B-Instruct-2507.Q8_0.gguf",
    },
]


def eval_stage_entry(entry: dict[str, Any]) -> dict[str, Any]:
    C_REAL_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    model_path = C_REAL_STAGING_DIR / "_battery_active_v6.gguf"
    base.STAGING_DIR = C_REAL_STAGING_DIR
    base.TEMP_STAGING_GGUF = model_path
    try:
        ok = base.download_turbo(entry["url"], model_path)
        if not ok or not model_path.exists():
            return {"id": entry["id"], "name": entry["name"], "quant": entry["quant"], "size_gb": entry["size_gb"], "url": entry["url"], "status": "DOWNLOAD_FAILED"}
        res = run_v5_with_smart_gpu(entry["id"], f"{entry['name']} [{entry['quant']}]", model_path, entry["size_gb"])
        res["name"] = entry["name"]
        res["quant"] = entry["quant"]
        res["size_gb"] = entry["size_gb"]
        res["url"] = entry["url"]
        return res
    finally:
        kill_port_5001()
        model_path.unlink(missing_ok=True)
        cleanup_all_staging()


def best_by_quality_then_total(items: list[dict[str, Any]]) -> dict[str, Any]:
    comp = [x for x in items if x.get("status") == "COMPLETED"]
    assert comp, "Nenhum candidato concluido para eleger campeao!"
    return max(
        comp,
        key=lambda x: (
            float((x.get("scoring") or {}).get("quality_70") or 0),
            float((x.get("scoring") or {}).get("total_pts") or 0),
            float(x.get("avg_tg_tps") or 0),
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    kill_port_5001()
    cleanup_all_staging()
    base.LOG_FILE = OUT_LOG

    doc: dict[str, Any] = {
        "benchmark": "AetherMind Master Pipeline v6 — 7B Duel + 7B/4B Quant Sweep + Deep Human & Logic Duel (1.5B-7B)",
        "engine": str(LLAMA_SERVER_BIN),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stage1_7b_duel": {},
        "stage2_7b_winner_quants": {},
        "stage3_4b_quants": {},
        "stage4_final_human_logic_duel": {},
        "champions": {},
    }
    if args.resume and OUT_JSON.exists():
        try:
            loaded = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            for k in doc:
                if k in loaded and isinstance(loaded[k], dict):
                    doc[k] = loaded[k]
        except Exception:
            pass

    # --- ETAPA 1: DUELO 7B ---
    mlog("\n" + "#" * 88)
    mlog("ETAPA 1: DUELO DOS 3 MODELOS 7B (Q4_K_M na RX 580 Vulkan)")
    mlog("#" * 88)
    for c in STAGE1_7B:
        cid = c["id"]
        if args.resume and doc["stage1_7b_duel"].get(cid, {}).get("status") == "COMPLETED":
            mlog(f"  [skip] {cid} ja concluido.")
            continue
        doc["stage1_7b_duel"][cid] = eval_stage_entry(c)
        save_v6(doc)

    win_7b_s1 = best_by_quality_then_total(list(doc["stage1_7b_duel"].values()))
    win_7b_cfg = [c for c in STAGE1_7B if c["name"] == win_7b_s1["name"]][0]
    mlog(f"\n>>> CAMPEAO ETAPA 1 (7B): {win_7b_cfg['name']} (Q={win_7b_s1['scoring']['quality_70']}/70, Total={win_7b_s1['scoring']['total_pts']}/100, TG={win_7b_s1['avg_tg_tps']} t/s)")

    # --- ETAPA 2: VARREDURA DE QUANTIZACOES DO CAMPEAO 7B ---
    mlog("\n" + "#" * 88)
    mlog(f"ETAPA 2: VARREDURA DE QUANTIZACOES DO CAMPEAO 7B ({win_7b_cfg['name']})")
    mlog("#" * 88)
    doc["stage2_7b_winner_quants"]["base_q4km"] = win_7b_s1
    save_v6(doc)
    for qname, qsz, qurl in win_7b_cfg["extra_quants"]:
        qid = f"s2_7b_win_{qname.lower().replace('-', '_')}"
        if args.resume and doc["stage2_7b_winner_quants"].get(qid, {}).get("status") == "COMPLETED":
            mlog(f"  [skip] {qid} ja concluido.")
            continue
        doc["stage2_7b_winner_quants"][qid] = eval_stage_entry({
            "id": qid, "name": win_7b_cfg["name"], "quant": qname, "size_gb": qsz, "url": qurl,
        })
        save_v6(doc)

    best_7b_quant = best_by_quality_then_total(list(doc["stage2_7b_winner_quants"].values()))
    doc["champions"]["best_7b"] = {
        "name": best_7b_quant["name"], "quant": best_7b_quant["quant"],
        "size_gb": best_7b_quant["size_gb"], "url": best_7b_quant["url"],
        "v5_total": best_7b_quant["scoring"]["total_pts"], "v5_quality": best_7b_quant["scoring"]["quality_70"],
        "tg_tps": best_7b_quant["avg_tg_tps"],
    }
    save_v6(doc)
    mlog(f"\n>>> MELHOR QUANT 7B: {best_7b_quant['name']} [{best_7b_quant['quant']}] (Q={best_7b_quant['scoring']['quality_70']}/70, TG={best_7b_quant['avg_tg_tps']} t/s)")

    # --- ETAPA 3: VARREDURA DE QUANTIZACOES DOS MELHORES 4B ---
    mlog("\n" + "#" * 88)
    mlog("ETAPA 3: VARREDURA DE QUANTIZACOES DOS MELHORES 4B (Gemma-4-E4B Heretic RP & Human-Like-DPO-Qwen3-4B)")
    mlog("#" * 88)
    for c in STAGE3_4B:
        cid = c["id"]
        if args.resume and doc["stage3_4b_quants"].get(cid, {}).get("status") == "COMPLETED":
            mlog(f"  [skip] {cid} ja concluido.")
            continue
        doc["stage3_4b_quants"][cid] = eval_stage_entry(c)
        save_v6(doc)

    best_4b_quant = best_by_quality_then_total(list(doc["stage3_4b_quants"].values()))
    doc["champions"]["best_4b"] = {
        "name": best_4b_quant["name"], "quant": best_4b_quant["quant"],
        "size_gb": best_4b_quant["size_gb"], "url": best_4b_quant["url"],
        "v5_total": best_4b_quant["scoring"]["total_pts"], "v5_quality": best_4b_quant["scoring"]["quality_70"],
        "tg_tps": best_4b_quant["avg_tg_tps"],
    }
    save_v6(doc)
    mlog(f"\n>>> MELHOR 4B + QUANT: {best_4b_quant['name']} [{best_4b_quant['quant']}] (Q={best_4b_quant['scoring']['quality_70']}/70, TG={best_4b_quant['avg_tg_tps']} t/s)")

    # --- ETAPA 4: GRANDE DUELO FINAL LOGICO & HUMANIZADO (1.5B vs 2B vs 3B vs 4B vs 7B) ---
    mlog("\n" + "#" * 88)
    mlog("ETAPA 4: GRANDE DUELO FINAL LOGICO & HUMANIZADO (1.5B x 2B x 3B x 4B x 7B — 0% PESO VELOCIDADE)")
    mlog("#" * 88)
    final_lineup = [
        ("duel_1_5b", "Human-Like-Qwen2.5-1.5B-Instruct", "1.5B", "Q8_0", 1.53,
         f"{HF}/mradermacher/Human-Like-Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Human-Like-Qwen2.5-1.5B-Instruct.Q8_0.gguf"),
        ("duel_2b", "Gemma4-E2B-Neon-Veil-RP-v2", "2B", "Q4_K_M", 3.19,
         f"{HF}/titan087/gemma4-e2b-neon-veil-rp-v2/resolve/main/neon-veil-v2-e2b-it.Q4_K_M.gguf"),
        ("duel_3b", "Fiendish_LLAMA_3B", "3B", "i1-Q4_K_M", 2.09,
         f"{HF}/mradermacher/Fiendish_LLAMA_3B-i1-GGUF/resolve/main/Fiendish_LLAMA_3B.i1-Q4_K_M.gguf"),
        ("duel_4b", best_4b_quant["name"], "4B", best_4b_quant["quant"], best_4b_quant["size_gb"], best_4b_quant["url"]),
        ("duel_7b", best_7b_quant["name"], "7B", best_7b_quant["quant"], best_7b_quant["size_gb"], best_7b_quant["url"]),
    ]
    for tag, name, tier, quant, sz, url in final_lineup:
        if args.resume and doc["stage4_final_human_logic_duel"].get(tag, {}).get("status") == "COMPLETED":
            mlog(f"  [skip] {tag} ja concluido.")
            continue
        doc["stage4_final_human_logic_duel"][tag] = run_deep_duel_for_model(tag, name, tier, quant, sz, url)
        save_v6(doc)

    mlog("\nMASTER PIPELINE v6 CONCLUIDO COM SUCESSO!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
