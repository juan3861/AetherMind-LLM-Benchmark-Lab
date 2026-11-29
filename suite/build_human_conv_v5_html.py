# -*- coding: utf-8 -*-
"""
AetherMind Bare-Metal LLM Benchmark Lab
Gerador do Painel HTML Interativo: Arena Conversacional Humana & Velocidade v5 (KoboldCPP v1.125.1)
Gera F:\data\PAINEL_HUMAN_CONV_ARENA_V5.html a partir de F:\data\proof_omega_human_conv_v5.json.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

PROOF_V5 = Path(r"F:\data\proof_omega_human_conv_v5.json")
OUT_DATA = Path(r"F:\data\PAINEL_HUMAN_CONV_ARENA_V5.html")


def score_band_class(score: float | None, completed: bool) -> str:
    if not completed or score is None:
        return "band-fail"
    if score >= 80.0:
        return "band-green"
    if score >= 60.0:
        return "band-yellow"
    if score >= 40.0:
        return "band-orange"
    return "band-red"


def build_html(proof_path: Path = PROOF_V5, out_path: Path = OUT_DATA) -> Path:
    data = json.loads(proof_path.read_text(encoding="utf-8"))
    models_map = data.get("models", {})
    rows_raw = list(models_map.values())

    def sort_key(m: dict) -> tuple:
        comp = 1 if (m.get("completed") and m.get("status") == "COMPLETED") else 0
        sc = m.get("scoring") or {}
        return (
            comp,
            float(sc.get("total_pts") or -1.0),
            float(sc.get("quality_70") or -1.0),
            float(m.get("avg_tg_tps") or -1.0),
        )

    rows_sorted = sorted(rows_raw, key=sort_key, reverse=True)
    completed_rows = [m for m in rows_sorted if m.get("completed") and m.get("status") == "COMPLETED"]

    champ_overall = completed_rows[0] if completed_rows else None
    champ_quality = (
        max(
            completed_rows,
            key=lambda m: (
                float((m.get("scoring") or {}).get("quality_70") or 0),
                float((m.get("scoring") or {}).get("total_pts") or 0),
                float(m.get("avg_tg_tps") or 0),
            ),
        )
        if completed_rows
        else None
    )
    champ_speed = (
        max(
            completed_rows,
            key=lambda m: (
                float((m.get("scoring") or {}).get("speed_30") or 0),
                float(m.get("avg_tg_tps") or 0),
                float((m.get("scoring") or {}).get("quality_70") or 0),
            ),
        )
        if completed_rows
        else None
    )
    champ_fast_human = (
        max(
            [m for m in completed_rows if float((m.get("scoring") or {}).get("quality_70") or 0) >= 60.0] or completed_rows,
            key=lambda m: (
                float(m.get("avg_tg_tps") or 0),
                float((m.get("scoring") or {}).get("total_pts") or 0),
            ),
        )
        if completed_rows
        else None
    )

    def card_html(cls: str, badge: str, m: dict | None, metric_label_1: str, metric_val_1: str, metric_label_2: str, metric_val_2: str) -> str:
        if not m:
            return f'<div class="pillar-card {cls}"><span class="pillar-badge">{html.escape(badge)}</span><div class="pillar-name">Sem dados</div></div>'
        sc = m.get("scoring") or {}
        return f"""
        <div class="pillar-card {cls}">
          <span class="pillar-badge">{html.escape(badge)}</span>
          <div class="pillar-name">{html.escape(str(m.get("name", "")))}</div>
          <div class="pillar-meta">{html.escape(str(m.get("family", "")))} · <span class="tag-quant">{html.escape(str(m.get("quant", "-")))}</span> · {m.get("size_gb", "-")} GiB</div>
          <div class="pillar-metrics">
            <div class="metric-item"><span class="metric-label">{html.escape(metric_label_1)}</span><span class="metric-val highlight">{html.escape(metric_val_1)}</span></div>
            <div class="metric-item"><span class="metric-label">{html.escape(metric_label_2)}</span><span class="metric-val speed">{html.escape(metric_val_2)}</span></div>
            <div class="metric-item"><span class="metric-label">Total / Qualidade</span><span class="metric-val">{sc.get("total_pts", "-")} / {sc.get("quality_70", "-")}</span></div>
            <div class="metric-item"><span class="metric-label">TTFT / TG</span><span class="metric-val">{m.get("avg_ttft_s", "-")}s / {m.get("avg_tg_tps", "-")} t/s</span></div>
          </div>
        </div>"""

    cards_section = (
        card_html(
            "p1",
            "🥇 #1 Geral (Qualidade + Velocidade)",
            champ_overall,
            "Score Total",
            f"{(champ_overall.get('scoring') or {}).get('total_pts', '-')}/100" if champ_overall else "-",
            "Velocidade TG",
            f"{champ_overall.get('avg_tg_tps', '-')} t/s" if champ_overall else "-",
        )
        + card_html(
            "p2",
            "🧠 #1 Naturalidade Humana (/70)",
            champ_quality,
            "Qualidade Humana",
            f"{(champ_quality.get('scoring') or {}).get('quality_70', '-')}/70" if champ_quality else "-",
            "Recall / Math42",
            f"{((champ_quality.get('scoring') or {}).get('diagnostics') or {}).get('recall', '-')} / {'OK' if ((champ_quality.get('scoring') or {}).get('diagnostics') or {}).get('math_300_div_7') else 'NAO'}" if champ_quality else "-",
        )
        + card_html(
            "p4",
            "⚡ #1 Velocidade Pura (/30)",
            champ_speed,
            "Score Velocidade",
            f"{(champ_speed.get('scoring') or {}).get('speed_30', '-')}/30" if champ_speed else "-",
            "TG / TTFT",
            f"{champ_speed.get('avg_tg_tps', '-')} t/s ({champ_speed.get('avg_ttft_s', '-')}s)" if champ_speed else "-",
        )
        + card_html(
            "p3",
            "💬 Mais Rápido c/ Qualidade >= 60",
            champ_fast_human,
            "TG Sustentado",
            f"{champ_fast_human.get('avg_tg_tps', '-')} t/s" if champ_fast_human else "-",
            "Score Total",
            f"{(champ_fast_human.get('scoring') or {}).get('total_pts', '-')}/100" if champ_fast_human else "-",
        )
    )

    table_rows_html: list[str] = []
    for idx, m in enumerate(rows_sorted, 1):
        cid = m.get("id", f"row_{idx}")
        comp = bool(m.get("completed") and m.get("status") == "COMPLETED")
        sc = m.get("scoring") or {}
        dims = sc.get("dims") or {}
        diag = sc.get("diagnostics") or {}
        total_pts = sc.get("total_pts")
        qual_70 = sc.get("quality_70")
        spd_30 = sc.get("speed_30")
        ttft = m.get("avg_ttft_s")
        tg = m.get("avg_tg_tps")
        recall = diag.get("recall", "-")
        math42 = diag.get("math_300_div_7")
        math_str = "SIM" if math42 is True else ("NÃO" if math42 is False else "-")
        status = str(m.get("status", "UNKNOWN"))
        band = score_band_class(total_pts, comp)

        sessions = m.get("sessions") or []
        sess_cards: list[str] = []
        for s in sessions:
            turns = s.get("turns") or []
            ok_cnt = sum(1 for t in turns if t.get("ok"))
            valid_tgs = [t.get("tg_tps", 0) for t in turns if (t.get("tg_tps") or 0) > 0]
            valid_ttfts = [t.get("ttft_s", 0) for t in turns if t.get("ok")]
            s_tg = round(sum(valid_tgs) / max(1, len(valid_tgs)), 2) if valid_tgs else 0.0
            s_ttft = round(sum(valid_ttfts) / max(1, len(valid_ttfts)), 2) if valid_ttfts else 0.0
            sample_turns = "".join(
                f"<div class='turn-preview'><b>T{t.get('turn')}:</b> {html.escape(str(t.get('reply', ''))[:220])}{'...' if len(str(t.get('reply', ''))) > 220 else ''}</div>"
                for t in turns[:2]
            )
            sess_cards.append(
                f"""<div class="sess-box">
                  <div class="sess-title">{html.escape(str(s.get("name", s.get("id", ""))))}</div>
                  <div class="sess-meta">Turnos: <b>{ok_cnt}/{len(turns)}</b> · TTFT médio: <b>{s_ttft}s</b> · TG médio: <b>{s_tg} t/s</b></div>
                  {sample_turns}
                </div>"""
            )

        dims_bar = (
            f"PT-BR: <b>{dims.get('pt_br_15', '-')}/15</b> · "
            f"Naturalidade: <b>{dims.get('human_20', '-')}/20</b> · "
            f"Coerência/Memória: <b>{dims.get('coherence_20', '-')}/20</b> · "
            f"Persona/Empatia: <b>{dims.get('persona_15', '-')}/15</b> · "
            f"TTFT: <b>{dims.get('ttft_15', '-')}/15</b> · "
            f"TG: <b>{dims.get('tg_15', '-')}/15</b> · "
            f"CJK={diag.get('cjk_hits', '-')} · EN_mix={diag.get('en_mix_hits', '-')} · Robô={diag.get('robo_hits', '-')}"
            if comp
            else f"Status: <b>{html.escape(status)}</b> — Sem sessões concluídas."
        )

        detail_panel = f"""
        <tr class="detail-row" id="detail-{html.escape(cid)}" style="display:none;" data-parent="{html.escape(cid)}">
          <td colspan="13">
            <div class="detail-panel">
              <div class="dims-strip">{dims_bar}</div>
              <div class="sess-grid">{''.join(sess_cards) if sess_cards else '<div class="sess-box">Sem transcrições disponíveis.</div>'}</div>
            </div>
          </td>
        </tr>"""

        search_blob = f"{m.get('name','')} {m.get('family','')} {m.get('quant','')} {status}".lower()
        row_html = f"""
        <tr class="main-row {band}" data-id="{html.escape(cid)}" data-search="{html.escape(search_blob)}"
            data-rank="{idx}" data-name="{html.escape(str(m.get('name','')))}" data-family="{html.escape(str(m.get('family','')))}"
            data-size="{m.get('size_gb') or 0}" data-total="{total_pts if total_pts is not None else -1}"
            data-qual="{qual_70 if qual_70 is not None else -1}" data-speed="{spd_30 if spd_30 is not None else -1}"
            data-ttft="{ttft if ttft is not None else 9999}" data-tg="{tg if tg is not None else -1}"
            onclick="toggleDetail('{html.escape(cid)}')">
          <td><span class="rank-pill">#{idx}</span></td>
          <td class="model-cell"><b>{html.escape(str(m.get('name', '')))}</b> <span class="expand-hint">▾ sessões</span></td>
          <td>{html.escape(str(m.get('family', '')))}</td>
          <td><span class="tag-quant">{html.escape(str(m.get('quant', '-')))}</span></td>
          <td>{m.get('size_gb', '-')} GiB</td>
          <td><span class="score-pill {band}">{total_pts if total_pts is not None else '-'}</span></td>
          <td>{qual_70 if qual_70 is not None else '-'}/70</td>
          <td>{spd_30 if spd_30 is not None else '-'}/30</td>
          <td>{f"{ttft}s" if ttft is not None else '-'}</td>
          <td><b>{f"{tg} t/s" if tg is not None else '-'}</b></td>
          <td>{html.escape(str(recall))}</td>
          <td>{math_str}</td>
          <td><span class="status-badge {'ok' if comp else 'err'}">{html.escape(status)}</span></td>
        </tr>
        {detail_panel}"""
        table_rows_html.append(row_html)

    generated_at = html.escape(str(data.get("generated_at", "")))
    total_cnt = len(rows_sorted)
    comp_cnt = len(completed_rows)

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AetherMind — Arena Conversacional Humana & Velocidade v5 (KoboldCPP)</title>
<style>
:root {{
  --bg: #090d16;
  --surface: #111827;
  --surface-2: #1e293b;
  --surface-3: #334155;
  --border: #1f293d;
  --text: #f1f5f9;
  --text-muted: #94a3b8;
  --gold: #f59e0b;
  --blue: #38bdf8;
  --purple: #a855f7;
  --green: #10b981;
  --orange: #f97316;
  --red: #ef4444;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  padding: 24px 16px 80px;
  line-height: 1.5;
}}
.container {{ max-width: 1440px; margin: 0 auto; }}
.nav-switch {{
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
  background: rgba(30, 41, 59, 0.75); backdrop-filter: blur(8px);
  border: 1px solid var(--border); padding: 12px 18px; border-radius: 12px; margin-bottom: 24px;
}}
.nav-tabs {{ display: flex; gap: 10px; flex-wrap: wrap; }}
.nav-tab {{
  text-decoration: none; font-size: 0.85rem; font-weight: 700; padding: 8px 14px; border-radius: 8px; transition: all 0.2s;
}}
.nav-tab.active {{ background: #3b82f6; color: #fff; box-shadow: 0 0 12px rgba(59,130,246,0.4); }}
.nav-tab.inactive {{ background: var(--surface-2); color: var(--text-muted); border: 1px solid var(--border); }}
.nav-tab.inactive:hover {{ color: #fff; border-color: #3b82f6; }}
.header {{ text-align: center; margin-bottom: 26px; }}
.badge {{
  display: inline-block; background: linear-gradient(135deg, #065f46, #10b981); color: #ecfdf5;
  font-size: 0.75rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
  padding: 4px 12px; border-radius: 9999px; margin-bottom: 10px;
}}
h1 {{
  font-size: 2.05rem; font-weight: 900; letter-spacing: -0.02em; margin-bottom: 8px;
  background: linear-gradient(to right, #f8fafc, #94a3b8); -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.subtitle {{ color: var(--text-muted); font-size: 0.94rem; max-width: 900px; margin: 0 auto; }}
.pillars-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-bottom: 24px; }}
.pillar-card {{
  background: var(--surface-2); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
  display: flex; flex-direction: column;
}}
.pillar-card.p1 {{ border-color: rgba(245,158,11,0.45); background: linear-gradient(180deg, rgba(245,158,11,0.08), rgba(30,41,59,0.92)); }}
.pillar-card.p2 {{ border-color: rgba(56,189,248,0.45); background: linear-gradient(180deg, rgba(56,189,248,0.08), rgba(30,41,59,0.92)); }}
.pillar-card.p3 {{ border-color: rgba(168,85,247,0.45); background: linear-gradient(180deg, rgba(168,85,247,0.08), rgba(30,41,59,0.92)); }}
.pillar-card.p4 {{ border-color: rgba(16,185,129,0.45); background: linear-gradient(180deg, rgba(16,185,129,0.08), rgba(30,41,59,0.92)); }}
.pillar-badge {{ font-size: 0.72rem; font-weight: 800; text-transform: uppercase; padding: 3px 8px; border-radius: 6px; width: fit-content; margin-bottom: 10px; }}
.p1 .pillar-badge {{ background: var(--gold); color: #000; }}
.p2 .pillar-badge {{ background: var(--blue); color: #000; }}
.p3 .pillar-badge {{ background: var(--purple); color: #fff; }}
.p4 .pillar-badge {{ background: var(--green); color: #000; }}
.pillar-name {{ font-size: 1.05rem; font-weight: 800; color: #fff; margin-bottom: 6px; }}
.pillar-meta {{ font-size: 0.78rem; color: var(--text-muted); margin-bottom: 12px; }}
.pillar-metrics {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: auto; background: rgba(15,23,42,0.6); padding: 10px; border-radius: 8px; }}
.metric-item {{ display: flex; flex-direction: column; }}
.metric-label {{ font-size: 0.68rem; color: var(--text-muted); text-transform: uppercase; }}
.metric-val {{ font-size: 0.92rem; font-weight: 700; color: #fff; }}
.metric-val.highlight {{ color: var(--blue); }}
.metric-val.speed {{ color: var(--green); }}
.methodology-box {{
  background: linear-gradient(135deg, rgba(30,41,59,0.8), rgba(17,24,39,0.95));
  border: 1px solid rgba(56,189,248,0.22); border-radius: 12px; padding: 16px 20px; margin-bottom: 22px; font-size: 0.85rem; color: #cbd5e1;
}}
.methodology-title {{ font-size: 0.95rem; font-weight: 800; color: var(--blue); margin-bottom: 8px; }}
.control-bar {{
  display: flex; gap: 12px; flex-wrap: wrap; align-items: center;
  background: var(--surface); border: 1px solid var(--border); padding: 14px 18px; border-radius: 12px; margin-bottom: 18px;
}}
.search-input {{
  flex: 1; min-width: 240px; background: var(--surface-2); border: 1px solid var(--border);
  color: var(--text); padding: 9px 14px; border-radius: 8px; font-size: 0.9rem; outline: none;
}}
.search-input:focus {{ border-color: #3b82f6; }}
.btn {{
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
  padding: 8px 14px; border-radius: 8px; font-size: 0.82rem; font-weight: 600; cursor: pointer;
}}
.btn:hover {{ background: var(--surface-3); }}
.table-wrap {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow-x: auto; padding: 8px;
}}
table {{ width: 100%; border-collapse: collapse; font-size: 0.83rem; text-align: left; }}
th {{
  background: #0f172a; color: var(--text-muted); font-weight: 700; padding: 11px 12px;
  border-bottom: 1px solid var(--border); white-space: nowrap; cursor: pointer; user-select: none;
}}
th:hover {{ color: #fff; }}
td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
tr.main-row {{ cursor: pointer; transition: background 0.15s; }}
tr.main-row:hover td {{ background: rgba(30,41,59,0.65); }}
.model-cell {{ white-space: normal; min-width: 230px; }}
.expand-hint {{ font-size: 0.72rem; color: var(--blue); margin-left: 6px; }}
.tag-quant {{ background: #334155; color: #f1f5f9; padding: 2px 6px; border-radius: 5px; font-size: 0.75rem; font-weight: 700; }}
.rank-pill {{ font-weight: 800; color: var(--gold); }}
.score-pill {{ padding: 3px 9px; border-radius: 999px; font-weight: 800; font-size: 0.82rem; display: inline-block; }}
.band-green .score-pill, .score-pill.band-green {{ background: rgba(16,185,129,0.2); color: #34d399; border: 1px solid rgba(16,185,129,0.45); }}
.band-yellow .score-pill, .score-pill.band-yellow {{ background: rgba(245,158,11,0.2); color: #fbbf24; border: 1px solid rgba(245,158,11,0.45); }}
.band-orange .score-pill, .score-pill.band-orange {{ background: rgba(249,115,22,0.2); color: #fb923c; border: 1px solid rgba(249,115,22,0.45); }}
.band-red .score-pill, .score-pill.band-red, .score-pill.band-fail {{ background: rgba(239,68,68,0.2); color: #f87171; border: 1px solid rgba(239,68,68,0.45); }}
.status-badge {{ padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 700; }}
.status-badge.ok {{ background: rgba(16,185,129,0.18); color: #34d399; }}
.status-badge.err {{ background: rgba(239,68,68,0.18); color: #f87171; }}
.detail-panel {{ background: #0b1220; border: 1px solid #24324a; border-radius: 10px; padding: 14px; white-space: normal; }}
.dims-strip {{ font-size: 0.8rem; color: #cbd5e1; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid #1e293b; }}
.sess-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; }}
.sess-box {{ background: #111827; border: 1px solid #1f293d; border-radius: 8px; padding: 10px 12px; }}
.sess-title {{ font-weight: 700; color: var(--blue); font-size: 0.82rem; margin-bottom: 4px; }}
.sess-meta {{ font-size: 0.76rem; color: var(--text-muted); margin-bottom: 8px; }}
.turn-preview {{ font-size: 0.75rem; color: #cbd5e1; background: rgba(15,23,42,0.65); padding: 6px 8px; border-radius: 6px; margin-top: 6px; line-height: 1.4; }}
</style>
</head>
<body>
<div class="container">
  <div class="nav-switch">
    <div style="font-weight:800; color:#f8fafc;">🏛️ AetherMind Bare-Metal LLM Benchmark Lab</div>
    <div class="nav-tabs">
      <a class="nav-tab inactive" href="index.html">🏆 Arena 13 Áreas & Opus (219)</a>
      <a class="nav-tab inactive" href="4_pilares.html">🧭 Painel 4 Pilares</a>
      <a class="nav-tab active" href="human_conv_v5.html">💬 Arena Conversacional v5 ({comp_cnt}/{total_cnt})</a>
      <a class="nav-tab inactive" href="finalistas_5.html">🥇 5 Finalistas · Quants & Tuning (24)</a>
    </div>
  </div>

  <div class="header">
    <span class="badge">KoboldCPP v1.125.1 · CPU Xeon AVX2 (--usemmap) · Streaming SSE + /api/extra/perf</span>
    <h1>Arena Conversacional Humana & Velocidade (v5)</h1>
    <p class="subtitle">Avaliação empírica de {total_cnt} modelos focados em diálogo humano contínuo em Português (PT-BR), memória multi-turno, empatia/roleplay sem quebrar personagem e fluidez real (TTFT + TG t/s). Atualizado em {generated_at}.</p>
  </div>

  <div class="pillars-grid">{cards_section}</div>

  <div class="methodology-box">
    <div class="methodology-title">📐 Metodologia Empírica (3 Sessões Reais · 16 Turnos Contínuos · 0–100 Pontos)</div>
    <div>
      <b>Qualidade (70 pts):</b> PT-BR Puro (15 pts: penaliza CJK e mistura em inglês) + Naturalidade Anti-Robô (20 pts: ritmo humano sem listões nem "como uma IA") + Coerência, Memória & Raciocínio Prático (20 pts: recall <i>Lucas/Tobby/9h/Marcos</i> + divisão prática <i>R$ 300 ÷ 7 ≈ 42,86</i> + anti-loop) + Persona & Empatia (15 pts).
      <br><b>Velocidade Real (30 pts):</b> TTFT médio (15 pts; máximo &le; 0,8s) + TG sustentado em tokens/s (15 pts; máximo &ge; 20 t/s). Clique em qualquer linha abaixo para abrir os detalhes por sessão.
    </div>
  </div>

  <div class="control-bar">
    <input id="searchInput" class="search-input" type="text" placeholder="Filtrar por modelo, família, quantização ou status..." oninput="filterRows()">
    <button class="btn" onclick="expandAll(true)">Expandir todas</button>
    <button class="btn" onclick="expandAll(false)">Recolher todas</button>
    <button class="btn" onclick="sortTable('total', true)">Ordenar por Total</button>
    <button class="btn" onclick="sortTable('qual', true)">Ordenar por Qualidade</button>
    <button class="btn" onclick="sortTable('tg', true)">Ordenar por TG (t/s)</button>
  </div>

  <div class="table-wrap">
    <table id="arenaTable">
      <thead>
        <tr>
          <th onclick="sortTable('rank', false)">Rank</th>
          <th onclick="sortTable('name', false)">Modelo</th>
          <th onclick="sortTable('family', false)">Família</th>
          <th>Quant</th>
          <th onclick="sortTable('size', true)">Tam.</th>
          <th onclick="sortTable('total', true)">Total /100 ▾</th>
          <th onclick="sortTable('qual', true)">Qualidade /70</th>
          <th onclick="sortTable('speed', true)">Veloc. /30</th>
          <th onclick="sortTable('ttft', false)">TTFT</th>
          <th onclick="sortTable('tg', true)">TG (t/s)</th>
          <th>Recall</th>
          <th>Math42</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody id="arenaBody">
        {''.join(table_rows_html)}
      </tbody>
    </table>
  </div>
</div>

<script>
function toggleDetail(cid) {{
  const row = document.getElementById('detail-' + cid);
  if (!row) return;
  row.style.display = (row.style.display === 'none' || !row.style.display) ? 'table-row' : 'none';
}}
function expandAll(show) {{
  document.querySelectorAll('tr.detail-row').forEach(r => {{
    const parent = document.querySelector(`tr.main-row[data-id="${{r.dataset.parent}}"]`);
    if (parent && parent.style.display !== 'none') {{
      r.style.display = show ? 'table-row' : 'none';
    }}
  }});
}}
function filterRows() {{
  const q = document.getElementById('searchInput').value.trim().toLowerCase();
  document.querySelectorAll('tr.main-row').forEach(tr => {{
    const match = !q || (tr.dataset.search || '').includes(q);
    tr.style.display = match ? '' : 'none';
    const det = document.getElementById('detail-' + tr.dataset.id);
    if (det && !match) det.style.display = 'none';
  }});
}}
let lastSortKey = 'total';
let lastDesc = true;
function sortTable(key, defaultDesc) {{
  if (lastSortKey === key) {{ lastDesc = !lastDesc; }} else {{ lastDesc = defaultDesc; lastSortKey = key; }}
  const tbody = document.getElementById('arenaBody');
  const pairs = [];
  tbody.querySelectorAll('tr.main-row').forEach(tr => {{
    pairs.push([tr, document.getElementById('detail-' + tr.dataset.id)]);
  }});
  pairs.sort((a, b) => {{
    const va = a[0].dataset[key] || '';
    const vb = b[0].dataset[key] || '';
    const na = parseFloat(va), nb = parseFloat(vb);
    let cmp = (!isNaN(na) && !isNaN(nb)) ? (na - nb) : va.localeCompare(vb);
    return lastDesc ? -cmp : cmp;
  }});
  pairs.forEach(([tr, det]) => {{
    tbody.appendChild(tr);
    if (det) tbody.appendChild(det);
  }});
}}
</script>
</body>
</html>"""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    out = build_html()
    print(f"HTML gerado em: {out} ({out.stat().st_size} bytes)")
