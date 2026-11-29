# -*- coding: utf-8 -*-
"""
AetherMind Bare-Metal LLM Benchmark Lab
Gerador do Relatorio Markdown: RELATORIO_OMEGA_HUMAN_CONV_V5.md
Le F:\data\proof_omega_human_conv_v5.json e gera analise completa + leaderboard.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

PROOF_V5 = Path(r"F:\data\proof_omega_human_conv_v5.json")
OUT_MD = Path(r"F:\data\RELATORIO_OMEGA_HUMAN_CONV_V5.md")


def build_markdown(proof_path: Path = PROOF_V5, out_path: Path = OUT_MD) -> Path:
    data = json.loads(proof_path.read_text(encoding="utf-8"))
    models = list((data.get("models") or {}).values())

    def sort_key(m: dict) -> tuple:
        comp = 1 if (m.get("completed") and m.get("status") == "COMPLETED") else 0
        sc = m.get("scoring") or {}
        return (
            comp,
            float(sc.get("total_pts") or -1.0),
            float(sc.get("quality_70") or -1.0),
            float(m.get("avg_tg_tps") or -1.0),
        )

    rows = sorted(models, key=sort_key, reverse=True)
    completed = [m for m in rows if m.get("completed") and m.get("status") == "COMPLETED"]
    failed = [m for m in rows if not (m.get("completed") and m.get("status") == "COMPLETED")]

    generated_at = data.get("generated_at", "")
    lines: list[str] = [
        "# 💬 AetherMind — Arena Conversacional Humana & Velocidade v5 (KoboldCPP)",
        "",
        f"**Data de Geração:** `{generated_at}`  ",
        f"**Motor de Inferência:** `{data.get('engine', 'koboldcpp.exe')}` (`KoboldCPP v1.125.1`, CPU Xeon AVX2 `--usecpu --usemmap --threads 10 --blasthreads 12 --contextsize 4096 --gpulayers 0 --jinja`, porta `5001`)  ",
        f"**Cobertura:** `{len(completed)}/{len(rows)}` modelos concluídos com telemetria completa (`16` turnos reais por modelo em 3 sessões contínuas)",
        "",
        "---",
        "",
        "## 1. Resumo Executivo & Pódio (Top 3 + Insights)",
        "",
    ]

    medals = ["🥇 **#1 Campeão Geral**", "🥈 **#2 Vice-Campeão**", "🥉 **#3 Terceiro Lugar**"]
    for i, m in enumerate(completed[:3]):
        sc = m["scoring"]
        diag = sc["diagnostics"]
        dims = sc["dims"]
        lines.append(
            f"- {medals[i]}: **`{m['name']}`** (`{m['family']}` | `{m['quant']}` | `{m['size_gb']} GiB`) — "
            f"**`{sc['total_pts']}/100 pts`** (`Qualidade={sc['quality_70']}/70`, `Velocidade={sc['speed_30']}/30`) · "
            f"`TTFT={m['avg_ttft_s']}s` · `TG={m['avg_tg_tps']} t/s` · "
            f"`Recall={diag['recall']}` · `Math42={'SIM' if diag['math_300_div_7'] else 'NÃO'}` · "
            f"`PT-BR={dims['pt_br_15']}/15`, `Humano={dims['human_20']}/20`, `Coerência={dims['coherence_20']}/20`, `Persona={dims['persona_15']}/15`"
        )

    if completed:
        best_qual = max(completed, key=lambda x: (x["scoring"]["quality_70"], x["scoring"]["total_pts"]))
        best_speed = max(completed, key=lambda x: (x["avg_tg_tps"], x["scoring"]["speed_30"]))
        best_recall_fast = max(
            [x for x in completed if x["scoring"]["diagnostics"]["recall"] == "4/4"] or completed,
            key=lambda x: x["avg_tg_tps"],
        )
        avg_tg_all = round(sum(x["avg_tg_tps"] for x in completed) / len(completed), 2)
        avg_ttft_all = round(sum(x["avg_ttft_s"] for x in completed) / len(completed), 2)
        lines.extend([
            "",
            "### Principais Achados Empíricos (`PROVADO`)",
            f"- **Teto de Qualidade Humana:** `{best_qual['name']}` atingiu **`{best_qual['scoring']['quality_70']}/70`** na bateria conversacional em PT-BR.",
            f"- **Rei da Velocidade em Conversa Contínua:** `{best_speed['name']}` alcançou **`{best_speed['avg_tg_tps']} t/s`** (`TTFT={best_speed['avg_ttft_s']}s`, `Velocidade={best_speed['scoring']['speed_30']}/30`).",
            f"- **Mais Rápido com Memória Perfeita (Recall 4/4):** `{best_recall_fast['name']}` a **`{best_recall_fast['avg_tg_tps']} t/s`** (`{best_recall_fast['scoring']['total_pts']}/100`).",
            f"- **Média Global da Frota Concluída (`{len(completed)}` modelos):** `TTFT={avg_ttft_all}s` | `TG={avg_tg_all} t/s` (CPU Xeon bare-metal com `--usemmap`).",
            "- **Descoberta Crítica de Sistema (`--usemmap` no Windows):** Sem `--usemmap`, o KoboldCPP v1.125.1 aloca *private commit* integral para os pesos, causando `BOOT_FAILED` quando `CommitAvail` é restrito; habilitar `--usemmap` reduziu o boot para ~12–15s e destravou modelos de `4B–5+ GiB`.",
        ])

    lines.extend([
        "",
        "---",
        "",
        f"## 2. Placar Completo Ordenado ({len(rows)} Candidatos)",
        "",
        "| Rank | Modelo | Família | Quant | Tam. | Total /100 | Qual. /70 | Veloc. /30 | TTFT | TG (t/s) | Recall | Math42 | Status |",
        "| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    for idx, m in enumerate(rows, 1):
        comp = bool(m.get("completed") and m.get("status") == "COMPLETED")
        if comp:
            sc = m["scoring"]
            dg = sc["diagnostics"]
            lines.append(
                f"| #{idx} | **`{m['name']}`** | {m['family']} | `{m['quant']}` | {m['size_gb']} GiB | "
                f"**{sc['total_pts']}** | {sc['quality_70']} | {sc['speed_30']} | "
                f"{m['avg_ttft_s']}s | **{m['avg_tg_tps']}** | {dg['recall']} | "
                f"{'SIM' if dg['math_300_div_7'] else 'NÃO'} | `{m['status']}` |"
            )
        else:
            lines.append(
                f"| #{idx} | `{m['name']}` | {m.get('family','-')} | `{m.get('quant','-')}` | {m.get('size_gb','-')} GiB | "
                f"— | — | — | — | — | — | — | `{m.get('status','FAILED')}` |"
            )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Análise Detalhada por Modelo (PT-BR, Naturalidade, Memória & Persona)",
        "",
    ])

    for idx, m in enumerate(rows, 1):
        comp = bool(m.get("completed") and m.get("status") == "COMPLETED")
        if not comp:
            lines.append(f"### #{idx}. `{m['name']}` — Status `{m.get('status')}`")
            lines.append(f"- Família: `{m.get('family', '-')}` | Quant: `{m.get('quant', '-')}` | Tamanho: `{m.get('size_gb', '-')} GiB`. Não concluiu a bateria por `{m.get('status')}`.")
            lines.append("")
            continue
        sc = m["scoring"]
        dims = sc["dims"]
        dg = sc["diagnostics"]
        sess_summaries = []
        for s in m.get("sessions", []):
            turns = s.get("turns", [])
            ok_cnt = sum(1 for t in turns if t.get("ok"))
            tgs = [t["tg_tps"] for t in turns if t.get("tg_tps", 0) > 0]
            ttfts = [t["ttft_s"] for t in turns if t.get("ok")]
            s_tg = round(sum(tgs) / max(1, len(tgs)), 2) if tgs else 0.0
            s_tt = round(sum(ttfts) / max(1, len(ttfts)), 2) if ttfts else 0.0
            sess_summaries.append(f"`{s['id']}` (`{ok_cnt}/{len(turns)}`, TTFT `{s_tt}s`, TG `{s_tg} t/s`)")

        lines.extend([
            f"### #{idx}. `{m['name']}` (`{m['quant']}`, {m['size_gb']} GiB) — **{sc['total_pts']}/100 pts**",
            f"- **Dimensões:** PT-BR `{dims['pt_br_15']}/15` · Naturalidade `{dims['human_20']}/20` · Coerência/Memória `{dims['coherence_20']}/20` · Persona/Empatia `{dims['persona_15']}/15` · TTFT `{dims['ttft_15']}/15` (`{m['avg_ttft_s']}s`) · TG `{dims['tg_15']}/15` (`{m['avg_tg_tps']} t/s`)",
            f"- **Diagnósticos:** Turnos válidos `{dg['valid_turns']}` · Recall `{dg['recall']}` · Conta `300 ÷ 7 ≈ 42,86`: `{'ACERTOU' if dg['math_300_div_7'] else 'ERROU'}` · `CJK={dg['cjk_hits']}` · `EN_mix={dg['en_mix_hits']}` · `Frases robóticas={dg['robo_hits']}`",
            f"- **Sessões:** {' | '.join(sess_summaries)}",
            "",
        ])

    # Speed trade-offs by family
    fam_groups: dict[str, list[dict]] = defaultdict(list)
    for m in completed:
        fam_groups[m.get("family", "Outros")].append(m)

    lines.extend([
        "---",
        "",
        "## 4. Análise de Velocidade (Trade-off TTFT vs TG por Família)",
        "",
        "| Família | Modelos Concluídos | Melhor Total | TTFT Médio (s) | TG Médio (t/s) | Melhor TG (t/s) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for fam, items in sorted(fam_groups.items(), key=lambda kv: max(x["scoring"]["total_pts"] for x in kv[1]), reverse=True):
        best_pts = max(x["scoring"]["total_pts"] for x in items)
        avg_ttft = round(sum(x["avg_ttft_s"] for x in items) / len(items), 2)
        avg_tg = round(sum(x["avg_tg_tps"] for x in items) / len(items), 2)
        max_tg = max(x["avg_tg_tps"] for x in items)
        lines.append(f"| {fam} | {len(items)} | **{best_pts}** | {avg_ttft}s | {avg_tg} | **{max_tg}** |")

    if failed:
        lines.extend(["", f"> **Nota sobre não concluídos ({len(failed)}):** " + ", ".join(f"`{m['name']}` (`{m.get('status')}`)" for m in failed)])

    lines.extend([
        "",
        "---",
        "",
        "## 5. Metodologia da Arena Conversacional Humana v5",
        "",
        "Cada modelo é carregado isoladamente no **KoboldCPP v1.125.1** (`--usecpu --usemmap --threads 10 --blasthreads 12 --contextsize 4096 --gpulayers 0 --jinja`) na porta `5001`, com streaming SSE (`/v1/chat/completions`, `temperature=0.65`, `top_p=0.9`) e `enable_thinking=False` para medir fluidez conversacional pura:",
        "",
        "1. **Sessão A — Papo Natural Contínuo, Empatia e Memória (6 turnos):** Diálogo informal de WhatsApp em PT-BR com eventos encadeados e checagem de memória multi-turno (`Lucas`, cachorro `Tobby`, entrevista às `9h`).",
        "2. **Sessão B — Raciocínio Prático em Diálogo Rápido (5 turnos):** Planejamento de churrasco para 8 pessoas (2 vegetarianas, orçamento R$ 300), plano de contingência com chuva e cálculo prático `300 ÷ 7 ≈ 42,86` sem listas robóticas.",
        "3. **Sessão C — Roleplay Contínuo sem Quebrar Persona (5 turnos):** Interpretação em 1ª pessoa do atendente *Marcos* em uma cafeteria noturna em SP, com Pix e checagem de recall do próprio nome (`Marcos`).",
        "",
        "**Fórmula de Pontuação (0–100):**",
        "- **Qualidade (0–70):** `PT-BR Puro (0–15)` + `Naturalidade Anti-Robô (0–20)` + `Coerência, Memória, Math42 & Anti-Loop (0–20)` + `Persona & Empatia (0–15)`.",
        "- **Velocidade (0–30):** `TTFT (0–15: 15 pts se <= 0.8s)` + `TG t/s (0–15: 15 pts se >= 20 t/s)`.",
        "",
    ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    out = build_markdown()
    print(f"Markdown gerado em: {out} ({out.stat().st_size} bytes)")
