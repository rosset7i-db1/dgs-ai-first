# Exercício 3.2 — Revisão crítica de código gerado por IA

**Tópico:** Revisão Crítica de Outputs de IA
**Módulo revisado:** `/src/functions/feedback/handler.ts`
**Ferramentas:** Claude (revisar) + GitHub Copilot (reescrever)

Módulo original gerado pelo Copilot: [`copilot-original/feedback-handler.ts`](copilot-original/feedback-handler.ts)
Módulo reescrito: [`src/functions/feedback/handler.ts`](src/functions/feedback/handler.ts) +
[`src/functions/feedback/validator.ts`](src/functions/feedback/validator.ts)

> **Estrutura conforme Anexo C:** a pasta `/src/functions/feedback/` tem `handler.ts` **e**
> `validator.ts` separados; o logger vive em `/src/shared/logger.ts`. A reescrita segue essa
> convenção em vez de concentrar tudo num arquivo só.

---

## Passo 1 — Minha revisão (antes de usar o Claude)

| # | Problema | Classificação | Onde |
|---|----------|---------------|------|
| 1 | `await request.json() as any` — nenhum input é validado; qualquer payload passa | Violação AGENTS.md (Zod obrigatório) + bug potencial | linha do `body` |
| 2 | `console.log('Feedback recebido:', ...)` | Violação AGENTS.md (usar pino) | log |
| 3 | `attendantEmail` incluído no objeto logado | **Segurança / privacidade** (PII em log) | `console.log` do feedback |
| 4 | `const { CosmosClient } = require('@azure/cosmos')` dentro da função | Violação AGENTS.md (import estático no topo) | corpo da função |
| 5 | Sem tratamento de erro: se o Cosmos falhar, a exceção estoura sem status controlado | Bug potencial / robustez | `container.items.create` |
| 6 | Cliente Cosmos recriado a cada requisição | Performance / boa prática Azure Functions | corpo da função |
| 7 | `rating`/`queryId` usados sem checagem de tipo ou faixa | Bug potencial | montagem do `feedback` |
| 8 | Retorna `200 OK` (texto) para uma criação; ideal `201` + JSON | Qualidade / contrato de API | `return` |

Os quatro itens exigidos pelo critério de avaliação são os **#1, #2, #3 e #4**.

---

## Passo 2 — Revisão do Claude (segundo revisor)

O Claude confirmou os itens 1–6 e acrescentou:

- **PII vai além do e-mail:** o `comment` pode conter dados pessoais digitados pelo atendente;
  não deve entrar em log nem em mensagem de erro. (Reforça o #3.)
- **`request.json()` pode lançar** se o corpo não for JSON — precisa de `try/catch` retornando
  `400`, senão vira erro 500 genérico. (Complementa o #5.)
- **Falta `authLevel`** no registro da função — endpoint de feedback exposto sem controle.
- **Faltam testes** para o caminho de validação (payload inválido → 400).

---

## Passo 3 — Comparação honesta (humano × Claude)

| Item | Eu identifiquei | Claude identificou |
|------|:--:|:--:|
| `as any` sem Zod (#1) | ✅ | ✅ |
| `console.log` vs pino (#2) | ✅ | ✅ |
| `attendantEmail` logado (#3) | ✅ | ✅ |
| `require` dinâmico (#4) | ✅ | ✅ |
| Sem tratamento de erro (#5) | ✅ | ✅ (+ `request.json()` pode lançar) |
| Cliente Cosmos recriado (#6) | ✅ | ✅ |
| `rating`/`queryId` sem checagem (#7) | ✅ | coberto pelo Zod |
| Status `200` → `201` (#8) | ✅ | — |
| `comment` também é PII | — | ✅ |
| `authLevel` ausente | — | ✅ |
| Falta de testes | — | ✅ |

**Onde concordamos:** os quatro problemas obrigatórios e a maioria dos secundários.
**Onde divergimos / complementamos:** eu foquei mais em contrato de API (status 201) e no
`rating` fora de faixa; o Claude foi mais fundo em superfície de segurança (`comment` como PII,
`authLevel`) e em resiliência do parse. Nenhum "problema inventado" — todos são verificáveis no
código original. As listas foram **complementares**, não redundantes: a revisão em dupla
(humano + IA) cobriu mais do que qualquer uma sozinha.

---

## Passo 4 — Código reescrito

Ver [`src/functions/feedback/handler.ts`](src/functions/feedback/handler.ts). Resumo das correções,
mapeadas aos problemas:

| Problema | Correção aplicada |
|----------|-------------------|
| #1 `as any` | Schema Zod `feedbackSchema.strict()` + `safeParse`; tipo derivado com `z.infer` |
| #2 `console.log` | `logger` (pino) importado do serviço central |
| #3 / PII | Logs contêm apenas `queryId` e `rating`; **nunca** `attendantEmail` nem `comment` |
| #4 `require` dinâmico | `import { CosmosClient } from '@azure/cosmos'` no topo |
| Estrutura (Anexo C) | Schema Zod movido para `validator.ts`; logger em `/src/shared/logger.ts` |
| #5 erro | `try/catch` no parse (→400) e na escrita (→500) |
| #6 cliente recriado | `CosmosClient` e container em escopo de módulo (uma vez por processo) |
| #7 faixa | `rating: z.number().int().min(1).max(5)` |
| #8 status | `201` + `jsonBody` estruturado |
| `authLevel` | `authLevel: 'function'` no `app.http` |

---

## Lição do exercício

Código gerado por IA é um **rascunho plausível**, não um artefato confiável. O `feedback-handler`
original *funcionaria* na primeira execução feliz — e é exatamente isso que o torna perigoso:
ele passa por cima de Zod, pino, imports estáticos e privacidade de PII sem nenhum sinal de erro.
A revisão crítica (humana + Claude como segundo par de olhos) é o guardrail que impede que essas
violações silenciosas cheguem à produção. O `as any` é o símbolo do problema: desliga o
verificador determinístico (o compilador) e confia no "quase sempre" do modelo.
