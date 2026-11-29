# Relatório Empírico — AetherMind Omega Tier-1 Master Arena v3 (Hardware RX 580 MMVQ + Destilados Tier-1)

**Data de Consolidação:** 2026-11-27  
**Sistema Host Auditado:** Intel Xeon E5-2697 v3 (14 núcleos / 28 threads @ 2.60 GHz) + AMD Radeon RX 580 Series (8192 MiB VRAM Vulkan, Driver `31.0.21925.1001`)  
**Script Orquestrador:** `F:\rotor-llm\run_omega_tier1_master_arena_v3.py`  
**Prova Bruta JSON:** `F:\data\proof_omega_tier1_master_arena_v3.json`  
**Log de Execução:** `F:\data\omega_tier1_master_arena_v3.log`  

---

## 1. Resumo Executivo & Descoberta da Configuração Mestre v3 (Hardware)

Antes de testar os novos modelos destilados Tier-1, executamos uma bateria A/B controlada (`F:\AetherMind_LLM\bin\llama-server.exe`) comparando perfis de offload GPU Vulkan, kernels `GGML_VK_FORCE_MMVQ=1`, `--load-mode mmap`, afinação NUMA/CCD Xeon (`-t 8 -tb 10 -C 0x5555500 --poll 0 --prio -1`) e decodificação especulativa no RX 580 vs CPU.

### 1.1 Bancada A/B Empírica de Hardware (RX 580 + Xeon E5-2697 v3)

| Perfil Testado | Modelo | Boot | PP (t/s) | TG (t/s) | RAM Livre | Commit Livre | Jitter SO | Status / Veredito (`PROVADO`) |
|---|---|---|---|---|---|---|---|---|
| `A: GPU Baseline (-ngl 99 -t 8 -fa 1 KV f16)` | Qwen3-8B Q4_K_M | 45.24s | — | — | — | 7.21→5.16 GiB | — | **BOOT FAIL** |
| **`MMVQ: GPU -ngl 99 + GGML_VK_FORCE_MMVQ=1`** | **Qwen3-8B Q4_K_M** | **9.98s** | **81.53** | **18.66** | 13.65→8.83 GiB | 8.13→2.89 GiB | **0.5ms** | **CAMPEÃO MESTRE 8B (GPU Pura)** |
| `H1: GPU -ngl 99 KV f16 -t 8 -tb 10 0x5555500` | Qwen3-8B Q4_K_M | 9.96s | 80.37 | 18.67 | 13.23→8.17 GiB | 7.39→1.71 GiB | 0.3ms | Empate técnico em TG; maior pressão de Commit que MMVQ |
| `H2: GPU -ngl 99 KV q8_0 + ngram-mod` | Qwen3-8B Q4_K_M | 10.33s | 80.22 | 16.68 | 13.25→8.31 GiB | 7.33→1.92 GiB | 0.1ms | `-2.0 t/s` por overhead de `KV q8_0` + ngram |
| `B: GPU + SpecDraft 0.6B GPU (-ngl 99 -ngld 99)` | Qwen3-8B Q4_K_M | 20.76s | 78.38 | 13.48 | 12.49→7.21 GiB | 6.51→1.38 GiB | 0.2ms | **Regressão na GPU** (`13.48` vs `18.66 t/s`) |
| `HETERO: Target=GPU(-ngl 99) + Draft0.6B=CPU(-td 6)` | Qwen3-8B Q4_K_M | 12.47s | 64.35 | 12.12 | 14.10→7.92 GiB | 8.69→2.15 GiB | 0.4ms | Regressão vs GPU pura (`12.12` vs `18.66 t/s`) |
| `H3: Hybrid -ngl 24 KV f16 -t 8 -tb 10 0x5555500` | Qwen3-8B Q4_K_M | 8.39s | 46.29 | 9.93 | 13.27→8.19 GiB | 7.23→3.12 GiB | 0.1ms | Fallback híbrido seguro quando VRAM aperta |
| **`H4: GPU -ngl 99 KV f16 + ngram-mod`** | **Qwen3-1.7B Q4_K_M** | **17.14s** | **210.89** | **33.38** | 13.41→11.93 GiB | 8.09→6.27 GiB | **0.5ms** | **CAMPEÃO MESTRE 1.7B** |
| Env negativas RX 580 (`DISABLE_HOST_VISIBLE_VIDMEM=1` / `ENABLE_MEMORY_PRIORITY=1`) | Qwen3-8B Q4_K_M | ~5s | — | — | — | — | — | **FALHA** (`failed to load model` em RX 580 WDDM) |

