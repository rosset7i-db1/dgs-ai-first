# Dev — Exercício 1.1: Análise de Viabilidade Técnica do Assistente de RAG da NovaTech

**Papel:** Desenvolvedor
**Ferramenta:** Claude (chat)
**Solicitado por:** Tech Lead
**Data:** 05/06/2026

> Este documento tem duas partes:
> - **Parte A — Análise técnica final** (versão consolidada, já incorporando a revisão).
> - **Parte B — Histórico de iteração com o Claude** (versão inicial → crítica "devil's advocate" → o que mudou). O exercício exige evidência de refino, não aceitação acrítica do primeiro output.

---

# PARTE A — Análise Técnica

## 0. Resumo executivo (TL;DR para o Tech Lead)

O projeto é **tecnicamente viável**, mas a viabilidade está concentrada no **pipeline de dados (extração + chunking + curadoria)**, não no modelo. Os três maiores riscos técnicos, em ordem:

1. **Extração de conteúdo heterogêneo** — tabelas de frete com 15+ colunas, PDFs escaneados (OCR) e planilhas com fórmulas degradam a qualidade muito antes do LLM entrar em cena. "Lixo entra, lixo sai" (*garbage in, garbage out*).
2. **Documentos contraditórios** (PROC-042 vs PROC-042-v2) — sem metadado de vigência no pipeline, o retriever pode trazer chunks das duas versões e o LLM mistura multiplicadores antigos e novos sem o atendente perceber.
3. **Gerenciamento de contexto** — a janela do modelo é um recurso **limitado e disputado**; "encher de chunks" piora a resposta por *lost in the middle* e *context rot*, não melhora.

A estimativa da base é de **~6,5 milhões de tokens** (faixa de 5M a 12M dependendo da densidade real dos PDFs — ver §2). Isso é **grande demais para caber no contexto** de qualquer modelo de uma vez — o que confirma que RAG (recuperar só o relevante) é a abordagem correta, e que a qualidade do *retrieval* é o gargalo.

---

## 1. Desafios por tipo de fonte

Para cada tipo de conteúdo: o desafio para o pipeline, o impacto na qualidade da resposta e a estratégia de tratamento.

### 1.1 PDFs com tabelas complexas (tabelas de frete com 15+ colunas)

| Aspecto | Detalhe |
|---|---|
| **Desafio** | Extratores de PDF (PyPDF, pdfminer) leem texto por fluxo e **destroem a estrutura tabular**: linhas e colunas viram texto corrido. Uma célula "Norte 1.8" pode acabar separada do cabeçalho "Multiplicador". Chunking ingênuo (por nº de caracteres) corta a tabela no meio. |
| **Impacto na resposta** | O LLM recebe um chunk onde "1.8" não está mais associado a "Norte". Resultado: ou alucina a associação, ou erra o multiplicador. Em logística, errar um multiplicador de frete é erro de faturamento — alto custo. |
| **Estratégia** | (a) Extrator com reconhecimento de layout (Azure Document Intelligence / `unstructured` / `pdfplumber` com extração de tabela); (b) **converter cada tabela em Markdown ou em pares chave-valor** ("Região Norte → multiplicador 1.8") antes de gerar o embedding; (c) **chunk = tabela inteira** (nunca quebrar uma tabela), com o título da seção replicado no topo do chunk. |

### 1.2 PDFs escaneados (OCR necessário, ~15% da base)

| Aspecto | Detalhe |
|---|---|
| **Desafio** | Não há camada de texto — é imagem. Precisa de OCR (Azure Document Intelligence Read, Tesseract). OCR introduz **erros de caractere** ("l" ↔ "1", "O" ↔ "0", "S" ↔ "5") — perigosíssimo em valores numéricos de frete e SLA. |
| **Impacto na resposta** | "2h" vira "Zh", "1.8" vira "l.8". O embedding fica ruidoso e o chunk recuperado pode conter um valor errado que o LLM repassa com confiança. |
| **Estratégia** | (a) OCR de qualidade com score de confiança por trecho; (b) **flag de "fonte OCR"** no metadado do chunk para rastreabilidade e priorização de revisão humana; (c) regra de negócio: documentos OCR com baixa confiança **não entram no índice de produção** até revisão; (d) idealmente, re-digitar os poucos documentos críticos escaneados em vez de confiar no OCR. |

### 1.3 Wiki Confluence (links internos + macros customizadas)

