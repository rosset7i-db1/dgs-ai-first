# Tasks - Query Endpoint

## T-QRY-001 - Scaffold do endpoint HTTP e validacao de input
- Descricao: Criar endpoint `POST /api/query` com contrato de request validado por Zod.
- Criterios de aceite:
  - Endpoint aceita apenas metodo POST.
  - Body JSON invalido retorna HTTP 400 com lista de erros.
  - Campo `question` obrigatorio, string, minimo 5 e maximo 1000 caracteres.
  - Campo opcional `conversationId` aceita UUID.
- Dependencias: Nenhuma.
- Estimativa: P.

## T-QRY-002 - Integracao de embedding (Azure OpenAI)
- Descricao: Implementar adaptador para gerar embedding da pergunta.
- Criterios de aceite:
  - Chamada ao endpoint de embeddings com retry exponential backoff.
  - Timeout configuravel por ambiente.
  - Erro de upstream retorna 502 com correlation id.
- Dependencias: T-QRY-001.
- Estimativa: M.

## T-QRY-003 - Busca top-5 no Azure AI Search
- Descricao: Buscar top-5 chunks semanticamente relevantes.
- Criterios de aceite:
  - Busca limitada a 5 chunks ordenados por score.
  - Retorno inclui `source_document`, `section`, `updated_at`.
  - Falha de busca retorna erro observavel com log estruturado.
- Dependencias: T-QRY-002.
- Estimativa: M.

## T-QRY-004 - Prompt builder com context budget
- Descricao: Montar prompt final respeitando ADR-0002 (~4K system + ~8K chunks).
- Criterios de aceite:
  - Prompt inclui system prompt versionado e pergunta do usuario.
  - Chunks truncados para manter budget de tokens.
  - Historico limitado a 3 turnos.
- Dependencias: T-QRY-003.
- Estimativa: M.

## T-QRY-005 - Chamada de completion com GPT-4o
- Descricao: Enviar prompt ao modelo e obter resposta textual.
- Criterios de aceite:
  - Retry com backoff em erros transientes.
  - Telemetria de latencia por etapa.
  - Timeout e cancelamento suportados.
- Dependencias: T-QRY-004.
- Estimativa: M.

## T-QRY-006 - Contrato de output e source_document obrigatorio
- Descricao: Validar e retornar payload padrao do endpoint.
- Criterios de aceite:
  - JSON de saida contem `answer`, `source_document`, `confidence`.
  - Quando baixa confianca, incluir `warning` no payload.
  - Contrato validado com Zod antes de responder.
- Dependencias: T-QRY-005.
- Estimativa: P.

## T-QRY-007 - Logging estruturado e tratamento de erro
- Descricao: Adicionar logs com pino e mapeamento de erros para HTTP.
- Criterios de aceite:
  - Sem uso de `console.log`.
  - Logs incluem `requestId`, `conversationId`, etapa e duracao.
  - Erros de validacao, dominio e infraestrutura tem status distintos.
- Dependencias: T-QRY-001.
- Estimativa: P.

## T-QRY-008 - Testes unitarios iniciais (validator + handler)
- Descricao: Criar testes para contrato de entrada e respostas de erro.
- Criterios de aceite:
  - Cobrir 400 em payload invalido e 405 em metodo invalido.
  - Cobrir 202 em payload valido da task inicial.
  - Sem chamadas reais a servicos externos.
- Dependencias: T-QRY-001.
- Estimativa: P.