**Conclusões Críticas de Hardware (`PROVADO`):**
1. A **Configuração Mestre v3** para modelos densos compatíveis (`Qwen3` padrão) com `GGML_VK_FORCE_MMVQ=1` + `--load-mode mmap` + `-t 8 -tb 10 -C 0x5555500 --poll 0 --prio -1` atingiu **18.66 t/s TG / 81.53 t/s PP** em 8B Q4_K_M (dobrando a geração e quadruplicando o prompt processing frente a `9.45 t/s / 20.70 t/s` em CPU Speculative Draft da v2.2) e **33.38 t/s TG / 210.89 t/s PP** no 1.7B, mantendo **Jitter SO ≤ 0.5 ms**.
2. **Incompatibilidade Arquitetural RX 580 Vulkan com `Qwen3.5` (DeltaNet) e `Gemma4-12B-v2`:** Em todos os testes de boot da Arena v3, modelos baseados na arquitetura **Qwen3.5 (DeltaNet)** e **Gemma4-12B-v2** falharam no backend Vulkan da RX 580 tanto em Full GPU (`-ngl 99`) quanto Híbrido (`-ngl 24`), entrando automaticamente em fallback estável de **CPU 10 cores (`0x5555500`) + mmap + KV `q8_0`** sem nenhum travamento de SO.

---

## 2. Resultados Completos — Omega Tier-1 Master Arena v3 (8 Contenders)

Equação Canônica: `Pontos = Final_13_Areas (máx 39) + Final_Opus * 10 (máx 100) = máx 139 pts`. Threshold mínimo de velocidade para bateria completa: `>= 6.0 t/s`.

| # | Modelo | Quant | Tam (GiB) | 13 Áreas (Base→RLM) | Opus (Base→RLM) | Pts | TG (t/s) | PP (t/s) | Perfil Utilizado | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| **1** | **OmniCoder-Qwen3.5-9B-Claude-4.6-Opus-v2** | `Q4_K_M` | 5.24 | `34 → 37/39` | **`5 → 5/10`** | **87** | **7.02** | **19.82** | `CPU 10c mmap Cauteloso` | **COMPLETED (#1 9B Geral)** |
| **2** | **Qwen3.5-9B-Fable-5-Distill** | `IQ4_NL` | 5.07 | **`34 → 38/39`** | `3 → 3/10` | **68** | **6.21** | **12.79** | `CPU 10c mmap Cauteloso` | **COMPLETED (Empata Teto 38/39)** |
| **3** | **DeepSeek-V4-Pro-Qwen3.5-9B-MTP** | `IQ4_XS` | 4.99 | `32 → 37/39` | `3 → 3/10` | **67** | **6.03** | **19.44** | `CPU 10c mmap Cauteloso` | **COMPLETED** |
| **4** | **DeepSeek-V4-Pro-Qwen3.5-4B-MTP** | `Q5_K_M` | 2.94 | `33 → 37/39` | `2 → 2/10` | **57** | **8.76** | **30.50** | `CPU 10c mmap + Draft0.8B/ngram` | **COMPLETED** |
| **5** | **Qwen3.5-4B-Claude-4.6-Opus-v3 [i1-IQ4_NL]** | `IQ4_NL` | 2.43 | `32 → 36/39` | `1 → 2/10` | **56** | **6.89** | **14.95** | `MODO LEVE CPU mmap (-t 4 0x5500)` | **COMPLETED** |
| 6 | **Qwen3.5-4B-Claude-4.6-Opus-v2** | `Q5_K_M` | 2.86 | — | — | — | 5.91 | 30.47 | `CPU 10c mmap + Draft0.8B/ngram` | `SKIPPED_SLOW_UNDER_6_TPS` |
| 7 | **Gemma4-12B-Agentic-Fable5-Composer25-v2-3.5x-tau2** | `IQ3_M` | 5.34 | — | — | — | ~2.64–2.67 (log) | — | `CPU 10c mmap Cauteloso` | `SUSPENDED_OR_BOOT_FAILED` |
| 8 | **GLM-4.7-Flash-REAP-23B-A3B** | `UD-IQ3_XXS` | ~9.35 | — | — | — | — | — | — | `INSUFFICIENT_DISK` |

---

## 3. Destaques Técnicos e Comparativo com os Campeões do Mestre Ruan

1. **Superação Histórica na Camada 9B (`OmniCoder-Qwen3.5-9B-Claude-4.6-Opus-v2 [Q4_K_M]` = `87 pts` @ `7.02 t/s`):**
   - Superou **todos** os modelos 9B previamente catalogados do Mestre Ruan (`Ornith-1.5-9B`: `80 pts`, `MiMo-V2.6-9B`: `78 pts`, `Qwen3.5-9B-Pure`: `72 pts`).
   - Acertou **5 de 10** desafios Opus **Zero-Shot no Baseline** (`OPUS_04_maior_retangulo_matriz_binaria`, `OPUS_05_bitmask_dp_tsp_aberto`, `OPUS_06_mediana_dois_arrays_ordenados`, `OPUS_08_trapping_rain_water`, `OPUS_09_arvore_caminho_maximo_negativos`), igualando `Qwen3-8B [Omega-Spec-Draft0.6B]` (`87 pts`) no ranking unificado, e errando apenas 2 questões em `03_matematica_provas` (`1/3`) nas 13 Áreas.