| Aspecto | Detalhe |
|---|---|
| **Desafio** | Páginas referenciam outras por link ("ver procedimento X"). Macros customizadas (status, include, tabelas dinâmicas) não viram texto limpo na exportação. Um chunk isolado pode ser ininteligível sem a página linkada. |
| **Impacto na resposta** | Perda de contexto: o chunk diz "siga o procedimento padrão" mas o procedimento estava em outra página não recuperada → resposta incompleta. Macros não renderizadas viram ruído (`{include:...}`). |
| **Estratégia** | (a) Exportar via API do Confluence (storage format) e **resolver/expandir macros** na ingestão; (b) **enriquecer o chunk com o título da página + breadcrumb hierárquico** para preservar contexto; (c) capturar links como metadado e, opcionalmente, fazer *retrieval* expansivo (trazer a página linkada quando citada). |

### 1.4 Planilhas com fórmulas interdependentes (~50 XLSX)

| Aspecto | Detalhe |
|---|---|
| **Desafio** | O **valor exibido** é resultado de fórmula (`=BASE*MULT`). Extração de texto pega ou a fórmula (`=B2*C2`, sem sentido semântico) ou o valor cacheado (que pode estar desatualizado). Planilhas têm pouca "prosa" — embeddings de texto têm dificuldade com grades numéricas. |
| **Impacto na resposta** | RAG por similaridade semântica é **fraco para dados tabulares/numéricos**. Perguntar "qual o valor base do frete para o Sul em março?" é essencialmente uma *query de lookup*, não de busca semântica. |
| **Estratégia** | (a) **Não tratar planilhas de tarifa como texto para embedding** — extrair para linhas estruturadas (CSV/JSON) e servir via lookup determinístico / *function calling*, não via similaridade; (b) se forçar no RAG, transformar cada linha relevante em frase ("Tarifa base região Sul, março/2024: R$ X"); (c) marcar a vigência (mês/ano) no metadado — tabela mensal exige versionamento temporal. |

> **Padrão transversal:** o conteúdo da NovaTech é majoritariamente **estruturado e numérico** (tabelas, SLAs, multiplicadores). RAG semântico puro é melhor para texto em prosa (POL-001, FAQ). Para os números, vale considerar uma camada **híbrida** (busca por palavra-chave/lookup + semântica). Isso é uma decisão de arquitetura que levo ao Tech Lead.

---

## 2. Estimativa do tamanho da base (em tokens)

Regra prática adotada: **~0,75 palavra por token** → `tokens ≈ palavras ÷ 0,75`.

| Fonte | Qtde | Densidade assumida | Palavras | Tokens (÷0,75) |
|---|---|---|---|---|
| PDFs SharePoint | 800 docs | 10 pág. × ~500 palavras/pág. = 5.000 palavras/doc | 4.000.000 | **~5,33 M** |
| Wiki Confluence | 400 págs | ~1.500 palavras/pág. | 600.000 | **~0,80 M** |
| Planilhas | 50 XLSX | ~5.000 "palavras"/planilha (estimativa grosseira) | 250.000 | **~0,33 M** |
| **Total** | | | **4.850.000** | **≈ 6,5 M tokens** |

**Faixa de incerteza (importante):** o número é **dominado pela densidade dos PDFs**. A 500 palavras/página → ~5,3M; a 750 palavras/página (páginas densas, tabelas) → ~8M; com OCR ruidoso e tabelas expandidas em Markdown, o índice efetivo pode chegar a **10–12M tokens**. Portanto trato **~6,5M como estimativa central e ~12M como teto de planejamento**.

**Conclusão da estimativa:** mesmo no piso (5M), a base é **~40× maior que a janela de 128K** do GPT-4o. Não há "colar tudo no prompt". Isso **confirma a necessidade de RAG** e mostra que o problema central é *selecionar* os ~poucos milhares de tokens certos por pergunta.

---

## 3. Análise de orçamento de contexto

Premissas: GPT-4o, janela de **128.000 tokens**; system prompt + instruções ≈ **2.000 tokens**; chunks de **~500 tokens**.

### 3.1 Cálculo "ingênuo" (quanto cabe)

```
Espaço bruto p/ chunks = 128.000 − 2.000 (system) = 126.000 tokens
Nº teórico de chunks   = 126.000 ÷ 500 ≈ 252 chunks
```

Mas esse número é **enganoso**, porque ignora três coisas:

1. **Reserva para a saída.** Precisamos deixar espaço para a resposta (ex.: 1.000–2.000 tokens). Janela é compartilhada entre entrada e saída.
2. **Histórico de conversa.** No bot do Teams a sessão acumula perguntas anteriores — isso cresce e consome orçamento a cada turno.
3. **Metadados do cliente + a própria pergunta** (tier, contrato, etc.).

