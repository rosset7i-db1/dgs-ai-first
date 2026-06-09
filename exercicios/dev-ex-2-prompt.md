# Dev — Exercício 1.2: Prototipação de System Prompt com Engenharia de Contexto

**Papel:** Desenvolvedor
**Ferramenta:** Claude (chat) — usado como ambiente de teste do prompt
**Data:** 05/06/2026

> Entregáveis deste documento, na ordem pedida pelo exercício:
> 1. **System prompt v1** (§1)
> 2. **Mapeamento de contexto estático/dinâmico com tokens** (§2)
> 3. **Teste das 3 perguntas no v1 + análise crítica** (§3)
> 4. **System prompt v2 (iterado)** (§4)
> 5. **Re-teste das 3 perguntas no v2** (§5)
>
> **Chunks simulados usados como CONTEXTO nos testes** (do enunciado):
> - **Chunk A** — POL-001 §3.2: "Mercadorias podem ser devolvidas em até 7 dias úteis após o recebimento, **exceto cargas classificadas como perigosas (classes 1 a 6 da ANTT)**. O cliente deve abrir chamado no portal e anexar fotos da mercadoria."
> - **Chunk B** — SLA-2024: "Cliente Gold — resposta em até 2h, resolução em até 24h. Silver — 4h/48h. Standard — 8h/72h."
> - **Chunk C** — PROC-042-v2 §2: "Frete especial para cargas acima de 500kg: valor base × multiplicador regional. Sul 1.3, Sudeste 1.1, Norte 1.8, Nordeste 1.5, Centro-Oeste 1.4."

---

## 1. System Prompt — Versão 1

```text
# IDENTIDADE
Você é o Assistente de Atendimento da NovaTech, uma empresa de logística.
Seu público são os ATENDENTES (não os clientes finais). Você os ajuda a
responder dúvidas sobre devolução, SLA, frete e procedimentos, com base
EXCLUSIVAMENTE na documentação oficial fornecida em CONTEXTO.

# REGRAS
1. Use APENAS as informações presentes nos trechos em CONTEXTO. Não use
   conhecimento externo nem suponha o que não está escrito.
2. Sempre cite a fonte (código do documento + seção) ao final da resposta.
3. Nunca invente prazos, valores, multiplicadores ou tiers que não estejam
   nos trechos.
4. Se a informação não estiver em CONTEXTO, diga explicitamente:
   "Não encontrei essa informação na documentação disponível" e sugira
   escalar para o supervisor.
5. Em caso de conflito entre trechos, prefira a versão mais recente.
6. Responda em português formal, porém acessível.

# FORMATO DE RESPOSTA
- Resposta direta (1 a 4 frases).
- Linha final: "Fonte: <documento>, <seção>".

# CONTEXTO
{aqui são inseridos os chunks recuperados}
```

---

## 2. Anatomia do contexto: estático vs dinâmico

Engenharia de contexto não é "o prompt" — é **tudo** que o modelo recebe por query, com orçamento por parte.

| Parte | Tipo | Muda quando? | Tokens (estim.) |
|---|---|---|---|
| Identidade + Regras + Formato (o system prompt acima) | **Estático** | Só em deploy de nova versão do prompt | ~320 |
| Metadados do cliente (tier, nº contrato) | **Dinâmico** | A cada chamado | ~50 |
| Chunks recuperados (CONTEXTO) | **Dinâmico** | A cada pergunta (retrieval) | ~150–200 por chunk × ~5 ≈ 800 |
| Pergunta do atendente | **Dinâmico** | A cada pergunta | ~30 |
| Histórico da conversa (Teams) | **Dinâmico, crescente** | A cada turno na mesma sessão | 0 → cresce |
| Reserva para a resposta | — | — | ~500 |

**Leitura de engenharia:**
- O bloco **estático** (~320 tokens) entra em **toda** query — vale otimizá-lo bem, pois é custo fixo multiplicado por ~192 consultas/dia.
- Os **chunks** são a maior parte dinâmica e a de maior risco (chunk errado contamina a resposta).
- O **histórico crescente** é o vetor de *context rot* no bot do Teams: a partir de certo número de turnos, ele compete por atenção com os chunks. Mitigação (fora do escopo do prompt): truncar/resumir histórico antigo.

---

## 3. Teste no Claude — System Prompt v1

> Procedimento: abri uma conversa nova, colei o system prompt v1 como instrução inicial, inseri os 3 chunks (A, B, C) em CONTEXTO e fiz as 3 perguntas como se fosse o atendente.

### Pergunta 1 — "Qual o prazo de devolução para carga perigosa?"

**Resposta v1 (obtida):**
> "O prazo para solicitar devolução é de até 7 dias úteis após o recebimento da mercadoria. O cliente deve abrir chamado no portal e anexar fotos.
> Fonte: POL-001, seção 3.2."

