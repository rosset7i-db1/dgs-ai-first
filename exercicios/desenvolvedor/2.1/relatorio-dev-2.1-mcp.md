# Exercicio 2.1 - Configuracao e uso real de MCP servers

## 1) Mapeamento necessidade -> server

| Necessidade do projeto | Server | O que expoe | Consumidores | Escopo minimo aplicado |
|---|---|---|---|---|
| Ler/escrever codigo, specs e skills | filesystem_rw | tools de leitura/escrita em arquivos | Dev, Tech Lead, agentes de implementacao | Apenas `./src`, `./specs`, `./skills`, `./prompts` |
| Ler documentacao de negocio | filesystem_docs_ro | resources read-only e tools de leitura | Product Specialist, QA, agentes de resposta | Apenas `./docs/novatech` com `--read-only` |
| Ler corpus de retrieval | filesystem_corpus_ro | resources read-only e tools de leitura | Dev, QA, agentes de avaliacao de retrieval | Apenas `./data/retrieval-corpus` com `--read-only` |
| Historico/branches/diffs | git | tools git (log, diff, branch, show) | Dev, Tech Lead | Repositorio local atual (`.`) |
| Memoria persistente (linguagem ubiqua, decisoes) | memory | tools de memoria persistente | Todos os papeis e agentes | Escopo local do server-memory |
| Explorar primitivas MCP | everything | tools/resources/prompts de demonstracao | Time tecnico em onboarding | Sem acesso a segredos do projeto |

## 2) Configuracao `.mcp/mcp.json`

Arquivo criado em `./.mcp/mcp.json` dentro deste exercicio.

Decisoes de least privilege:
- Separacao em 3 servers de filesystem evita permissao ampla unica.
- Fontes de negocio e corpus ficam em servidores dedicados read-only.
- Escrita habilitada somente nas pastas de engenharia (`src/specs/skills/prompts`).
- `git` nao recebe token externo e opera apenas no repositorio local.

## 3) Evidencia de execucao (uso real)

Evidencias registradas em `./_evidencias/evidencia-execucao.txt`.

Status de execucao dos binarios MCP neste ambiente:
- `node` e `npx` disponiveis.
- `uvx` indisponivel (impacta o server `git` no formato de referencia).
- `@modelcontextprotocol/server-filesystem` resolveu via `npx`.
- `@modelcontextprotocol/server-git` nao encontrado no npm sob esse nome.

Conclusao pratica:
- Operacoes de leitura de documentos/corpus e historico git foram comprovadas localmente.
- Para subir todos os servers MCP no mesmo padrao do Anexo C, falta instalar `uvx` (ou ajustar para outra estrategia suportada de `git` server nesta maquina).

Cobertura dos itens obrigatorios:
- (a) Listar/ler documento de `docs/novatech`: comando `Get-ChildItem` + `Get-Content`.
- (b) Recuperar chunk relevante de `data/retrieval-corpus`: comando `Select-String` para pergunta de dominio.
- (c) Ler historico via git: comando `git log --oneline`.

## 4) Riscos de seguranca e mitigacoes

Risco 1: Escopo amplo de filesystem pode expor segredos locais (ex.: `.env`, chaves, historico shell).
- Mitigacao: separar servidores por escopo e usar allowlist estrita de pastas.

Risco 2: Escrita habilitada em docs/corpus pode adulterar fonte de verdade sem gate humano.
- Mitigacao: manter docs/corpus em servidores read-only e exigir gate humano para alteracoes estruturais.

Risco 3: Ferramentas MCP sem trilha de auditoria dificultam detectar mudancas indevidas.
- Mitigacao: registrar uso em logs locais e revisar diff git antes de merge local.

Risco 4: Dependencia silenciosa de server indisponivel pode induzir alucinacao do agente.
- Mitigacao: fallback obrigatorio com mensagem de degradacao e bloqueio de resposta assertiva sem fonte.
