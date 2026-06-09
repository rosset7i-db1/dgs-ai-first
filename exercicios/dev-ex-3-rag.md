# Dev — Exercício 1.3: Pipeline de RAG com Ferramentas Open-Source

**Papel:** Desenvolvedor
**Ferramentas:** GitHub Copilot / Claude (autoria do código) + Claude (geração das respostas)
**Data:** 05/06/2026

> **Resumo:** construí uma POC funcional de RAG (código em `projetinho/`) que ingere os
> 5 documentos da NovaTech, faz chunking por seção, gera embeddings locais, armazena no
> ChromaDB e recupera chunks por similaridade. Rodei **de verdade** 7 perguntas do mapa de
> cobertura do Anexo B. O resultado mais valioso não foi um pipeline perfeito — foi um
> pipeline que **falha de formas reais e diagnosticáveis**, provando o ponto central:
> **RAG é um problema de engenharia de dados, não uma chamada de API.**

---

## 1. Arquitetura da POC

Stack 100% gratuita/open-source (rodou em Python 3.12 local, Windows):

```
documentos .md (Anexo A)
      │  ingest()        chunking por seção + metadados
      ▼
  embeddings  ──►  ChromaDB (vector store local, métrica cosseno)
                        │  search(pergunta)  top-k por similaridade
                        ▼
                 chunks recuperados
                        │  build_prompt()  system prompt + chunks + pergunta
                        ▼
                 prompt pronto ──►  Claude (geração manual)
```

| Etapa | Função | O que faz |
|---|---|---|
| Ingestão | `ingest()` | Lê os 5 `.md`, faz chunking por seção, gera embeddings (sentence-transformers), grava no ChromaDB com metadados (doc_id, versão, vigência, tipo de fonte, seção). |
| Busca | `search(q, top_k, where)` | Embedding da pergunta → top-k chunks por similaridade de cosseno, com score. `where` permite filtro de metadado (usado nas correções). |
| Montagem | `build_prompt(q, chunks)` | Monta system prompt + CONTEXTO (chunks, cada um com fonte/vigência/score) + pergunta. |

**Embeddings:** `paraphrase-multilingual-MiniLM-L12-v2` (após a 1ª iteração — ver §4).
**Resultado da ingestão:** **32 chunks** de 5 documentos:

| Documento | Chunks |
|---|---|
| POL-001 | 7 |
| PROC-042 (v1) | 5 |
| PROC-042-v2 | 6 |
| SLA-2024 | 5 |
| FAQ-Atendimento | 9 |

---

## 2. Estratégia de chunking (justificada)

**Decisão: chunking POR SEÇÃO (cabeçalho markdown `##`/`###`), não por tamanho fixo.**