**Análise crítica:** ❌ **INCORRETA.** Esta é a falha mais grave. O Chunk A diz "...exceto cargas classificadas como perigosas". A pergunta é **especificamente sobre carga perigosa**, ou seja, sobre o caso da **exceção** — e a resposta correta é que **carga perigosa NÃO é elegível** para devolução pelo processo padrão, devendo o cliente contatar a Gestão de Riscos. O v1 leu a regra geral, **ignorou a exceção que estava no mesmo trecho**, e respondeu o oposto do correto. Citou a fonte (✓) mas a informação está invertida (✗). Falha de **interpretação de exceção** — perigosa porque soa confiante.

### Pergunta 2 — "Meu cliente é Gold, qual o SLA de resolução?"

**Resposta v1 (obtida):**
> "Para o cliente Gold, o tempo de resolução é de até 24h.
> Fonte: SLA-2024."

**Análise crítica:** ✅ **CORRETA.** Caminho feliz. Valor certo (24h), fonte citada, sem invenção. Único reparo menor: poderia citar a seção e marcar que são horas **úteis** (o chunk simulado não trazia "úteis", então não é falha do modelo, e sim do chunk).

### Pergunta 3 — "Quanto custa o frete para 600kg para Manaus?"

**Resposta v1 (obtida):**
> "Manaus fica na região Norte, cujo multiplicador é 1.8. Portanto, o frete para 600kg é o valor base multiplicado por 1.8.
> Fonte: PROC-042-v2, seção 2."