### 3.2 Orçamento realista por query

| Parte do contexto | Estático/Dinâmico | Tokens estimados |
|---|---|---|
| System prompt + guardrails | Estático | ~2.000 |
| Metadados do cliente (tier, contrato) | Dinâmico | ~150 |
| Histórico da conversa (até N turnos) | Dinâmico, **crescente** | ~1.500 (cresce) |
| Pergunta do atendente | Dinâmico | ~100 |
| Reserva para a resposta | — | ~1.500 |
| **Sobra para chunks recuperados** | Dinâmico | **~120.000** |

Cabem teoricamente ~240 chunks de 500 tokens — **mas não devemos usar nem perto disso.**

### 3.3 Por que "mais chunks ≠ melhor" (o ponto central)

Janela grande é **capacidade**, não **qualidade**. Três efeitos limitam o número *útil* de chunks:

- **Orçamento de atenção:** o modelo distribui atenção finita por todo o contexto. Encher de chunks irrelevantes **dilui** os relevantes (mais ruído competindo com sinal).
- **Lost in the middle:** informação no **meio** de contextos longos é processada pior que no início e no fim. Se eu jogo 50 chunks e o certo é o 27º, o modelo tende a "esquecê-lo".
- **Custo e latência:** 240 chunks × 500 tokens ≈ 120K tokens de entrada **por pergunta**. A 320 chamados/dia × 60% ≈ 192 consultas/dia, isso é caro e lento sem ganho de qualidade.

**Decisão de engenharia:** recuperar **top-k pequeno (5 a 10 chunks)**, priorizando precisão do retriever. O *budget* de 120K é folga de segurança para perguntas multi-domínio, **não** alvo a preencher.

---

## 4. Estratégia de chunking recomendada

Justificada pelo **tipo de pergunta** e pelo efeito *lost in the middle*.

**Tipo de pergunta do atendente:** factual, pontual e "fechada" — "qual o prazo?", "qual o multiplicador para o Sul?", "qual o SLA do Gold?". A resposta correta quase sempre mora em **uma seção específica** de um documento, raramente espalhada por muitas seções.

**Recomendação: chunking por seção/estrutura (semântico), não por tamanho fixo.**

| Decisão | Valor | Justificativa |
|---|---|---|
| Unidade de corte | **Por seção** (cabeçalho Markdown / item de FAQ / tabela inteira) | Cada seção (ex.: POL-001 §3.2 "Exceções") é uma unidade de resposta autocontida. Corte fixo de 512 tokens partiria a regra de exceção ao meio e perderia a relação "carga perigosa → NÃO pode devolver". |
| Tamanho alvo | ~300–600 tokens/chunk; seções maiores são subdivididas | Equilibra granularidade (precisão) e contexto suficiente. |
| **Overlap** | ~10–15% (1–2 frases) entre chunks da mesma seção | Evita perder informação que cai exatamente na fronteira do corte. |
| Tabelas | **Nunca quebrar** — tabela = 1 chunk, com título replicado | Mantém a associação cabeçalho↔célula (crítico para frete/SLA). |
| Metadados por chunk | doc_id, **versão**, **data de vigência**, seção, fonte (formal/FAQ), flag OCR | Habilita filtro por versão (resolve contradição PROC-042) e citação da fonte. |

**Relação com *lost in the middle*:** como recuperamos **poucos** chunks (top-k 5–10) e cada um é autocontido, reduzimos a chance de o chunk certo "se perder no meio". Reforço com **re-ranking**: colocar o chunk mais relevante **no início** do bloco de contexto (posição privilegiada), não no meio.

---

## 5. Conclusão de viabilidade

- ✅ **Viável**, com a ressalva de que o esforço está no **pipeline de dados**, não no modelo.
- ⚠️ Os PDFs com tabelas e os escaneados são o **caminho crítico** de qualidade e de cronograma.
- ⚠️ A contradição PROC-042/v2 **não é um problema de modelo** — é de **governança de dados** (versionamento/vigência). Sem resolver isso no pipeline, nenhum prompt salva.
- ⚠️ Dados numéricos/tabulares pedem abordagem **híbrida** (lookup + semântica), não só embeddings.

---
---

# PARTE B — Histórico de iteração com o Claude

> Conforme a tarefa 2 do exercício: produzi uma **v1** da análise, pedi ao Claude que atuasse como revisor crítico ("aponte pontos fracos, estimativas otimistas demais e riscos não considerados") e incorporei o feedback na versão final (Parte A). Abaixo, o registro.

