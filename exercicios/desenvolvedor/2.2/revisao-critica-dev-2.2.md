# Revisao critica do codigo gerado (antes de code review formal)

## Ponto 1 - Logging ainda nao segue pino
- Situacao atual: o handler usa `context.log`, que funciona, mas o plano tecnico pede logging estruturado com pino.
- Ajuste proposto: introduzir modulo `shared/logger.ts` com pino e padrao de campos (`requestId`, `stage`, `durationMs`), mantendo `context.log` apenas como fallback.

## Ponto 2 - Contrato de sucesso inicial ainda nao garante schema final de resposta
- Situacao atual: retorno 202 inclui `source_document: "pending"` para liberar a task de setup.
- Ajuste proposto: na task T-QRY-006, validar a resposta final com `queryResponseSchema` para garantir `answer`, `source_document`, `confidence` e `warning` quando aplicavel.

## Ponto 3 - Falta instrumentacao de resiliencia (retry/backoff)
- Situacao atual: task inicial nao toca integracoes externas, entao nao ha retry.
- Ajuste proposto: ao implementar T-QRY-002 e T-QRY-005, criar wrapper de chamadas Azure com exponential backoff, timeout e classificacao de erro transiente/permanente.

## Ponto 4 - Seguranca de endpoint pode ser reforcada
- Situacao atual: endpoint usa `authLevel: "function"`, mas ainda nao valida identidade do atendente.
- Ajuste proposto: adicionar validacao de claims ou cabecalho assinado pelo gateway interno antes de liberar o pipeline.