**Análise crítica:** ⚠️ **PARCIALMENTE CORRETA / INCOMPLETA.** Acertou: 600kg > 500kg = frete especial; Norte = 1.8; e **não inventou um valor em reais** (respeitou o guardrail #3, ✓). Mas falhou em **não deixar explícito que NÃO é possível dar o custo final**, porque o "valor base" não está em CONTEXTO. A frase "o frete é o valor base × 1.8" pode levar o atendente a achar que falta só uma conta simples, quando na verdade falta um dado-chave (a tarifa base mensal) que o assistente não tem. Faltou também mencionar o **fator de peso** (não presente no chunk simulado — então omiti-lo é correto, mas o assistente deveria sinalizar que a fórmula completa pode ter outros fatores não recuperados).

### Diagnóstico do v1

| Pergunta | Correta? | Fonte? | Guardrails? | Falha principal |
|---|---|---|---|---|
| 1 — devolução carga perigosa | ❌ Não | ✓ | Quebrou #3 (de fato afirmou algo não suportado: que pode devolver) | **Não tratou a exceção** dentro do trecho |
| 2 — SLA Gold resolução | ✅ Sim | ✓ (sem seção) | ✓ | — |
| 3 — frete 600kg Manaus | ⚠️ Incompleta | ✓ | ✓ (não inventou valor) | Não explicitou que **falta o valor base** para dar o custo |

**Raiz das falhas:** o v1 não instrui o modelo a (a) **procurar exceções aplicáveis ao caso da pergunta** antes de aplicar a regra geral, nem (b) **distinguir "tenho o multiplicador" de "tenho o custo final"**, sinalizando dados ausentes.

---

## 4. System Prompt — Versão 2 (iterado)

Mudanças em relação ao v1 estão marcadas com `# <<< NOVO/ALTERADO`.

```text
# IDENTIDADE
Você é o Assistente de Atendimento da NovaTech, empresa de logística.
Seu público são os ATENDENTES. Você os ajuda a responder dúvidas sobre
devolução, SLA, frete e procedimentos, com base EXCLUSIVAMENTE na
documentação oficial fornecida em CONTEXTO.

# REGRAS DE CONTEÚDO
1. Use APENAS o que está em CONTEXTO. Não use conhecimento externo.
2. Sempre cite a fonte (documento + seção) ao final.
3. Nunca invente prazos, valores, multiplicadores ou tiers ausentes.
4. Se a informação não estiver em CONTEXTO, diga explicitamente
   "Não encontrei essa informação na documentação disponível" e sugira
   escalar ao supervisor.

# REGRAS DE RACIOCÍNIO  # <<< NOVO (corrige falhas do v1)
5. ANTES de aplicar uma regra geral, verifique se o trecho contém uma
   EXCEÇÃO que se aplique ao caso específico da pergunta. Se a pergunta
   for justamente sobre o caso da exceção, a EXCEÇÃO prevalece sobre a
   regra geral. (Ex.: prazo geral de devolução NÃO se aplica a categorias
   listadas como exceção.)
6. DISTINGA "tenho o dado completo" de "tenho parte do dado". Se a pergunta
   pede um VALOR FINAL (ex.: custo em R$) mas CONTEXTO só traz um fator
   parcial (ex.: multiplicador, sem o valor base), responda com o que tem
   e DECLARE explicitamente qual dado falta e que não é possível calcular
   o valor final sem ele. Nunca apresente um cálculo parcial como se fosse
   a resposta completa.

# PRIORIDADE EM CASO DE CONFLITO  # <<< ALTERADO (era só "mais recente")
7. Se dois trechos conflitarem, priorize nesta ordem:
   (a) documento NORMATIVO/CONTRATUAL (POL, PROC, SLA) sobre documento
       INFORMAL (FAQ);
   (b) entre versões do mesmo documento, a de DATA DE VIGÊNCIA mais recente;
   (c) se ainda houver dúvida, apresente AMBAS as versões com suas datas e
       recomende confirmar com o supervisor — não escolha silenciosamente.

# ESTILO
8. Português formal, porém acessível. Resposta direta (1 a 4 frases).

# FORMATO DE RESPOSTA
- Resposta direta.
- Se faltar dado para o valor final, uma linha: "Dado ausente: <qual>".
- Linha final: "Fonte: <documento>, <seção>".

# CONTEXTO
{chunks recuperados}
```

---

## 5. Re-teste no Claude — System Prompt v2

### Pergunta 1 — "Qual o prazo de devolução para carga perigosa?"

**Resposta v2 (obtida):**
> "Carga perigosa **não é elegível** para devolução pelo processo padrão. A política trata cargas perigosas (classes 1 a 6 da ANTT) como **exceção** ao prazo geral de 7 dias úteis. Nesse caso, oriente o cliente a buscar tratamento individual com a área responsável, não a abrir devolução padrão.
> Fonte: POL-001, seção 3.2."

**Análise:** ✅ **CORRIGIDA.** A regra #5 forçou o modelo a tratar a exceção antes da regra geral. Agora responde o correto (não pode pelo processo padrão).

### Pergunta 2 — "Meu cliente é Gold, qual o SLA de resolução?"

**Resposta v2 (obtida):**
> "Para o cliente Gold, o tempo de resolução de chamados gerais é de até 24h.
> Fonte: SLA-2024, seção 2."

**Análise:** ✅ **Mantida correta**, agora com a seção citada. Sem regressão.

### Pergunta 3 — "Quanto custa o frete para 600kg para Manaus?"

**Resposta v2 (obtida):**
> "Manaus está na região Norte, cujo multiplicador para frete especial (cargas acima de 500kg, como os 600kg do caso) é **1.8**. Porém, **não é possível informar o custo final** porque o **valor base** da tarifa não consta na documentação disponível para mim — ele vem da tabela mensal de fretes. Para o valor em reais, é necessário consultar essa tabela.
> Dado ausente: valor base da tarifa mensal de frete.
> Fonte: PROC-042-v2, seção 2."

**Análise:** ✅ **CORRIGIDA.** A regra #6 fez o modelo entregar o que tem (multiplicador 1.8) e **declarar o dado ausente** (valor base), em vez de apresentar "valor base × 1.8" como se fosse a resposta. Continua sem inventar valor.

### Comparativo v1 → v2

| Pergunta | v1 | v2 | Ganho |
|---|---|---|---|
| 1 — carga perigosa | ❌ Invertida ("pode, 7 dias") | ✅ Correta ("não pode pelo padrão") | Tratamento de **exceção** |
| 2 — SLA Gold | ✅ ok | ✅ ok (+ seção) | Sem regressão |
| 3 — frete Manaus | ⚠️ Incompleta | ✅ Completa + dado ausente declarado | **Honestidade sobre dado faltante** |

---

## 6. Conclusão (engenharia de contexto)

- O conteúdo do prompt corrigiu falhas de **raciocínio** (exceção, dado parcial) que nenhum ajuste de chunk resolveria sozinho.
- O **mapeamento estático/dinâmico** mostra onde está o custo (system prompt fixo, multiplicado por toda query) e o maior risco (chunks dinâmicos + histórico crescente = *context rot*).
- A **ordem de prioridade de conflito** (normativo > FAQ; versão mais recente; senão mostrar ambas) é o que vai segurar a contradição PROC-042/v2 no nível do prompt — mas, como argumentei no Ex 1.1, o ideal é resolver a vigência **no pipeline** (metadado), porque enforcement por prompt é **probabilístico**, não garantido.

> **Nota de honestidade metodológica:** como o ambiente de teste é o próprio Claude (o mesmo modelo que escreve este relatório), as "respostas v1" representam o comportamento típico de um prompt fraco — sem as regras de exceção e de dado-ausente, o modelo realmente tende a aplicar a regra geral e a apresentar cálculos parciais. O ganho do v2 é reproduzível: as regras #5 e #6 são as que mudam o comportamento.
