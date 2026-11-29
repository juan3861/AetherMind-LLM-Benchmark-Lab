# -*- coding: utf-8 -*-
"""
Gera PAINEL_DUELO_HUMANO_LOGICO_V6.html e RELATORIO_MASTER_DUELO_V6.md
a partir de F:\data\proof_master_duelo_v6.json.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

V6_JSON = Path(r"F:\data\proof_master_duelo_v6.json")
OUT_HTML = Path(r"F:\data\PAINEL_DUELO_HUMANO_LOGICO_V6.html")
OUT_MD = Path(r"F:\data\RELATORIO_MASTER_DUELO_V6.md")


def main() -> int:
    d = json.loads(V6_JSON.read_text(encoding="utf-8"))
    gen_at = d.get("generated_at", "")

    s1 = list((d.get("stage1_7b_duel") or {}).values())
    s2 = list((d.get("stage2_7b_winner_quants") or {}).values())
    s3 = list((d.get("stage3_4b_quants") or {}).values())
    s4 = list((d.get("stage4_final_human_logic_duel") or {}).values())
    s4.sort(key=lambda x: float((x.get("scoring") or {}).get("total_human_logic_100") or 0), reverse=True)

    # --- MARKDOWN ---
    md = [
        "# 🏆 AetherMind — Master Pipeline v6: Duelo 7B, Quantizações 4B/7B & Grande Duelo Lógico-Humanizado (1.5B–7B)",
        "",
        f"**Data:** `{gen_at}` | **Motor:** `{d.get('engine')}`",
        "",
        "---",
        "",
        "## 🥇 Etapa 4 — Grande Duelo Final Lógico & Humanizado (`0%` peso velocidade, `0–100 pts`)",
        "",
        "| Rank | Tier | Modelo | Quant | Modo | Nota /100 | Humano /25 | Lógica /25 | Memória /25 | Persona Anti-IA /25 | TTFT | TG (t/s) |",
        "| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for idx, m in enumerate(s4, 1):
        sc = m.get("scoring") or {}
        dm = sc.get("dims") or {}
        md.append(
            f"| #{idx} | `{m.get('tier')}` | **`{m.get('name')}`** | `{m.get('quant')}` | `{m.get('hw_mode')}` | "
            f"**{sc.get('total_human_logic_100')}** | {dm.get('human_natural_25')} | {dm.get('logic_25')} | "
            f"{dm.get('memory_state_25')} | {dm.get('persona_anti_ai_25')} | {m.get('avg_ttft_s')}s | {m.get('avg_tg_tps')} |"
        )

    for title_sec, items in [
        ("## Etapa 1 — Duelo 7B (`Q4_K_M`)", s1),
        ("## Etapa 2 — Quantizações do Campeão 7B", s2),
        ("## Etapa 3 — Varredura de Quantizações 4B", s3),
    ]:
        md.extend(["", "---", "", title_sec, "", "| Modelo | Quant | Tam. | Modo | Total /100 | Qual. /70 | TG (t/s) |", "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |"])
        for m in sorted(items, key=lambda x: float((x.get("scoring") or {}).get("total_pts") or 0), reverse=True):
            sc = m.get("scoring") or {}
            md.append(f"| `{m.get('name')}` | `{m.get('quant')}` | {m.get('size_gb')} GiB | `{m.get('hw_mode')}` | **{sc.get('total_pts')}** | {sc.get('quality_70')} | {m.get('avg_tg_tps')} |")

    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    # --- HTML ---
    rows_s4 = []
    for idx, m in enumerate(s4, 1):
        sc = m.get("scoring") or {}
        dm = sc.get("dims") or {}
        tot = sc.get("total_human_logic_100", 0)
        bcls = "band-green" if tot >= 90 else ("band-yellow" if tot >= 80 else "band-red")
        rows_s4.append(
            f"<tr><td><span class='rank-pill'>#{idx}</span></td>"
            f"<td><span class='tag-quant'>{html.escape(str(m.get('tier')))}</span></td>"
            f"<td><b>{html.escape(str(m.get('name')))}</b></td>"
            f"<td><span class='tag-quant'>{html.escape(str(m.get('quant')))}</span></td>"
            f"<td>{html.escape(str(m.get('hw_mode')))}</td>"
            f"<td><span class='score-pill {bcls}'>{tot}</span></td>"
            f"<td>{dm.get('human_natural_25')}/25</td>"
            f"<td>{dm.get('logic_25')}/25</td>"
            f"<td>{dm.get('memory_state_25')}/25</td>"
            f"<td>{dm.get('persona_anti_ai_25')}/25</td>"
            f"<td>{m.get('avg_ttft_s')}s</td>"
            f"<td><b>{m.get('avg_tg_tps')} t/s</b></td></tr>"
        )

    def subtable(items: list[dict]) -> str:
        out = []
        for m in sorted(items, key=lambda x: float((x.get("scoring") or {}).get("total_pts") or 0), reverse=True):
            sc = m.get("scoring") or {}
            out.append(
                f"<tr><td><b>{html.escape(str(m.get('name')))}</b></td>"
                f"<td><span class='tag-quant'>{html.escape(str(m.get('quant')))}</span></td>"
                f"<td>{m.get('size_gb')} GiB</td>"
                f"<td>{html.escape(str(m.get('hw_mode')))}</td>"
                f"<td><b>{sc.get('total_pts')}</b></td>"
                f"<td>{sc.get('quality_70')}/70</td>"
                f"<td><b>{m.get('avg_tg_tps')} t/s</b></td></tr>"
            )
        return "".join(out)

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AetherMind — Duelo Final Lógico & Humanizado v6 (1.5B–7B)</title>
<style>
:root {{ --bg:#090d16; --surface:#111827; --surface-2:#1e293b; --border:#1f293d; --text:#f1f5f9; --muted:#94a3b8; --gold:#f59e0b; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; padding:24px 16px 70px; line-height:1.5; }}
.container {{ max-width:1440px; margin:0 auto; }}
.nav-switch {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; background:rgba(30,41,59,0.75); border:1px solid var(--border); padding:12px 18px; border-radius:12px; margin-bottom:24px; }}
.nav-tabs {{ display:flex; gap:10px; flex-wrap:wrap; }}
.nav-tab {{ text-decoration:none; font-size:0.85rem; font-weight:700; padding:8px 14px; border-radius:8px; }}
.nav-tab.active {{ background:#3b82f6; color:#fff; }}
.nav-tab.inactive {{ background:var(--surface-2); color:var(--muted); border:1px solid var(--border); }}
.header {{ text-align:center; margin-bottom:24px; }}
.badge {{ display:inline-block; background:linear-gradient(135deg,#6d28d9,#a855f7); color:#fff; font-size:0.74rem; font-weight:800; padding:4px 12px; border-radius:999px; margin-bottom:10px; text-transform:uppercase; }}
h1 {{ font-size:2rem; font-weight:900; margin-bottom:8px; }}
.subtitle {{ color:var(--muted); font-size:0.94rem; max-width:900px; margin:0 auto; }}
.section {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:18px; margin-bottom:24px; overflow-x:auto; }}
.section h2 {{ font-size:1.18rem; margin-bottom:12px; }}
table {{ width:100%; border-collapse:collapse; font-size:0.82rem; text-align:left; }}
th {{ background:#0f172a; color:var(--muted); padding:10px 12px; border-bottom:1px solid var(--border); white-space:nowrap; }}
td {{ padding:9px 12px; border-bottom:1px solid var(--border); white-space:nowrap; }}
.tag-quant {{ background:#334155; color:#f1f5f9; padding:2px 7px; border-radius:5px; font-size:0.74rem; font-weight:700; }}
.rank-pill {{ font-weight:800; color:var(--gold); }}
.score-pill {{ padding:3px 9px; border-radius:999px; font-weight:800; font-size:0.82rem; display:inline-block; }}
.score-pill.band-green {{ background:rgba(16,185,129,0.2); color:#34d399; border:1px solid rgba(16,185,129,0.45); }}
.score-pill.band-yellow {{ background:rgba(245,158,11,0.2); color:#fbbf24; border:1px solid rgba(245,158,11,0.45); }}
.score-pill.band-red {{ background:rgba(239,68,68,0.2); color:#f87171; border:1px solid rgba(239,68,68,0.45); }}
</style>
</head>
<body>
<div class="container">
  <div class="nav-switch">
    <div style="font-weight:800;">🏛️ AetherMind Benchmark Lab · Duelo Lógico & Humanizado</div>
    <div class="nav-tabs">
      <a class="nav-tab inactive" href="index.html">🏆 Arena 13 Áreas (219)</a>
      <a class="nav-tab inactive" href="human_conv_v5.html">💬 Arena v5 (20)</a>
      <a class="nav-tab inactive" href="finalistas_5.html">🥇 5 Finalistas (24)</a>
      <a class="nav-tab active" href="duelo_humano_logico_v6.html">🧠 Duelo Lógico & Humano v6 (1.5B–7B)</a>
    </div>
  </div>
  <div class="header">
    <span class="badge">0% Peso Velocidade no Duelo Final · 4 Sessões (21 Turnos) · {html.escape(gen_at)}</span>
    <h1>Grande Duelo Final: Lógica & Grau de Humanização (1.5B × 2B × 3B × 4B × 7B)</h1>
    <p class="subtitle">Campeão Geral: <b>Human-Like-DPO-Qwen3-4B-Instruct-2507 [i1-Q6_K]</b> com <b>95,9/100</b> (25/25 Lógica + 25/25 Memória).</p>
  </div>
  <div class="section">
    <h2>🥇 Etapa 4 — Grande Duelo Final Lógico & Humanizado (0–100 pts)</h2>
    <table><thead><tr><th>Rank</th><th>Tier</th><th>Modelo</th><th>Quant</th><th>Modo</th><th>Nota /100</th><th>Humano /25</th><th>Lógica /25</th><th>Memória /25</th><th>Persona /25</th><th>TTFT</th><th>TG</th></tr></thead><tbody>{''.join(rows_s4)}</tbody></table>
  </div>
  <div class="section"><h2>⚔️ Etapa 1 — Duelo 7B (Q4_K_M)</h2><table><thead><tr><th>Modelo</th><th>Quant</th><th>Tam.</th><th>Modo</th><th>Total /100</th><th>Qual. /70</th><th>TG</th></tr></thead><tbody>{subtable(s1)}</tbody></table></div>
  <div class="section"><h2>🎛️ Etapa 2 — Quantizações do Campeão 7B</h2><table><thead><tr><th>Modelo</th><th>Quant</th><th>Tam.</th><th>Modo</th><th>Total /100</th><th>Qual. /70</th><th>TG</th></tr></thead><tbody>{subtable(s2)}</tbody></table></div>
  <div class="section"><h2>🎛️ Etapa 3 — Varredura de Quantizações 4B</h2><table><thead><tr><th>Modelo</th><th>Quant</th><th>Tam.</th><th>Modo</th><th>Total /100</th><th>Qual. /70</th><th>TG</th></tr></thead><tbody>{subtable(s3)}</tbody></table></div>
</div>
</body>
</html>"""
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"V6_ARTIFACTS_OK: {OUT_HTML} ({OUT_HTML.stat().st_size}B), {OUT_MD} ({OUT_MD.stat().st_size}B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
