# -*- coding: utf-8 -*-
"""
AetherMind Bare-Metal LLM Benchmark Lab
Gerador do Painel HTML Dedicado e Separado: 5 Finalistas (Quantizacoes + CPU AVX2 vs GPU RX 580 Vulkan) + A/B Fiendish 3B
"""
from __future__ import annotations

import html
import json
from pathlib import Path

AB_JSON = Path(r"F:\data\proof_fiendish_3b_ab_tuning.json")
FIN_JSON = Path(r"F:\data\proof_finalists_5_tuning_arena.json")
OUT_HTML = Path(r"F:\data\PAINEL_FINALISTAS_5_QUANT_HARDWARE.html")


def band_cls(total: float | None) -> str:
    if total is None:
        return "band-fail"
    if total >= 95.0:
        return "band-green"
    if total >= 85.0:
        return "band-yellow"
    return "band-orange"


def build() -> Path:
    ab = json.loads(AB_JSON.read_text(encoding="utf-8"))
    fin = json.loads(FIN_JSON.read_text(encoding="utf-8"))

    rows_ab: list[str] = []
    for p in ab.get("profiles", []):
        sc = p.get("scoring") or {}
        tdr = p.get("tdr") or {}
        tdr_ok = (tdr.get("display_4101_count", 0) == 0 and tdr.get("wer_141_count", 0) == 0 and tdr.get("watchdog_dmp_count", 0) == 0)
        tot = sc.get("total_pts")
        rows_ab.append(
            f"<tr class='{band_cls(tot)}'>"
            f"<td><b>{html.escape(str(p.get('id')))}</b></td>"
            f"<td style='white-space:normal'>{html.escape(str(p.get('title')))}</td>"
            f"<td>{'GPU RX 580' if p.get('is_gpu') else 'CPU Xeon'}</td>"
            f"<td>{p.get('boot_seconds')}s</td>"
            f"<td>{p.get('avg_ttft_s')}s</td>"
            f"<td><b>{p.get('avg_tg_tps')} t/s</b></td>"
            f"<td><span class='score-pill {band_cls(tot)}'>{tot}</span></td>"
            f"<td>{sc.get('quality_70')}/70</td>"
            f"<td>{sc.get('speed_30')}/30</td>"
            f"<td><span class='status-badge {'ok' if tdr_ok else 'err'}'>{'ZERO TDR' if tdr_ok else 'TDR DETECTADO'}</span></td>"
            f"</tr>"
        )

    all_fin: list[dict] = []
    for eid, e in fin.get("entries", {}).items():
        for r in e.get("runs", []):
            sc = r.get("scoring") or {}
            dg = sc.get("diagnostics") or {}
            tdr = r.get("tdr") or {}
            prof = str(r.get("id", eid)).split("__")[-1]
            all_fin.append({
                "finalist": e.get("finalist", ""),
                "quant": e.get("quant", ""),
                "size_gb": e.get("size_gb", 0),
                "profile": prof,
                "is_gpu": bool(r.get("is_gpu")),
                "boot_s": r.get("boot_seconds", 0),
                "ttft": r.get("avg_ttft_s", 99),
                "tg": r.get("avg_tg_tps", 0),
                "total": sc.get("total_pts", 0),
                "qual": sc.get("quality_70", 0),
                "speed": sc.get("speed_30", 0),
                "recall": dg.get("recall", "-"),
                "math42": dg.get("math_300_div_7", False),
                "status": r.get("status", ""),
                "tdr": tdr,
            })

    all_fin.sort(key=lambda x: (x["total"], x["qual"], x["tg"]), reverse=True)
    rows_fin: list[str] = []
    for idx, x in enumerate(all_fin, 1):
        tdr = x["tdr"]
        tdr_str = f"{tdr.get('display_4101_count',0)}/{tdr.get('wer_141_count',0)}/{tdr.get('watchdog_dmp_count',0)}"
        cls = band_cls(x["total"])
        blob = f"{x['finalist']} {x['quant']} {x['profile']} {x['status']}".lower()
        hw_tag = "GPU Vulkan" if x["is_gpu"] else "CPU AVX2"
        rows_fin.append(
            f"<tr class='fin-row {cls}' data-search='{html.escape(blob)}'>"
            f"<td><span class='rank-pill'>#{idx}</span></td>"
            f"<td style='white-space:normal'><b>{html.escape(x['finalist'])}</b></td>"
            f"<td><span class='tag-quant'>{html.escape(x['quant'])}</span></td>"
            f"<td>{x['size_gb']} GiB</td>"
            f"<td><span class='tag-quant'>{html.escape(hw_tag)} · {html.escape(x['profile'])}</span></td>"
            f"<td><span class='score-pill {cls}'>{x['total']}</span></td>"
            f"<td>{x['qual']}/70</td>"
            f"<td>{x['speed']}/30</td>"
            f"<td>{x['ttft']}s</td>"
            f"<td><b>{x['tg']} t/s</b></td>"
            f"<td>{html.escape(str(x['recall']))}</td>"
            f"<td>{'SIM' if x['math42'] else 'NÃO'}</td>"
            f"<td>{tdr_str}</td>"
            f"</tr>"
        )

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AetherMind — 5 Finalistas: Quantizações & Tuning RX 580 / CPU</title>
<style>
:root {{
  --bg: #090d16; --surface: #111827; --surface-2: #1e293b; --border: #1f293d;
  --text: #f1f5f9; --muted: #94a3b8; --gold: #f59e0b; --blue: #38bdf8; --green: #10b981; --purple: #a855f7;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; padding: 24px 16px 70px; line-height: 1.5; }}
.container {{ max-width: 1440px; margin: 0 auto; }}
.nav-switch {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; background: rgba(30,41,59,0.75); border: 1px solid var(--border); padding: 12px 18px; border-radius: 12px; margin-bottom: 24px; }}
.nav-tabs {{ display: flex; gap: 10px; flex-wrap: wrap; }}
.nav-tab {{ text-decoration: none; font-size: 0.85rem; font-weight: 700; padding: 8px 14px; border-radius: 8px; }}
.nav-tab.active {{ background: #3b82f6; color: #fff; }}
.nav-tab.inactive {{ background: var(--surface-2); color: var(--muted); border: 1px solid var(--border); }}
.nav-tab.inactive:hover {{ color: #fff; border-color: #3b82f6; }}
.header {{ text-align: center; margin-bottom: 24px; }}
.badge {{ display: inline-block; background: linear-gradient(135deg, #b45309, #f59e0b); color: #fff; font-size: 0.74rem; font-weight: 800; padding: 4px 12px; border-radius: 999px; margin-bottom: 10px; text-transform: uppercase; }}
h1 {{ font-size: 2rem; font-weight: 900; margin-bottom: 8px; }}
.subtitle {{ color: var(--muted); font-size: 0.94rem; max-width: 900px; margin: 0 auto; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-bottom: 24px; }}
.card {{ background: var(--surface-2); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
.card.gold {{ border-color: rgba(245,158,11,0.5); }}
.card.blue {{ border-color: rgba(56,189,248,0.5); }}
.card.green {{ border-color: rgba(16,185,129,0.5); }}
.card.purple {{ border-color: rgba(168,85,247,0.5); }}
.card-tag {{ font-size: 0.72rem; font-weight: 800; text-transform: uppercase; color: var(--gold); margin-bottom: 6px; }}
.card-title {{ font-size: 1.05rem; font-weight: 800; margin-bottom: 6px; }}
.card-stat {{ font-size: 0.85rem; color: #cbd5e1; }}
.section {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 18px; margin-bottom: 24px; overflow-x: auto; }}
.section h2 {{ font-size: 1.2rem; margin-bottom: 12px; }}
.search {{ width: 100%; max-width: 480px; background: var(--surface-2); border: 1px solid var(--border); color: var(--text); padding: 9px 14px; border-radius: 8px; margin-bottom: 14px; font-size: 0.9rem; }}
table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; text-align: left; }}
th {{ background: #0f172a; color: var(--muted); padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
td {{ padding: 9px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
.tag-quant {{ background: #334155; color: #f1f5f9; padding: 2px 7px; border-radius: 5px; font-size: 0.74rem; font-weight: 700; }}
.rank-pill {{ font-weight: 800; color: var(--gold); }}
.score-pill {{ padding: 3px 9px; border-radius: 999px; font-weight: 800; font-size: 0.82rem; display: inline-block; }}
.score-pill.band-green {{ background: rgba(16,185,129,0.2); color: #34d399; border: 1px solid rgba(16,185,129,0.45); }}
.score-pill.band-yellow {{ background: rgba(245,158,11,0.2); color: #fbbf24; border: 1px solid rgba(245,158,11,0.45); }}
.score-pill.band-orange {{ background: rgba(249,115,22,0.2); color: #fb923c; border: 1px solid rgba(249,115,22,0.45); }}
.status-badge.ok {{ background: rgba(16,185,129,0.18); color: #34d399; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 700; }}
.status-badge.err {{ background: rgba(239,68,68,0.18); color: #f87171; padding: 2px 8px; border-radius: 6px; font-size: 0.73rem; font-weight: 700; }}
</style>
</head>
<body>
<div class="container">
  <div class="nav-switch">
    <div style="font-weight:800;">🏛️ AetherMind Benchmark Lab · Área Conversacional Separada</div>
    <div class="nav-tabs">
      <a class="nav-tab inactive" href="index.html">🏆 Arena 13 Áreas & Opus (219)</a>
      <a class="nav-tab inactive" href="4_pilares.html">🧭 4 Pilares</a>
      <a class="nav-tab inactive" href="human_conv_v5.html">💬 Arena Conversacional v5 (20)</a>
      <a class="nav-tab active" href="finalistas_5.html">🥇 5 Finalistas · Quants & Tuning (24)</a>
    </div>
  </div>

  <div class="header">
    <span class="badge">Arquivo Separado · llama-server b12420 · CPU AVX2 vs RX 580 Vulkan · Zero TDR</span>
    <h1>Dossiê dos 5 Finalistas: Quantizações & Tuning de Hardware</h1>
    <p class="subtitle">Comparativo isolado e auditado das 24 rodadas nos 5 finalistas + teste A/B do Fiendish_LLAMA_3B (`{html.escape(str(fin.get('generated_at', '')))}`).</p>
  </div>

  <div class="cards">
    <div class="card gold">
      <div class="card-tag">🥇 #1 Campeão Absoluto (Nota Perfeita)</div>
      <div class="card-title">Human-Like-Qwen2.5-1.5B-Instruct [Q8_0]</div>
      <div class="card-stat"><b>100,0 / 100</b> (Qualidade 70,0/70 + Velocidade 30,0/30)<br>GPU RX 580 Vulkan · <b>36,40 t/s</b> · TTFT <b>0,24s</b> · Recall 4/4 · Math42 SIM · ZERO TDR</div>
    </div>
    <div class="card blue">
      <div class="card-tag">🥈 #2 Vice-Campeão (2B)</div>
      <div class="card-title">Gemma4-E2B-Neon-Veil-RP-v2 [Q4_K_M]</div>
      <div class="card-stat"><b>99,2 / 100</b> (Qualidade 70,0/70 + Velocidade 29,2/30)<br>GPU RX 580 Vulkan · <b>18,60 t/s</b> · TTFT <b>0,63s</b> · Recall 4/4 · Math42 SIM · ZERO TDR</div>
    </div>
    <div class="card green">
      <div class="card-tag">🥉 Campeão em CPU Pura (0 MB VRAM)</div>
      <div class="card-title">Nano_Imp_1B [Q8_0] (-t 7 -C 0x5555555)</div>
      <div class="card-stat"><b>98,2 / 100</b> (Qualidade 68,2/70 + Velocidade 30,0/30)<br>CPU Xeon 7C · <b>24,61 t/s</b> · TTFT <b>0,57s</b> · Recorde GPU: <b>53,90 t/s</b> (i1-Q6_K)</div>
    </div>
    <div class="card purple">
      <div class="card-tag">⚡ Maior Salto A/B (Fiendish 3B)</div>
      <div class="card-title">Fiendish_LLAMA_3B [i1-Q4_K_M] GPU Vulkan</div>
      <div class="card-stat">De 13,91 t/s (KoboldCPP CPU) para <b>33,06 t/s (+137,7%)</b><br>TTFT de 1,44s para <b>0,45s</b> · <b>96,0 / 100</b> · ZERO TDR</div>
    </div>
  </div>

  <div class="section">
    <h2>🧪 Teste A/B Hardware & Engine — Fiendish_LLAMA_3B (i1-Q4_K_M, 2,09 GiB)</h2>
    <table>
      <thead>
        <tr><th>Perfil</th><th>Descrição</th><th>Hardware</th><th>Boot</th><th>TTFT</th><th>TG (t/s)</th><th>Total /100</th><th>Qual. /70</th><th>Vel. /30</th><th>TDR</th></tr>
      </thead>
      <tbody>{''.join(rows_ab)}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>🏁 Placar Completo dos 5 Finalistas (24 Execuções Ordenadas)</h2>
    <input class="search" id="q" type="text" placeholder="Filtrar por modelo, quantização (Q8_0, Q6_K, F16...) ou gpu/cpu..." oninput="filterFin()">
    <table>
      <thead>
        <tr><th>Rank</th><th>Finalista</th><th>Quant</th><th>Tam.</th><th>Perfil</th><th>Total /100</th><th>Qual. /70</th><th>Vel. /30</th><th>TTFT</th><th>TG (t/s)</th><th>Recall</th><th>Math42</th><th>TDR (4101/141/WDG)</th></tr>
      </thead>
      <tbody id="finBody">{''.join(rows_fin)}</tbody>
    </table>
  </div>
</div>
<script>
function filterFin() {{
  const q = document.getElementById('q').value.trim().toLowerCase();
  document.querySelectorAll('tr.fin-row').forEach(tr => {{
    tr.style.display = (!q || (tr.dataset.search || '').includes(q)) ? '' : 'none';
  }});
}}
</script>
</body>
</html>"""

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(doc, encoding="utf-8")
    return OUT_HTML


if __name__ == "__main__":
    p = build()
    print(f"HTML_FINALISTAS_OK: {p} ({p.stat().st_size} bytes)")
