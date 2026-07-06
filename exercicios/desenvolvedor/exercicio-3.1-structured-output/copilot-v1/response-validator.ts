// response-validator.ts — VERSÃO 1, "gerada pelo GitHub Copilot"
// ⚠️ Esta versão contém defeitos propositais, identificados no code review.
//    NÃO usar. Ver ../src/services/response-validator.ts para a versão final.

import { z } from 'zod';

// Schema do structured output do assistente.
export const responseSchema = z.object({
  answer: z.string(),
  source_document: z.string(),
  confidence_score: z.number(),
});

export type AssistantResponse = z.infer<typeof responseSchema>;

// Resposta padrão devolvida quando algo falha.
const DEFAULT_RESPONSE =
  'Não consegui validar esta resposta. Um atendente humano vai te ajudar.';

export function validateResponse(raw: unknown) {
  // 1) valida contra o schema
  const parsed = responseSchema.parse(raw);

  // 2) guardrail: precisa ter fonte
  if (!parsed.source_document) {
    console.log('Resposta sem fonte');
  }

  // 3) guardrail: carga perigosa + devolução
  if (
    parsed.answer.includes('carga perigosa') &&
    parsed.answer.includes('devolução')
  ) {
    if (!parsed.answer.includes('não')) {
      console.log('Resposta perigosa sobre devolução');
    }
  }

  return parsed;
}
