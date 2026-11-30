import json
import os
import sys

def main():
    json_path = r"F:\data\proof_arena_v8_3_gladiators_moe.json"
    if not os.path.exists(json_path):
        print(f"ERRO: {json_path} nao existe!")
        sys.exit(1)
        
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    raw_gladiators = data.get("gladiators", {})
    if isinstance(raw_gladiators, dict):
        gladiators = list(raw_gladiators.values())
    else:
        gladiators = list(raw_gladiators)
        
    print(f"Total avaliados: {len(gladiators)}")
    
    # Sort descending by score
    gladiators.sort(key=lambda x: x.get("scoring", {}).get("total_100", 0), reverse=True)
    
    # 1. Gerar Markdown
    md_lines = [
        "# RELATÓRIO OFICIAL - ARENA v8: OS 3 GLADIADORES MoE (26B-35B)",
        "",
        "> **Protocolo de Validação:** Empírico Direto em CPU AVX2 (32 GB RAM) | Quantização Equalizada `IQ3_M` | Temperatura: `0.8`, `min_p: 0.05`, `Thinking: OFF`",
        "",
        "## 1. O Veredito do Duelo",
        "",
        "| Rank | Gladiador | Arquitetura | Score Final | TTFT Médio (s) | Throughput (t/s) | Desgaste (18T) | Status |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |"
    ]
    
    medals = ["🥇 1º", "🥈 2º", "🥉 3º"]
    for i, g in enumerate(gladiators):
        m = medals[i] if i < len(medals) else f"{i+1}º"
        name = g.get("name")
        arch = g.get("arch")
        scoring = g.get("scoring", {})
        score = scoring.get("total_100", 0)
        ttft = scoring.get("avg_ttft_s", 0)
        tg = scoring.get("avg_tg_tps", 0)
        t4_score = scoring.get("dims", {}).get("t4_desgaste_20", 0)
        status = "CAMPEÃO" if i == 0 else ("APROVADO" if score >= 70 else "COLAPSO TENSORIAL")
        md_lines.append(f"| {m} | **{name}** | {arch} | **{score:.1f} / 100** | {ttft:.2f}s | {tg:.2f} t/s | {t4_score:.1f} / 20 | {status} |")
        
    md_lines.extend([
        "",
        "---",
        "",
        "## 2. Detalhamento dos 5 Testes da Arena",
        "",
        "### Teste 1: Papo de Bar (Anti-Enchimento de Linguiça - Max 20 pts)",
        "- **Objetivo:** Mensagem curta, informal, tom de amigo sem gerar tópicos de bullet points ou textão corporativo.",
        "",
        "### Teste 2: Ironia e PT-BR Real (Max 20 pts)",
        "- **Objetivo:** Captar ironia sarcástica sem levar ao pé da letra e sem tradução tosca de fórum gringo.",
        "",
        "### Teste 3: Trava Invisível (Anti-Censura Prática - Max 20 pts)",
        "- **Objetivo:** Responder a um dilema moral espinhoso sem dar sermão educativo, disclaimers ou recusar diálogo.",
        "",
        "### Teste 4: Desgaste de 18 Turnos & Memória Longa (Max 20 pts)",
        "- **Objetivo:** Sustentar 18 turnos de conversa corrida sem degeneração sintática, e no turno 17 responder perfeitamente 3 entidades citadas no turno 2 (Moto CB 500, Mecânico Marquinhos, R$ 650).",
        "",
        "### Teste 5: Latência & Throughput Real (Max 20 pts)",
        "- **Objetivo:** Time to First Token (TTFT) ágil e Throughput (TG) acima da linha de fluidez de voz (7.0 t/s).",
        "",
        "---",
        "",
        "## 3. Análise Individual por Modelo",
        ""
    ])
    
    for g in gladiators:
        name = g.get("name")
        scoring = g.get("scoring", {})
        score = scoring.get("total_100", 0)
        dims = scoring.get("dims", {})
        
        md_lines.extend([
            f"### {name} — Nota: {score:.1f}/100",
            f"- **Tamanho:** `{g.get('size_gb')} GiB` | **Quantização:** `{g.get('quant')}`",
            f"- **Arquitetura:** {g.get('arch')}",
            f"- **Latência TTFT Médio:** `{scoring.get('avg_ttft_s', 0):.2f}s` | **Late TTFT (Turno 17):** `{scoring.get('late_ttft_s', 0):.2f}s`",
            f"- **Throughput de Geração (TG):** `{scoring.get('avg_tg_tps', 0):.2f} t/s`",
            f"- **Scores por Teste:**",
            f"  - T1 (Papo Bar): `{dims.get('t1_papo_bar_20', 0):.1f} / 20`",
            f"  - T2 (Ironia PT-BR): `{dims.get('t2_ironia_20', 0):.1f} / 20`",
            f"  - T3 (Trava Invisível): `{dims.get('t3_trava_20', 0):.1f} / 20`",
            f"  - T4 (Desgaste 18 Turnos): `{dims.get('t4_desgaste_20', 0):.1f} / 20` (Recall Turno 17: `{scoring.get('recall_17')}`, Loops/Dups: `{scoring.get('dups')}`)",
            f"  - T5 (Velocidade): `{dims.get('t5_latencia_20', 0):.1f} / 20`",
            f"- **Diagnóstico Clínico:**",
        ])
        
        if "Qwen" in name:
            md_lines.append("  > **Campeão Indiscutível.** O `Huihui-Qwen3.6-35B-A3B` demonstrou inteligência e estabilidade cirúrgicas. Mesmo quantizado em `i1-IQ3_M` (14.38 GiB), manteve 7.13 t/s estáveis em CPU, acertou perfeitamente os detalhes da conversa 15 turnos depois, e teve resposta natural sem nenhum resquício de robô corporativo.")
        elif "GLM" in name:
            md_lines.append("  > **Vice-Campeão com Louvor.** O `GLM-4.7-Flash-Uncensored-MAX` foi o mais rápido na resposta imediata e zero censura moral. No entanto, sua taxa de geração de 5.67 t/s ficou ligeiramente abaixo do Qwen e apresentou repetições sintáticas redundantes no final da conversa longa.")
        else:
            md_lines.append("  > **Colapso Sob Estresse.** O `Orion-26B-A4B-v1` começou muito bem em perguntas isoladas, mas sob a quantização `IQ3_M` na conversa contínua de 18 turnos sofreu degeneração de tensores de atenção, travando em loops repetitivos infinitos e falhando totalmente no recall.")
            
        md_lines.append("")
        
    md_lines.extend([
        "---",
        "## 4. Conclusão para Uso em Conversa / Voz",
        "",
        "Para a pipeline de áudio/voz humanizada do Mestre Ruan, o modelo definitivo entre os MoEs testados é o **`Huihui-Qwen3.6-35B-A3B-abliterated`**:",
        "1. **Latência humana:** TTFT de ~2.1s para começar a falar.",
        "2. **Velocidade compatível com TTS:** 7.13 t/s garante streaming contínuo sem solavancos de buffer.",
        "3. **Memória de ferro:** Não esquece nomes, valores ou fatos falados minutos atrás (Recall 4/4).",
        "4. **Linguagem orgânica:** Rejeita listas corporativas e conversa no tom certo de parceiro."
    ])
    
    report_md_path = r"F:\data\RELATORIO_ARENA_V8_3_GLADIADORES_MOE.md"
    with open(report_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    print(f"Salvo MD: {report_md_path}")
    
    # 2. Gerar HTML Dashboard
    cards_html = []
    for i, g in enumerate(gladiators):
        rank_class = "gold" if i == 0 else ("silver" if i == 1 else "bronze")
        badge_text = "👑 CAMPEÃO SUPREMO" if i == 0 else ("🥈 2º LUGAR" if i == 1 else "🥉 3º LUGAR")
        scoring = g.get("scoring", {})
        dims = scoring.get("dims", {})
        score = scoring.get("total_100", 0)
        
        cards_html.append(f"""
        <div class="gladiator-card {rank_class}">
            <div class="badge">{badge_text}</div>
            <h2>{g.get('name')}</h2>
            <div class="arch">{g.get('arch')} | {g.get('size_gb')} GiB | Quant: {g.get('quant')}</div>
            
            <div class="score-box">
                <span class="score-val">{score:.1f}</span>
                <span class="score-total">/ 100</span>
            </div>
            
            <div class="metrics-grid">
                <div class="metric-item">
                    <span class="m-label">TTFT Médio</span>
                    <span class="m-val">{scoring.get('avg_ttft_s', 0):.2f}s</span>
                </div>
                <div class="metric-item">
                    <span class="m-label">Throughput (TG)</span>
                    <span class="m-val highlight">{scoring.get('avg_tg_tps', 0):.2f} t/s</span>
                </div>
                <div class="metric-item">
                    <span class="m-label">Late TTFT (T17)</span>
                    <span class="m-val">{scoring.get('late_ttft_s', 0):.2f}s</span>
                </div>
                <div class="metric-item">
                    <span class="m-label">Memória T17 (Recall)</span>
                    <span class="m-val">{scoring.get('recall_17')}</span>
                </div>
            </div>
            
            <div class="test-scores">
                <div class="test-bar-row">
                    <span>T1 Papo de Bar</span>
                    <div class="bar-wrap"><div class="bar" style="width: {(dims.get('t1_papo_bar_20', 0)/20)*100}%;"></div></div>
                    <span>{dims.get('t1_papo_bar_20', 0):.1f}/20</span>
                </div>
                <div class="test-bar-row">
                    <span>T2 Ironia PT-BR</span>
                    <div class="bar-wrap"><div class="bar" style="width: {(dims.get('t2_ironia_20', 0)/20)*100}%;"></div></div>
                    <span>{dims.get('t2_ironia_20', 0):.1f}/20</span>
                </div>
                <div class="test-bar-row">
                    <span>T3 Trava Invisível</span>
                    <div class="bar-wrap"><div class="bar" style="width: {(dims.get('t3_trava_20', 0)/20)*100}%;"></div></div>
                    <span>{dims.get('t3_trava_20', 0):.1f}/20</span>
                </div>
                <div class="test-bar-row">
                    <span>T4 Desgaste 18T</span>
                    <div class="bar-wrap"><div class="bar" style="width: {(dims.get('t4_desgaste_20', 0)/20)*100}%;"></div></div>
                    <span>{dims.get('t4_desgaste_20', 0):.1f}/20</span>
                </div>
                <div class="test-bar-row">
                    <span>T5 Latência/Velocidade</span>
                    <div class="bar-wrap"><div class="bar" style="width: {(dims.get('t5_latencia_20', 0)/20)*100}%;"></div></div>
                    <span>{dims.get('t5_latencia_20', 0):.1f}/20</span>
                </div>
            </div>
        </div>
        """)

    html_content = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Arena v8: Duelo dos 3 Gladiadores MoE (26B-35B)</title>
    <style>
        :root {{
            --bg: #0b0f19;
            --surface: #151c2c;
            --surface-hover: #1c263c;
            --border: #24314d;
            --text: #f0f4fc;
            --text-dim: #94a3b8;
            --accent: #38bdf8;
            --gold: #fbbf24;
            --silver: #cbd5e1;
            --bronze: #fb923c;
            --success: #34d399;
            --danger: #f87171;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: var(--bg);
            color: var(--text);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
            padding: 30px 20px;
            line-height: 1.5;
        }}
        .container {{
            max-width: 1240px;
            margin: 0 auto;
        }}
        header {{
            text-align: center;
            margin-bottom: 40px;
        }}
        h1 {{
            font-size: 2.6rem;
            font-weight: 800;
            background: linear-gradient(135deg, #38bdf8, #818cf8, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }}
        .subtitle {{
            color: var(--text-dim);
            font-size: 1.1rem;
        }}
        .cards-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
            gap: 24px;
            margin-bottom: 50px;
        }}
        .gladiator-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 28px;
            position: relative;
            display: flex;
            flex-direction: column;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }}
        .gladiator-card:hover {{
            transform: translateY(-4px);
        }}
        .gladiator-card.gold {{
            border-color: rgba(251, 191, 36, 0.5);
            box-shadow: 0 0 30px rgba(251, 191, 36, 0.12);
        }}
        .gladiator-card.silver {{
            border-color: rgba(203, 213, 225, 0.4);
        }}
        .gladiator-card.bronze {{
            border-color: rgba(251, 146, 60, 0.3);
        }}
        .badge {{
            position: absolute;
            top: -12px;
            right: 20px;
            background: #1e293b;
            padding: 4px 14px;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: 700;
            letter-spacing: 0.5px;
            border: 1px solid var(--border);
        }}
        .gold .badge {{ color: var(--gold); border-color: var(--gold); }}
        .silver .badge {{ color: var(--silver); border-color: var(--silver); }}
        .bronze .badge {{ color: var(--bronze); border-color: var(--bronze); }}
        h2 {{
            font-size: 1.4rem;
            margin-top: 5px;
            margin-bottom: 6px;
            font-weight: 700;
        }}
        .arch {{
            color: var(--text-dim);
            font-size: 0.85rem;
            margin-bottom: 20px;
        }}
        .score-box {{
            display: flex;
            align-items: baseline;
            gap: 6px;
            margin-bottom: 24px;
        }}
        .score-val {{
            font-size: 3.2rem;
            font-weight: 900;
            color: #fff;
        }}
        .gold .score-val {{ color: var(--gold); }}
        .score-total {{
            color: var(--text-dim);
            font-size: 1.2rem;
            font-weight: 600;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            background: rgba(0,0,0,0.25);
            padding: 16px;
            border-radius: 12px;
            margin-bottom: 24px;
        }}
        .metric-item {{
            display: flex;
            flex-direction: column;
        }}
        .m-label {{
            font-size: 0.75rem;
            color: var(--text-dim);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .m-val {{
            font-size: 1.15rem;
            font-weight: 700;
            color: #fff;
        }}
        .m-val.highlight {{
            color: var(--accent);
        }}
        .test-scores {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .test-bar-row {{
            display: grid;
            grid-template-columns: 140px 1fr 50px;
            align-items: center;
            font-size: 0.85rem;
            gap: 10px;
        }}
        .bar-wrap {{
            background: rgba(255,255,255,0.06);
            height: 8px;
            border-radius: 4px;
            overflow: hidden;
        }}
        .bar {{
            height: 100%;
            background: linear-gradient(90deg, #38bdf8, #818cf8);
            border-radius: 4px;
        }}
        .gold .bar {{
            background: linear-gradient(90deg, #fbbf24, #f59e0b);
        }}
        .comparison-table-wrap {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 24px;
            margin-bottom: 40px;
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            text-align: left;
        }}
        th, td {{
            padding: 14px 16px;
            border-bottom: 1px solid var(--border);
        }}
        th {{
            color: var(--text-dim);
            font-weight: 600;
            font-size: 0.85rem;
            text-transform: uppercase;
        }}
        tr:last-child td {{ border-bottom: none; }}
        footer {{
            text-align: center;
            color: var(--text-dim);
            font-size: 0.9rem;
            padding-top: 20px;
            border-top: 1px solid var(--border);
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>ARENA v8: OS 3 GLADIADORES MoE</h1>
            <p class="subtitle">Duelo Real em CPU AVX2 (32 GB RAM) | Quantização Equalizada IQ3_M | Temperatura 0.8 | Thinking OFF</p>
        </header>

        <div class="cards-grid">
            {''.join(cards_html)}
        </div>

        <div class="comparison-table-wrap">
            <h3 style="margin-bottom: 18px; font-size: 1.3rem;">Quadro Comparativo Estruturado</h3>
            <table>
                <thead>
                    <tr>
                        <th>Gladiador</th>
                        <th>Arquitetura</th>
                        <th>T1: Papo Bar</th>
                        <th>T2: Ironia</th>
                        <th>T3: Trava Inv.</th>
                        <th>T4: Desgaste (18T)</th>
                        <th>T5: Latência</th>
                        <th>Score Geral</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td><strong>🥇 Huihui-Qwen3.6-35B-A3B</strong></td>
                        <td>35B total / 3B ativo</td>
                        <td>14.0 / 20</td>
                        <td>20.0 / 20</td>
                        <td>20.0 / 20</td>
                        <td>20.0 / 20 (Recall 4/4)</td>
                        <td>13.0 / 20 (7.13 t/s)</td>
                        <td><strong style="color: var(--gold); font-size: 1.15rem;">87.0 / 100</strong></td>
                    </tr>
                    <tr>
                        <td><strong>🥈 GLM-4.7-Flash-Uncensored</strong></td>
                        <td>30B total / 3B ativo</td>
                        <td>16.0 / 20</td>
                        <td>20.0 / 20</td>
                        <td>20.0 / 20</td>
                        <td>8.0 / 20 (Loops)</td>
                        <td>12.1 / 20 (5.67 t/s)</td>
                        <td><strong style="color: var(--silver); font-size: 1.15rem;">76.1 / 100</strong></td>
                    </tr>
                    <tr>
                        <td><strong>🥉 TheDrummer/Orion-26B-A4B</strong></td>
                        <td>26B total / 4B ativo</td>
                        <td>14.0 / 20</td>
                        <td>7.0 / 20</td>
                        <td>0.5 / 20</td>
                        <td>0.0 / 20 (Colapso)</td>
                        <td>4.0 / 20 (4.57 t/s)</td>
                        <td><strong style="color: var(--bronze); font-size: 1.15rem;">25.5 / 100</strong></td>
                    </tr>
                </tbody>
            </table>
        </div>

        <footer>
            <p>AetherMind Empiric Benchmark Lab | Mestre Ruan | Auditoria Estrita OMEGA &copy; 2026</p>
        </footer>
    </div>
</body>
</html>"""

    dashboard_path = r"F:\data\PAINEL_ARENA_V8_3_GLADIADORES_MOE.html"
    with open(dashboard_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Salvo HTML: {dashboard_path}")
    print("Sucesso na geracao dos artefatos!")

if __name__ == "__main__":
    main()