2. **Empate no Teto Histórico de Amplitude 13 Áreas (`Qwen3.5-9B-Fable-5-Distill [IQ4_NL]` = `38/39`):**
   - Igualou a maior pontuação de amplitude já observada em todo o laboratório (`38/39`), fechando 12 áreas em `3/3` e deixando apenas 1 questão em `03_matematica_provas` (`2/3`), totalizando `68 pts @ 6.21 t/s`.
   - Auditoria histórica confirmou em todos os **211 modelos unificados** que nenhum modelo atingiu `39/39` até hoje; o teto empírico permanece `38/39`.
3. **Top 10 Unificado Atualizado (211 Modelos Auditados):**
   - `#1` `yuxinlu1-Gemma4-12B-Agentic-Fable5-Composer25 [Q4_K_M]` — **98 pts** (`13A=24→38`, `Opus=3→6`, `TG=4.46 t/s`)
   - `#2` `gpt-oss-20b-antidoom [IQ4_XS]` — **97 pts** (`13A=36→37`, `Opus=2→6`, `TG=10.09 t/s`)
   - `#3` `Qwen3-30B-A3B-YOYO-V2-Claude-4.6-Opus-High-INSTRUCT [IQ3_M]` — **97 pts** (`13A=37→37`, `Opus=6→6`, `TG=8.72 t/s`)
   - `#4` `Qwen3-30B-A3B-Thinking-2507-Claude-4.5-Sonnet-High-Reasoning-Distill-q4_k_m [Q4_K_M]` — **90 pts** (`13A=16→30`, `Opus=3→6`, `TG=3.65 t/s`)
   - `#5` `Parable-Qwen3-4B-Claude-Fable-5 [Q4_K_M]` — **88 pts** (`13A=31→38`, `Opus=0→5`, `TG=13.80 t/s`)
   - `#6` `K2-Horizon-7B [Q5_K_M]` — **88 pts** (`13A=36→38`, `Opus=3→5`, `TG=10.45 t/s`)
   - `#7` `Qwen3-8B [Omega-Spec-Draft0.6B] [Q4_K_M]` — **87 pts** (`13A=35→37`, `Opus=4→5`, `TG=9.45 t/s`)
   - **`#8` `OmniCoder-Qwen3.5-9B-Claude-4.6-Opus-v2 [Q4_K_M]` — `87 pts` (`13A=34→37`, `Opus=5→5`, `TG=7.02 t/s`)** *(NOVO)*
   - `#9` `Qwen3-Coder-30B-A3B-Instruct [Q3_K_M]` — **86 pts** (`13A=36→36`, `Opus=5→5`, `TG=15.09 t/s`)
   - `#10` `gpt-oss-20b-gpt-5-codex-distill [Q8_0]` — **83 pts** (`13A=30→33`, `Opus=3→5`, `TG=11.68 t/s`)

---

## 4. Incidentes Operacionais, Blindagem do SO e Próximas Oportunidades

- **Proteção do SO (0 Travamentos):** Mesmo sob boots GPU pesados e pressão pontual de Commit no primeiro teste (`Qwen3.5-4B-Opus-v3`), o Governador interrompeu o boot pesado e recuperou com `MODO LEVE CPU mmap` com zero travamentos do Windows.
- **Incidente `GLM-4.7-Flash-REAP-23B-A3B` & Saneamento de Disco `F:\`:** O download de `_battery_active.part` (`9.35 GiB`) direcionado ao staging em `I:\AetherMind_Contenders` preencheu o cache VFS local do AetherDrive (`F:\AetherDriveCache\gdrive_01\vfs\...`) até zerar `F:\` (`0.00 GB` livres às 21:03), travando o download. Desmontamos apenas `gdrive_01` (`I:`), encerramos os resquícios do processo e removemos `_battery_active.part` do cache VFS e do drive, remontando `I:` em modo `ONLINE (16x TURBO)` e restaurando **7.82 GiB (8.40 GB) livres** em `F:\`. *Nota técnica:* como `I:\` usa `--cache-dir F:\AetherDriveCache\gdrive_01`, arquivos `>7 GB` em `I:\` consomem disco em `F:\`.
- **Oportunidades para Phase 4 (#1 Geral > 98 pts):** Destilações em arquitetura **Qwen3 puro** (ex.: `Qwen3-14B-Claude-4.5-Opus-High-Reasoning-Distill` em `q3_k_s` / híbrido RX 580) e `gemma4-v2-Q4_K_M.gguf` (já presente em `I:\AetherMind_Contenders\`), usando staging em unidade com espaço físico livre (`C:\`, `38.01 GB` livres).
