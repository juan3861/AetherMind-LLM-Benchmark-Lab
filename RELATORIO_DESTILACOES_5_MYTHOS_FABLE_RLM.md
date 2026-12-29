# RELATÓRIO OFICIAL — DESTILAÇÕES MYTHOS & FABLE (BASELINE ZERO-SHOT VS. LAMBDA-RLM)

> **Protocolo de Validação:** 100% Determinístico (13 Áreas / 39 Testes + 10 Desafios Opus Hard com verificação AST & `pytest`) | CPU AVX2 Xeon E5-2697 v3 (`10T`, `-C 0x5555500`, `KV q8_0`, `ctx=4096`) | Zero-Shot (`temp=0.0`, `enable_thinking=False`) vs. **`Lambda-RLM` (`Omega-RLM v4.2`, `--reasoning-budget 768`, 3 turnos de auto-reparo formal)**
> **Provas Brutas:** [`proofs/proof_distill_5_lambda_rlm.json`](proofs/proof_distill_5_lambda_rlm.json) · [`proofs/proof_mythos_bench.json`](proofs/proof_mythos_bench.json) · **Painel HTML:** [`distill_5_mythos_fable_rlm.html`](distill_5_mythos_fable_rlm.html)

---

## 1. Placar Consolidado — Baseline Zero-Shot vs. `Lambda-RLM` (`PROVADO`)

| Rank | Modelo | Quantização | Tam (`GiB`) | 13 Áreas (`39`) | Opus Hard (`10`) | Pontos (`Base → RLM`) | `TG` Sonda | `RLM Wall` |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **🥇 1º** | **`Midas-FableAgent-8B`** | `i1-Q4_K_M` | `4.68` | `33 →` **`37/39`** | `4 →` **`5/10`** | `73 →` **`87 pts`** (`+14`) | **`7.80 t/s`** | `5.52 t/s` |
| **🥇 1º (empate pts)** | **`Qwythos 9B Claude-Mythos`** | `Q4_K_M` | `5.24` | `36 →` **`37/39`** | `2 →` **`5/10`** | `56 →` **`87 pts`** (`+31!`) | `5.83–7.00 t/s` | `5.25 t/s` |
| **🥉 3º (🏆 Vel./Peso)** | **`LFM2.5-2.6B-Fable5-Coding-Agent`** | `Q4_K_M` | `1.56` | `35 →` **`36/39`** | `2 →` **`3/10`** | `55 →` **`66 pts`** (`+11`) | **`24.78 t/s`** | **`17.70 t/s`** |
| **4º** | **`Mythos-Nano-Heretic 3B`** | `Q4_K_M` | `1.80` | `32 → 34/39` | `1 → 3/10` | `42 → 64 pts` (`+22`) | `19.11 t/s` | `14.56 t/s` |
| **5º** | **`Mythos-Nano 3B`** | `Q5_K_M` | `2.07` | `32 → 33/39` | `1 → 3/10` | `42 → 63 pts` (`+21`) | `15.81 t/s` | `13.23 t/s` |

---

## 2. Desafios Opus Hard Vencidos por Modelo (`10` Provas Formais)

| Modelo | Opus Zero-Shot (`Base`) | Opus Resgatados (`+Lambda-RLM`) | Total Opus |
| :--- | :--- | :--- | :---: |
| **`Midas-FableAgent-8B`** | `OPUS_04`, `OPUS_08`, `OPUS_09`, `OPUS_10` (`4`) | `OPUS_06` (`+1`) | **`5 / 10`** |
| **`Qwythos 9B Claude-Mythos`** | `OPUS_04`, `OPUS_08` (`2`) | `OPUS_03`, `OPUS_05`, `OPUS_10` (`+3`) | **`5 / 10`** |
| **`LFM2.5-2.6B-Fable5-Coding-Agent`** | `OPUS_03`, `OPUS_05` (`2`) | `OPUS_08` (`+1`) | **`3 / 10`** |
| **`Mythos-Nano-Heretic 3B`** | `OPUS_08` (`1`) | `OPUS_03`, `OPUS_05` (`+2`) | **`3 / 10`** |
| **`Mythos-Nano 3B`** | `OPUS_08` (`1`) | `OPUS_03`, `OPUS_05` (`+2`) | **`3 / 10`** |

---

## 3. Diagnóstico Técnico por Faixa

1. **Campeão 8B (`Midas-FableAgent-8B` — `87 pts @ 7.80 t/s`):** Único modelo do lote a acertar **`4/10` Opus de primeira** (incluindo `OPUS_09` árvore com negativos e `OPUS_10` solver DPLL SAT), mantendo **`7.80 t/s`** na CPU (acima da linha de fluidez de `7.0 t/s`).
2. **Maior Salto RLM (`Qwythos 9B Claude-Mythos` — `56 → 87 pts`, `+31 pts`):** Empatou na liderança final com **`37/39`** nas 13 áreas e **`5/10`** nos desafios Opus após o loop `Lambda-RLM` resgatar 3 algoritmos difíceis (`OPUS_03`, `05`, `10`). Em CPU pura (`5.83–7.00 t/s`) fica no limite da velocidade mínima.
3. **Melhor Custo-Benefício / Velocidade (`LFM2.5-2.6B-Fable5-Coding-Agent` — `66 pts @ 24.78 t/s`):** Com apenas **`1.56 GiB`** (`53.72 t/s` Prefill, `24.78 t/s` TG), superou os dois modelos `Mythos 3B` em inteligência (`36/39` nas 13 áreas e `66 pts` totais) rodando **`3.2×` mais rápido** que o `Midas 8B`.
4. **Família `Mythos-Nano 3B` (`63–64 pts @ 15.81–19.11 t/s`):** Em zero-shot empataram em **`42 pts`** (`32/39` + `1/10` Opus); com `Lambda-RLM`, subiram para `63–64 pts` (`3/10` Opus).

---

## 4. Candidatos Bloqueados na Origem (Não Executáveis)

- `11-47/Mythos5-AI.OF.THY.STATE-9B` e `WithinUsAI/Opus4.8-AI.Of.Thy.State-4B.gguf`: **`HTTP 401 Unauthorized`** (repositórios privados ou removidos no Hugging Face).
- `ozaa77/Qwen-3.5-4B-Uncensored-HauhauCS-Distill-Fable-Astra`: **0 arquivos GGUF** publicados (somente safetensors).
- `namanadep/Qwen2.5-7B-Manus-Distill`: único GGUF disponível em `F16` (`14.19 GiB`), excedendo o teto de espaço livre no volume de teste.
