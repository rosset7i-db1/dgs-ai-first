# Exercicio 2.3 - Estrategia de skills do projeto

## 1) Arvore Foundation -> Domain -> Artifact

```text
skills/
  foundation/
    typescript-conventions
    error-handling
    env-and-config
    project-structure
  domain/
    azure-functions-endpoint
    azure-ai-search-integration
    testing-patterns
    react-components
  artifact/
    create-rag-endpoint
    create-integration-test
    create-react-card
    create-endpoint-tech-doc
    create-sdd-spec
```

## 2) Mapeamento de criacao/consumo/frequencia

| Skill | Frase-ativacao para agente | Quem cria | Quem consome | Frequencia estimada |
|---|---|---|---|---|
| foundation/typescript-conventions | "Gerar codigo TypeScript para NovaTech" | Tech Lead + Dev Senior | Dev Pleno, Dev Senior, Copilot | Muito alta (diaria) |
| foundation/error-handling | "Adicionar tratamento de erros e logs padrao" | Tech Lead | Devs, QA, Copilot | Alta |
| foundation/env-and-config | "Adicionar nova config de ambiente" | Tech Lead + Dev Senior | Devs, Copilot | Media |
| foundation/project-structure | "Criar modulo seguindo arquitetura do repo" | Tech Lead | Devs, Copilot | Alta |
| domain/azure-functions-endpoint | "Criar endpoint HTTP Azure Functions v4" | Dev Senior | Devs, Copilot | Muito alta |
| domain/azure-ai-search-integration | "Integrar consulta semantica no Azure AI Search" | Dev Senior | Devs, Copilot | Alta |
| domain/testing-patterns | "Criar teste Vitest com fixtures e mocks" | QA + Dev Senior | QA, Devs, Copilot | Muito alta |
| domain/react-components | "Criar componente React para painel interno" | Product Specialist + Dev Frontend | Devs Frontend, Copilot | Media |
| artifact/create-rag-endpoint | "Gerar endpoint RAG completo" | Dev Senior | Devs, Copilot | Alta |
| artifact/create-integration-test | "Gerar teste de integracao do endpoint" | QA + Dev Senior | QA, Devs, Copilot | Alta |
| artifact/create-react-card | "Gerar card de resposta para painel" | Dev Frontend | Devs Frontend, Copilot | Media |
| artifact/create-endpoint-tech-doc | "Gerar README/ADR de endpoint" | Tech Lead | Devs, Delivery Manager | Media |
| artifact/create-sdd-spec | "Gerar requirements/plan/tasks no formato SDD" | Product Specialist + Tech Lead | Product Specialist, Devs, Cowork | Alta |

## 3) Skill Foundation prioritaria

Skill escolhida: `foundation/typescript-conventions`.

Justificativa:
- Base para todas as skills de Domain e Artifact.
- Afeta qualidade de codigo, legibilidade e consistencia de prompts de geracao.
- Reduz retrabalho de review ao padronizar imports, nomes, tipagem e validacao.
