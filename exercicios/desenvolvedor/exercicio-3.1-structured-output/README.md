# Exercício 3.1 — Structured output e verificações determinísticas

**Tópico:** Harness Engineering
**Módulo:** `/src/services/response-validator.ts`
**Ferramentas:** GitHub Copilot (gerar) + Claude (revisar/corrigir)

---

## Entregável 1 — Schema Zod do structured output

Em vez de deixar o modelo responder em texto livre, forçamos um formato fixo em JSON,
validado antes de qualquer verificação de conteúdo:

```typescript
export const assistantResponseSchema = z
  .object({
    answer: z.string().min(1, 'answer vazio'),
    source_document: z.string().min(1, 'source_document ausente'),
    confidence_score: z.number().min(0).max(1),
  })
  .strict();
```

Decisões de design:

- **`.strict()`** — rejeita chaves extras. Se o modelo "inventar" campos além do contrato,
  a resposta é recusada em vez de passar silenciosamente.
- **`.min(1)` em strings** — string vazia não conta como campo presente.
- **`confidence_score` numérico em `[0,1]`** — além de validar, serve de gatilho para
  human-in-the-loop (respostas de baixa confiança podem ser roteadas para revisão humana).
  Optei por número em vez de enum `Alta/Média/Baixa` justamente para permitir thresholds.

Arquivo final: [`src/services/response-validator.ts`](src/services/response-validator.ts)
(caminho conforme **Anexo C**: `/src/services/response-validator.ts` — "Validação
determinística de respostas (harness)").

---

## Entregável 2 — `response-validator.ts`

O validador aplica, em ordem, três garantias **determinísticas**:

1. **Structured output** — `safeParse` contra o schema. Falhou o formato? Rejeita.
2. **Guardrail 1 (fonte obrigatória)** — `source_document` presente e não-placeholder
   (`"N/A"`, `"-"`, `"nenhuma"`). Senão, rejeita.
3. **Guardrail 2 (carga perigosa + devolução)** — se a resposta trata do tema e **não**
   contém a negativa, é **bloqueada**.

O guardrail 2 é ancorado na **POL-001 §3.2** (Anexo A): cargas perigosas classes 1 a 6 da
ANTT **não são elegíveis** para devolução pelo processo padrão; o caso deve ser tratado pela
**Gestão de Riscos (ramal 4500)**. Por isso, ao bloquear, o validador não devolve uma mensagem
genérica — devolve a orientação correta citando a POL-001 e o ramal 4500.

Em qualquer falha: registra o motivo com **pino** e retorna uma **resposta padrão segura**
que encaminha para o atendente humano. Nenhuma resposta não confiável vaza.

Código final em [`src/services/response-validator.ts`](src/services/response-validator.ts) ·
logger em [`src/shared/logger.ts`](src/shared/logger.ts) ·
testes em [`tests/unit/response-validator.test.ts`](tests/unit/response-validator.test.ts)
(caminhos conforme **Anexo C**).

---

## Entregável 3 — Code review do que o Copilot gerou

A primeira versão gerada está preservada em
[`copilot-v1/response-validator.ts`](copilot-v1/response-validator.ts). O Claude (e a revisão
humana) apontaram os problemas abaixo. **Todos são reais** — reproduzíveis na v1.

### Problema 1 — o schema aceita campos extras (crítico)

```typescript
// v1
export const responseSchema = z.object({ answer, source_document, confidence_score });
```

`z.object()` sem `.strict()` **ignora** chaves desconhecidas em vez de rejeitá-las. Um
output do modelo com `{ ..., isVerified: true }` passaria, e código a jusante poderia confiar
num campo que o schema nunca garantiu.
**Correção:** `.strict()`.

### Problema 2 — os guardrails só logam, não bloqueiam (crítico)

```typescript
// v1
if (!parsed.source_document) { console.log('Resposta sem fonte'); }
// ...segue e retorna parsed mesmo assim
```

O critério de avaliação é explícito: *"os 2 guardrails realmente bloqueiam respostas
inválidas (não apenas logam)"*. Na v1, a resposta inválida é **retornada** após o log.
**Correção:** cada guardrail retorna a resposta padrão segura (`ok: false`).

Além disso, `parse()` (v1) **lança exceção** em caso de schema inválido, derrubando o handler
em vez de degradar graciosamente.
**Correção:** `safeParse()` + retorno da resposta padrão.

### Problema 3 — o regex de "carga perigosa + devolução" não cobre variações (alto)

```typescript
// v1
if (parsed.answer.includes('carga perigosa') && parsed.answer.includes('devolução')) {
  if (!parsed.answer.includes('não')) { console.log(...); }
}
```

Falhas de cobertura:

- **Caixa/acento:** `"Carga Perigosa"`, `"CARGA PERIGOSA"`, `"devolucao"` sem acento — não batem.
- **Plural/morfologia:** `"cargas perigosas"`, `"devolver"`, `"devolvida"` — não batem.
- **Negação frágil:** basta a palavra `"não"` **em qualquer lugar** do texto para "passar" —
  uma resposta como *"não recomendo, mas cargas perigosas podem ser devolvidas"* escaparia.

**Correção:** normalizar (NFD + remover acentos + lowercase), regex morfológicos
(`cargas?\s+perigosas?`, `devol(?:ucao|ver|vida?|...)`), e detecção de **negação estruturada**
(`não pode`, `não é possível`, `não são permitidas`) em vez de só procurar a palavra `"não"`.
Na ausência de negativa, **bloqueia por precaução** (fail-safe).

### Problema 4 — `console.log` viola o AGENTS.md (médio)

O AGENTS.md exige **pino** e proíbe `console.log`. A v1 usa `console.log` três vezes.
**Correção:** `logger.warn(...)` com contexto estruturado.

---

## O ponto central: prompt (probabilístico) vs. código (determinístico)

| Camada | Natureza | Garantia | Exemplo aqui |
|--------|----------|----------|--------------|
| **Prompt** ("responda citando a fonte") | Probabilístico | "quase sempre" | O modelo *tende* a citar a fonte e a negar devolução de carga perigosa |
| **Código** (`response-validator.ts`) | Determinístico | **sempre** | Sem `source_document` → rejeitado. Afirmou devolução de carga perigosa → bloqueado |

O prompt reduz a taxa de erro; o **harness de código** transforma "quase sempre" em uma
garantia verificável. É o que separa um protótipo de um sistema governável — e ataca
diretamente os 12% de respostas incorretas observados nos testes internos.

---

## Como rodar

```bash
npm install        # zod, pino, vitest
npm test           # executa response-validator.test.ts
```
