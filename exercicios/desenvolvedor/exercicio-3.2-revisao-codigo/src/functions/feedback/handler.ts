// handler.ts — módulo de feedback (VERSÃO REVISADA, segue o AGENTS.md)
//
// Correções em relação à versão gerada pelo Copilot:
//   - Imports estáticos no topo (sem require dinâmico).
//   - Validação de input com Zod, isolada em ./validator (sem `as any`).
//   - Logging com pino (sem console.log) e SEM dados pessoais (e-mail/comment).
//   - Tratamento de erros com status HTTP adequados.
//   - Cliente Cosmos criado uma vez por processo (reuso entre invocações).
//
// Estrutura conforme Anexo C:
//   /src/functions/feedback/handler.ts   (este arquivo)
//   /src/functions/feedback/validator.ts (schema Zod)
//   /src/shared/logger.ts                (pino)

import { app, HttpRequest, HttpResponseInit } from '@azure/functions';
import { CosmosClient } from '@azure/cosmos';
import { logger } from '../../shared/logger';
import { feedbackSchema, FeedbackInput } from './validator';

// --------------------------------------------------------------------------
// Cliente Cosmos — instanciado uma vez por processo, não por requisição.
// --------------------------------------------------------------------------
const connectionString = process.env.COSMOS_CONNECTION_STRING;
if (!connectionString) {
  // Falha cedo na inicialização se a configuração estiver ausente.
  throw new Error('COSMOS_CONNECTION_STRING não configurada');
}
const cosmosClient = new CosmosClient(connectionString);
const feedbackContainer = cosmosClient
  .database('novatech')
  .container('feedbacks');

// --------------------------------------------------------------------------
// Handler
// --------------------------------------------------------------------------
export async function feedbackHandler(
  request: HttpRequest,
): Promise<HttpResponseInit> {
  // 1) parse do corpo (pode não ser JSON válido)
  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    logger.warn('feedback: corpo não é JSON válido');
    return { status: 400, jsonBody: { error: 'Corpo inválido: esperado JSON.' } };
  }

  // 2) validação Zod (substitui o `as any`)
  const parsed = feedbackSchema.safeParse(rawBody);
  if (!parsed.success) {
    logger.warn(
      { issues: parsed.error.issues },
      'feedback: payload reprovado na validação',
    );
    return {
      status: 400,
      jsonBody: { error: 'Payload inválido.', details: parsed.error.issues },
    };
  }
  const input: FeedbackInput = parsed.data;

  const feedback = {
    ...input,
    timestamp: new Date().toISOString(),
  };

  try {
    await feedbackContainer.items.create(feedback);
  } catch (err) {
    // Log SEM dados pessoais: nunca inclui attendantEmail nem comment.
    logger.error(
      { queryId: input.queryId, err: err instanceof Error ? err.message : 'unknown' },
      'feedback: falha ao persistir no Cosmos',
    );
    return { status: 500, jsonBody: { error: 'Falha ao salvar feedback.' } };
  }

  // Log de sucesso SEM PII: só metadados não sensíveis.
  logger.info(
    { queryId: input.queryId, rating: input.rating },
    'feedback registrado',
  );

  return { status: 201, jsonBody: { status: 'ok' } };
}

app.http('feedback', {
  methods: ['POST'],
  authLevel: 'function',
  handler: feedbackHandler,
});
