# -*- coding: utf-8 -*-
from __future__ import annotations

import html
import json
from pathlib import Path

V7_JSON = Path(r"F:\data\proof_arena_v7_9b_14b_tts.json")
OUT_HTML = Path(r"F:\data\PAINEL_ARENA_V7_9B_14B_TTS.html")
OUT_MD = Path(r"F:\data\RELATORIO_ARENA_V7_9B_14B_TTS.md")


def main() -> int:
    d = json.loads(V7_JSON.read_text(encoding="utf-8"))
    rows = list((d.get("results") or {}).values())
    rows.sort(
        key=lambda x: (
            float(x.get("rlm_100") or 0),
            float((x.get("tts_clean") or {}).get("tts_clean_pct") or 0),
            float(x.get("baseline_100") or 0),
            float(x.get("avg_tg_tps") or 0),
        ),
        reverse=True,
    )
    gen_at = d.get("generated_at", "")

    md = [
        "# 🎙️ AetherMind — Arena v7: Modelos 9B a 14B Humanizados para Áudio/TTS + Lambda-RLM",
        "",
        f"**Data:** `{gen_at}` | **Foco:** Conversa fluida pronta para sintetizador de voz (`TTS-Clean %`), Lógica, Memória Dinâmica e Persona Anti-IA sob `Lambda-RLM`",
        "",
        "| Rank | Params | Modelo | Quant | Modo | Base /100 | RLM /100 | Delta | TTS-Clean | TTFT | TG (t/s) | TDR |",
        "| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for i, r in enumerate(rows, 1):
        tts = r.get("tts_clean") or {}
        tdr = r.get("tdr") or {}
        tdr_s = f"{tdr.get('display_4101_count',0)}/{tdr.get('wer_141_count',0)}/{tdr.get('watchdog_dmp_count',0)}"
        md.append(
            f"| #{i} | `{r.get('params')}` | **`{r.get('name')}`** | `{r.get('quant')}` | `{r.get('hw_mode')}` | "
            f"{r.get('baseline_100')} | **{r.get('rlm_100')}** | `{r.get('delta'):+.1f}` | "
            f"**{tts.get('tts_clean_pct')}%** ({tts.get('clean_turns')}) | {r.get('avg_ttft_s')}s | {r.get('avg_tg_tps')} | {tdr_s} |"
        )
    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    trs = []
    for i, r in enumerate(rows, 1):
        tts = r.get("tts_clean") or {}
        rlm = r.get("rlm_100", 0)
        tp = float(tts.get("tts_clean_pct") or 0)
        bcls = "band-green" if rlm >= 95 and tp >= 95 else ("band-yellow" if rlm >= 85 else "band-red")
        tcls = "band-green" if tp >= 95 else ("band-yellow" if tp >= 50 else "band-red")
        trs.append(
            f"<tr><td><span class='rank-pill'>#{i}</span></td>"
            f"<td><span class='tag-quant'>{html.escape(str(r.get('params')))}</span></td>"
            f"<td><b>{html.escape(str(r.get('name')))}</b></td>"
            f"<td><span class='tag-quant'>{html.escape(str(r.get('quant')))}</span></td>"
            f"<td>{html.escape(str(r.get('hw_mode')))}</td>"
            f"<td>{r.get('baseline_100')}</td>"
            f"<td><span class='score-pill {bcls}'>{rlm}</span></td>"
            f"<td>{r.get('delta'):+.1f}</td>"
            f"<td><span class='score-pill {tcls}'>{tp}% ({tts.get('clean_turns')})</span></td>"
            f"<td>{r.get('avg_ttft_s')}s</td>"
            f"<td><b>{r.get('avg_tg_tps')} t/s</b></td></tr>"
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AetherMind — Arena v7: 9B–14B Humanizados para Áudio/TTS + RLM</title>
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
.badge {{ display:inline-block; background:linear-gradient(135deg,#0f766e,#14b8a6); color:#fff; font-size:0.74rem; font-weight:800; padding:4px 12px; border-radius:999px; margin-bottom:10px; text-transform:uppercase; }}
h1 {{ font-size:2rem; font-weight:900; margin-bottom:8px; }}
.subtitle {{ color:var(--muted); font-size:0.94rem; max-width:900px; margin:0 auto; }}
.section {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:18px; overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:0.83rem; text-align:left; }}
th {{ background:#0f172a; color:var(--muted); padding:10px 12px; border-bottom:1px solid var(--border); white-space:nowrap; }}
td {{ padding:10px 12px; border-bottom:1px solid var(--border); white-space:nowrap; }}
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
    <div style="font-weight:800;">🏛️ AetherMind Benchmark Lab · Arena v7 (9B–14B Áudio/TTS)</div>
    <div class="nav-tabs">
      <a class="nav-tab inactive" href="human_conv_v5.html">💬 Arena v5 (20)</a>
      <a class="nav-tab inactive" href="finalistas_5.html">🥇 5 Finalistas (24)</a>
      <a class="nav-tab inactive" href="duelo_humano_logico_v6.html">🧠 Duelo v6 (1.5B–7B)</a>
      <a class="nav-tab active" href="arena_v7_9b_14b_tts.html">🎙️ Arena v7 (9B–14B TTS)</a>
    </div>
  </div>
  <div class="header">
    <span class="badge">TTS-Clean % · Lógica + Memória + Persona Anti-IA · RLM · {html.escape(gen_at)}</span>
    <h1>Arena v7: Modelos 9B a 14B Humanizados para Áudio / TTS</h1>
    <p class="subtitle">Campeão Absoluto: <b>Gemma-3-12B-it-QAT [IQ4_XS]</b> (<b>100,0/100</b> já no Baseline + <b>100% TTS-Clean</b>), seguido por <b>Gemma-2-Ataraxy-9B [Q4_K_M]</b> (<b>100,0/100</b> em RLM + <b>100% TTS-Clean</b>).</p>
  </div>
  <div class="section">
    <table><thead><tr><th>Rank</th><th>Params</th><th>Modelo</th><th>Quant</th><th>Modo</th><th>Base /100</th><th>RLM /100</th><th>Delta</th><th>TTS-Clean</th><th>TTFT</th><th>TG</th></tr></thead><tbody>{''.join(trs)}</tbody></table>
  </div>
</div>
</body>
</html>"""
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"V7_ARTIFACTS_OK: {OUT_HTML} ({OUT_HTML.stat().st_size}B), {OUT_MD} ({OUT_MD.stat().st_size}B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
