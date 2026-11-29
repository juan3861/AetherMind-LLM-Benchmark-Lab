# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from pathlib import Path


def main() -> int:
    ab = json.loads(Path(r"F:\data\proof_fiendish_3b_ab_tuning.json").read_text(encoding="utf-8"))
    fin = json.loads(Path(r"F:\data\proof_finalists_5_tuning_arena.json").read_text(encoding="utf-8"))

    gen_at = fin.get("generated_at", "")
    eng = fin.get("engine", "")
    lines: list[str] = [
        "# 🏆 AetherMind — Dossiê dos 5 Finalistas: Quantizações & Tuning Hardware (CPU AVX2 vs GPU RX 580 Vulkan)",
        "",
        f"**Data:** `{gen_at}` | **Motor Otimizado:** `{eng}` (`build 12420`) vs Baseline `KoboldCPP v1.125.1`",
        "",
        "---",
        "",
        "## 1. Teste A/B Hardware & Engine — `Fiendish_LLAMA_3B` (`i1-Q4_K_M`, 2.09 GiB)",
        "",
        "| Perfil | Boot | TTFT | TG (t/s) | Total /100 | Qual. /70 | Veloc. /30 | TDR (4101 / 141 / WDG) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for p in ab.get("profiles", []):
        sc = p.get("scoring") or {}
        tdr = p.get("tdr") or {}
        tdr_s = f"{tdr.get('display_4101_count', 0)} / {tdr.get('wer_141_count', 0)} / {tdr.get('watchdog_dmp_count', 0)}"
        lines.append(
            f"| `{p.get('id')}` | {p.get('boot_seconds')}s | {p.get('avg_ttft_s')}s | **{p.get('avg_tg_tps')}** | "
            f"**{sc.get('total_pts')}** | {sc.get('quality_70')} | {sc.get('speed_30')} | {tdr_s} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Placar Completo — 5 Finalistas × Quantizações × CPU/GPU (24 Execuções)",
        "",
        "| Rank | Finalista | Quant | Tam. | Perfil | Total /100 | Qual. /70 | Veloc. /30 | TTFT | TG (t/s) | Recall | Math42 | TDR |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    rows = []
    for eid, e in fin.get("entries", {}).items():
        for r in e.get("runs", []):
            sc = r.get("scoring") or {}
            dg = sc.get("diagnostics") or {}
            tdr = r.get("tdr") or {}
            prof = str(r.get("id", eid)).split("__")[-1]
            tdr_s = f"{tdr.get('display_4101_count', 0)}/{tdr.get('wer_141_count', 0)}/{tdr.get('watchdog_dmp_count', 0)}"
            rows.append((
                float(sc.get("total_pts") or -1),
                float(sc.get("quality_70") or -1),
                float(r.get("avg_tg_tps") or -1),
                e.get("finalist"), e.get("quant"), e.get("size_gb"), prof,
                sc.get("total_pts"), sc.get("quality_70"), sc.get("speed_30"),
                r.get("avg_ttft_s"), r.get("avg_tg_tps"),
                dg.get("recall"), "SIM" if dg.get("math_300_div_7") else "NÃO", tdr_s,
            ))
    rows.sort(reverse=True)
    for idx, x in enumerate(rows, 1):
        lines.append(
            f"| #{idx} | **`{x[3]}`** | `{x[4]}` | {x[5]} GiB | `{x[6]}` | **{x[7]}** | {x[8]} | {x[9]} | "
            f"{x[10]}s | **{x[11]}** | {x[12]} | {x[13]} | {x[14]} |"
        )

    out = Path(r"F:\data\RELATORIO_FINALISTAS_5_QUANT_HARDWARE.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"REPORT_OK: {out} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
