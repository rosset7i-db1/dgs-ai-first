# Exercícios — Papel: DESENVOLVEDOR

Cenário-Âncora 3 · Fase de Governança e Validação

Este diretório contém os entregáveis dos dois exercícios do papel **Desenvolvedor**:

| Exercício | Tópico | Pasta |
|-----------|--------|-------|
| 3.1 — Structured output e verificações determinísticas | Harness Engineering | [`exercicio-3.1-structured-output/`](exercicio-3.1-structured-output/) |
| 3.2 — Revisão crítica de código gerado por IA | Revisão Crítica de Outputs de IA | [`exercicio-3.2-revisao-codigo/`](exercicio-3.2-revisao-codigo/) |

## Como o fluxo do exercício foi simulado

Cada exercício pede o uso combinado de **GitHub Copilot** (gerar código) e **Claude** (revisar/corrigir).
Como o entregável é um artefato estático, cada pasta reproduz o fluxo completo em etapas explícitas:

1. **Versão "gerada pelo Copilot"** — primeira tentativa, com os defeitos típicos.
2. **Code review (Claude)** — problemas identificados, com justificativa.
3. **Versão final corrigida** — código pronto para merge.

O ponto pedagógico central de ambos os exercícios: a distinção entre o que o **prompt** faz
(probabilístico, "quase sempre") e o que o **código** faz (determinístico, "sempre").

## Anexos usados como fonte de verdade

- **Anexo A** ([docs/anexo-a-...](../../docs/anexo-a-documentacao-simulada-novatech.md)) —
  regra de negócio do guardrail de carga perigosa (POL-001 §3.2: classes 1 a 6 da ANTT não são
  elegíveis por processo padrão → Gestão de Riscos, ramal 4500).
- **Anexo C** ([docs/anexo-c-...](../../docs/anexo-c-estrutura-repositorio.md)) — caminhos e
  convenções: `response-validator.ts` em `/src/services/`, `handler.ts` + `validator.ts` em
  `/src/functions/feedback/`, logger em `/src/shared/logger.ts`, testes em `/tests/unit/`.

## Convenções seguidas (AGENTS.md, cenário 2)

- TypeScript `strict`.
- **Zod** para validação de input e de structured output.
- **pino** para logging (nunca `console.log`).
- Nunca logar dados pessoais (e-mail, nome).
- Imports estáticos no topo (nunca `require` dinâmico).