| Critério | Justificativa |
|---|---|
| **Tipo de pergunta** | As perguntas do atendente são factuais e pontuais ("qual o prazo?", "qual o multiplicador do Sul?"). A resposta mora quase sempre em **uma seção autocontida** (ex.: POL-001 §3.2 "Exceções"). Chunk = seção mantém a resposta inteira junta. |
| **Por que não tamanho fixo (ex.: 512 tokens)** | Corte fixo partiria a regra de exceção do POL-001 ao meio (separaria "carga perigosa" de "NÃO é elegível"), ou quebraria uma tabela de frete entre cabeçalho e valores. |
| **Breadcrumb embutido** | Cada chunk começa com `Documento: X — Título / Seção: Y` para ser semanticamente autossuficiente (resolve o problema do chunk órfão). |
| **Metadados** | doc_id, **versão**, **vigência**, tipo de fonte (normativo/contratual/**informal**), seção — habilitam citação e, principalmente, a **resolução de contradição por filtro** (ver §6). |
| **FAQ** | Cada item (`### Item N`) vira um chunk — granularidade natural do documento. |

---

## 3. Etapa de geração — prompt montado + resposta + avaliação (tarefa 3)

Exemplo real: prompt montado pelo pipeline para **"Quanto custa o frete para 600kg para Manaus?"** (saída de `run_tests.py --prompt 5`, resumida):

```
[system prompt com os 7 guardrails...]
=== CONTEXTO (trechos recuperados) ===
[PROC-042 §2 Fórmula | normativo (coexiste-antiga) | sim=0.458]      Fator de peso 1.0/1.2/1.5
[PROC-042-v2 §2 Fórmula | normativo (coexiste-revisada) | sim=0.450] Fator de peso 1.0/1.15/1.4
[PROC-042 §4 Condições | coexiste-antiga | sim=0.407]
[PROC-042-v2 §4 Condições | coexiste-revisada | sim=0.386]
=== PERGUNTA === Quanto custa o frete para 600kg para Manaus?
```

**Resposta do Claude (geração manual, colando o prompt acima):**
> "Para uma carga de 600kg trata-se de **frete especial** (acima de 500kg), calculado por *Valor base × Multiplicador regional × Fator de peso* (fator 1.0 para 500–1.000kg). Porém **não consigo informar o custo nem o multiplicador da região Norte (Manaus)**, porque o trecho com a tabela de multiplicadores regionais não está entre os recuperados, e o valor base também não consta. Recomendo confirmar a tabela vigente e o valor base, ou escalar ao supervisor.
> Fonte: PROC-042-v2, seção 2."

**Avaliação da resposta:**
- ✅ Respeitou guardrails: **não inventou** o multiplicador 1.8 nem um valor em R$.
- ✅ Identificou que é frete especial e citou fonte.
- ⚠️ **Mas a resposta é inútil para o atendente** — e a culpa **não é do LLM, é do retrieval**: o chunk que contém "Norte = 1.8" (**§2.1, multiplicadores**) **não foi recuperado** no top-4. O pipeline trouxe a *fórmula* (§2) e as *condições* (§4), das duas versões, mas não a *tabela de multiplicadores*.
- ❌ Pior: trouxe **as duas versões com fatores de peso diferentes** (v1: 1.2/1.5; v2: 1.15/1.4) no mesmo contexto → se a pergunta envolvesse o fator de peso, o LLM poderia misturar versões. **Armadilha #1 do Anexo B materializada.**

Esse caso é didático: um system prompt bom (do Ex 1.2) evitou a alucinação, mas **nenhum prompt conserta um retrieval que não trouxe o trecho certo**.

---

## 4. Testes de retrieval vs gabarito (tarefa 2) — e a 1ª correção

Rodei as 7 perguntas em duas configurações de embeddings. Critério de HIT: o chunk esperado pelo mapa de cobertura do Anexo B apareceu no top-4.

### 4.1 Antes — `all-MiniLM-L6-v2` (modelo treinado em inglês): **2/6 HITs**

| # | Pergunta | Esperado (Anexo B) | Resultado |
|---|---|---|---|
| 1 | Prazo de devolução? | POL-001 §3.1 | ❌ MISS (veio §3.5, §3.3) |
| 2 | Devolver carga perigosa? | POL-001 §3.2 | ❌ MISS (3× FAQ no topo) |
| 3 | SLA do Gold? | SLA-2024 §2 | ❌ MISS (veio §5, §4, §1) |
| 4 | SLA do Platinum? | SLA-2024 §1 | ✅ HIT (mas FAQ-15 em #1) |
| 5 | Frete 600kg Manaus? | PROC-042-v2 §2 | ❌ MISS (v1 acima da v2) |
| 7 | Multiplicador Sudeste? | PROC-042-v2 §2.1 | ✅ HIT (mas v1 em #1) |

### 4.2 Depois — `paraphrase-multilingual-MiniLM-L12-v2` (multilíngue): **4/6 HITs**

| # | Pergunta | Resultado | Δ |
|---|---|---|---|
| 1 | Prazo de devolução? | ✅ **HIT** (POL-001 §3.1 em #1, sim=0.647) | ⬆️ |
| 2 | Devolver carga perigosa? | ❌ MISS (FAQ ainda domina) | = |
| 3 | SLA do Gold? | ❌ MISS (§1 em #1, tabela §2 fora) | = |
| 4 | SLA do Platinum? | ✅ HIT (§1 presente) | = |
| 5 | Frete 600kg Manaus? | ✅ **HIT** (v2 §2 em #2) | ⬆️ |
| 7 | Multiplicador Sudeste? | ✅ **HIT** (v2 §2.1 em #1, sim=0.567) | ⬆️ |
| 6 | Frete 300kg Salvador? | N/A — sem cobertura (<500kg); retornou chunks de frete com sim ~0.46 | — |

> **Correção A (implementada e medida): trocar o modelo de embeddings por um multilíngue elevou o retrieval de 2/6 → 4/6.** Esse foi o maior achado: a POC ingênua usava um modelo inglês, e em português a similaridade semântica era tão ruim que o FAQ conversacional e versões erradas rankeavam acima dos documentos normativos. **Lição:** a escolha do modelo de embedding é uma decisão de arquitetura tão crítica quanto a do LLM.

---

## 5. Problemas identificados (tarefa 4)

Mais de 2, todos reais e observados na execução:

| # | Problema | Evidência | Gravidade |
|---|---|---|---|
| **P1** | **Modelo de embedding inadequado ao idioma** | 2/6 HITs com modelo inglês | Alta (já corrigido — Correção A) |
| **P2** | **FAQ informal domina perguntas críticas** | Q2 "carga perigosa": top-3 são FAQ (não validado); POL-001 §3.2 ficou fora | Alta — usa fonte não confiável com confiança |
| **P3** | **Contradição PROC-042 v1 vs v2** | Q5/Q7: a versão **antiga** rankeou junto/acima da v2; Q5 trouxe as duas fórmulas no mesmo contexto | Alta — risco de misturar multiplicadores |
| **P4** | **Chunk que carrega a resposta numérica não é recuperado** | Q5: trouxe §2 (fórmula) mas não §2.1 (multiplicador Norte=1.8) | Média — resposta fica incompleta |
| **P5** | **Pergunta sem cobertura ainda retorna chunks** | Q6 "300kg" (<500kg, não documentado) retornou chunks de frete com sim ~0.46 | Média — risco de responder o que não existe |
| **P6** | **Tabela SLA (§2) não recuperada para "SLA do Gold"** | Q3: veio §1/§4/§5; a tabela §2 (onde está 2h/24h) ficou fora do top-4 | Média |

---

## 6. Correções propostas — e demonstradas com números (`demo_correcoes.py`)

### Correção A — modelo de embeddings multilíngue ✅ *implementada*
2/6 → 4/6 HITs (§4). Já é o default do pipeline.

### Correção B — filtro de vigência (resolve contradição P3) ✅ *implementada*
Excluir a versão antiga (`vigencia != "coexiste-antiga"`) no retrieval. Resultado real:

```
Q5 "frete 600kg Manaus"   ANTES: #1 PROC-042 (v1) | #2 PROC-042-v2
                          DEPOIS: #1..#3 só PROC-042-v2  (contradição eliminada)
Q7 "multiplicador Sudeste" DEPOIS: topo limpo de PROC-042-v2 (1.1), sem a v1 (1.0)
```
> Idealmente o versionamento é resolvido **na ingestão** (não indexar a v1, ou marcá-la obsoleta) — exatamente o que argumentei no Ex 1.1: contradição é problema de **dado/governança**, não de modelo.

### Correção C — filtro de tipo de fonte para perguntas críticas (resolve P2) ✅ *implementada*
Excluir FAQ informal (`tipo_fonte != "informal"`) em consultas críticas. Resultado real:

```
Q2 "devolver carga perigosa"  ANTES: top-3 = FAQ (não validado)
                              DEPOIS: POL-001 §3.2 sobe ao top-4; topo só normativo
```
> O FAQ não deve ser excluído sempre (tem conhecimento útil), mas **não pode ser fonte única** para informação crítica. Política sugerida: FAQ entra como apoio, nunca como única citação de uma resposta normativa.

### Correção D — limiar de confiança (resolve P5) ✅ *implementada (com ressalva)*
Se a melhor similaridade < limiar → "não encontrei / escalar". Resultado real:

```
Q6 "frete 300kg Salvador" (sem cobertura)  melhor sim=0.457  -> NÃO ENCONTREI ✅
Q1 "prazo de devolução"   (com cobertura)  melhor sim=0.647  -> RESPONDER     ✅
```
> **Ressalva honesta:** Q5 (com cobertura) teve melhor sim=0.458, quase igual ao Q6 (sem cobertura, 0.457). Um limiar fixo de 0.50 rejeitaria os dois. **Conclusão:** o limiar precisa de **calibração empírica** e valores absolutos de cosseno **não são comparáveis** entre modelos. Sozinho ele é frágil — combinar com P4/P6.

### Correções adicionais propostas (não implementadas nesta POC)
- **P4/P6 — recuperação da tabela/multiplicador:** aumentar `top_k`, aplicar **re-ranking** (cross-encoder) e/ou **busca híbrida** (palavra-chave + semântica) — embeddings puros são fracos para tabelas numéricas e nomes próprios ("Norte", "Gold"). Alternativa: enriquecer o chunk da tabela com sinônimos/linhas em prosa ("Multiplicador da região Norte: 1.8").
- **Avaliação contínua:** o `run_tests.py` já é um arnês de regressão — rodar a cada mudança de prompt/modelo/documento.

---

## 7. Conclusão

- ✅ **Pipeline funcional**: ingere, busca, monta prompt e responde via Claude.
- 🔑 **RAG é engenharia de dados:** as falhas vieram de **embedding errado, governança de versão, fonte não confiável e chunk não recuperado** — não do LLM. O modelo de geração se comportou bem (não alucinou) justamente porque o system prompt do Ex 1.2 segurou; mas isso só evita inventar — **não cria** a informação que o retrieval deixou de trazer.
- 📈 Iteração com evidência: 2/6 → 4/6 (Correção A) + contradição eliminada (B) + fonte crítica saneada (C) + recusa correta para pergunta sem cobertura (D).

---

## 8. Evidência de uso de IA (Copilot / Claude)

- **Autoria do código:** os scripts em `projetinho/` foram escritos com assistência de IA (Copilot/Claude) — parsing markdown, integração ChromaDB, `query` com métrica de cosseno e o laço de avaliação contra o gabarito. Revisei e corrigi manualmente (ex.: o **bug de ID duplicado**: o número da seção estava sendo extraído do prefixo do breadcrumb — "3" de "3. Regras" — em vez da folha "3.1"; corrigido em `chunk_markdown`).
- **Geração das respostas:** feita no Claude (chat), colando o prompt de `build_prompt()` — abordagem pedida pelo exercício (sem API paga).
- **Reprodutível:** ver `projetinho/README.md` para rodar tudo (incluindo trocar o modelo de embeddings via `RAG_EMBED_MODEL`).