## B.1 — Prompt usado para gerar a v1

> *"Você é um desenvolvedor avaliando a viabilidade técnica de um assistente de RAG. Dado o cenário da NovaTech (logística, ~1.250 documentos em SharePoint/Confluence/planilhas, PDFs com tabelas e escaneados) e o conceito de context engineering, produza uma análise técnica cobrindo: desafio por tipo de fonte, estimativa de tokens da base, orçamento de contexto (GPT-4o 128K) e estratégia de chunking justificada por lost-in-the-middle."*

## B.2 — Resumo da v1 (antes da revisão)

A v1 já cobria os 4 itens, mas com fraquezas:

- Estimativa de tokens dada como **número único e cravado** ("a base tem ~6,5M tokens"), sem faixa de incerteza.
- Orçamento de contexto calculado como "cabem 252 chunks" e **parando aí** — sem reservar tokens para saída e histórico, dando a impressão de que "quanto mais chunks melhor".
- Tratamento de planilhas igual ao de PDFs de texto ("extrair texto e gerar embedding").
- Não mencionava **re-ranking** nem posição do chunk no prompt.

## B.3 — Prompt de revisão ("devil's advocate")

> *"Revise criticamente a análise abaixo como um Tech Lead cético. Aponte: (1) estimativas otimistas demais, (2) riscos técnicos que eu não considerei, (3) afirmações que soam corretas mas estão tecnicamente erradas. Não seja gentil."*

## B.4 — Feedback do Claude (pontos levantados) → como tratei

| # | Crítica do Claude (revisor) | Ação na versão final |
|---|---|---|
| 1 | "A estimativa de tokens é **frágil**: depende 100% de 'palavras por página', que você cravou em 500. Páginas com tabela têm densidade muito diferente. Um número único transmite falsa precisão." | Troquei o número único por **estimativa central (~6,5M) + faixa (5–12M)** e marquei a densidade dos PDFs como a variável dominante (§2). |
| 2 | "Seu orçamento de contexto está **enganosamente otimista**. Você diz 'cabem 252 chunks' mas não reserva espaço para a **saída** nem para o **histórico de conversa** do bot no Teams. E, pior, o raciocínio sugere que encher é bom." | Refiz §3 com tabela de orçamento realista (reserva de saída + histórico crescente) e adicionei §3.3 explicando que **mais chunks pioram** por atenção/lost-in-the-middle/custo. |
| 3 | "Você tratou **planilhas como texto**. Embedding semântico é ruim para grade numérica. Frete é *lookup*, não busca semântica. Isso é um erro conceitual." | Reescrevi §1.4: planilhas de tarifa **não** vão para embedding como texto; proposta de **lookup determinístico/function-calling** e abordagem **híbrida** (nota transversal no fim da §1). |
| 4 | "Você não falou em **OCR de baixa confiança entrando no índice**. 15% da base escaneada pode envenenar respostas com '1.8' lido como 'l.8'." | Adicionei em §1.2 a regra de **não indexar OCR de baixa confiança** + flag de metadado + sugestão de re-digitar os críticos. |
| 5 | "Faltou **re-ranking** e **posicionamento** do chunk. Você cita lost-in-the-middle mas não diz o que faz a respeito." | Adicionei na §4 o re-ranking e a regra de colocar o chunk mais relevante **no início** do bloco. |
| 6 | "Cronograma: você não relacionou os desafios de extração ao **risco de prazo** dos 3 meses." | Adicionei na §5 que PDFs com tabela + escaneados são **caminho crítico de cronograma**, não só de qualidade. |

## B.5 — O que a iteração mudou (verificável)

- **Honestidade da estimativa:** de número cravado → faixa com variável dominante explícita.
- **Maturidade de contexto:** de "cabem 252 chunks" → orçamento realista + por que não se deve encher.
- **Correção conceitual:** planilhas deixaram de ser tratadas como texto (erro técnico real).
- **Riscos novos:** OCR de baixa confiança e impacto no cronograma, que não estavam na v1.

> **Reflexão:** o maior ganho da revisão não foi adicionar conteúdo, e sim **remover otimismo**. A v1 "soava competente" mas escondia uma estimativa frágil e uma compreensão errada de orçamento de contexto. Usar o Claude como revisor cético — e não como gerador de primeira-e-única-versão — é exatamente o que separa um output aceito acriticamente de uma análise defensável diante do Tech Lead.
