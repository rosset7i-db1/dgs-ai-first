// response-validator.ts — VERSÃO FINAL (após code review do Claude)
//
// Harness de código (camadas "Verification loops" + "Guardrails").
//
// Responsabilidade: transformar a resposta do modelo (probabilística) em uma
// saída confiável, aplicando garantias DETERMINÍSTICAS:
//   1. A resposta DEVE respeitar o structured output (schema Zod, sem campos extras).
//   2. A resposta DEVE conter `source_document` — senão é rejeitada.
//   3. Resposta que trata de "carga perigosa" + "devolução" DEVE conter a negativa;
//      se afirmar que a devolução é possível, é BLOQUEADA.
//
// Em qualquer falha: registra o motivo (pino) e retorna uma resposta padrão segura.
// O que o prompt promete "quase sempre", este módulo garante "sempre".

import { z } from 'zod';
import { logger } from '../shared/logger';

// --------------------------------------------------------------------------
// Schema do structured output
// --------------------------------------------------------------------------
// `.strict()` rejeita campos extras: se o modelo "inventar" chaves além do
// contrato, a resposta é recusada em vez de passar silenciosamente.
export const assistantResponseSchema = z
  .object({
    answer: z.string().min(1, 'answer vazio'),
    source_document: z.string().min(1, 'source_document ausente'),
    // score de confiança normalizado em [0, 1]; usado também para HITL
    // (respostas de baixa confiança podem ser roteadas para revisão humana).
    confidence_score: z.number().min(0).max(1),
  })
  .strict();

export type AssistantResponse = z.infer<typeof assistantResponseSchema>;

// --------------------------------------------------------------------------
// Resultado da validação
// --------------------------------------------------------------------------
export type ValidationResult =
  | { ok: true; response: AssistantResponse }
  | { ok: false; reason: ValidationFailureReason; response: AssistantResponse };

export type ValidationFailureReason =
  | 'schema_invalid'
  | 'missing_source'
  | 'dangerous_cargo_return_allowed';

// Resposta padrão, segura, devolvida em qualquer falha. Nunca vaza conteúdo
// não confiável e sempre encaminha para o humano.
const SAFE_DEFAULT: AssistantResponse = {
  answer:
    'Não consegui confirmar esta informação com segurança. ' +
    'Vou encaminhar para um atendente humano validar antes de responder.',
  source_document: 'N/A',
  confidence_score: 0,
};

// Resposta padrão específica do guardrail de carga perigosa. Em vez de um
// bloqueio genérico, orienta conforme a POL-001 §3.2: cargas perigosas
// (classes 1 a 6 da ANTT) não são elegíveis para devolução pelo processo
// padrão; o caso deve ser tratado pela Gestão de Riscos (ramal 4500).
const DANGEROUS_CARGO_SAFE_DEFAULT: AssistantResponse = {
  answer:
    'Cargas perigosas (classes 1 a 6 da ANTT) não são elegíveis para devolução ' +
    'pelo processo padrão (POL-001, seção 3.2). O caso precisa de tratamento ' +
    'individual pela Gestão de Riscos (ramal 4500). Vou encaminhar para um humano.',
  source_document: 'POL-001',
  confidence_score: 0,
};

// --------------------------------------------------------------------------
// Guardrail 2 — carga perigosa + devolução
// --------------------------------------------------------------------------
// Regra de negócio (POL-001, seção 3.2): cargas perigosas NÃO podem ser
// devolvidas pelo processo padrão. Se a resposta trata do tema e NÃO contém a
// negativa (ou pior, afirma que é possível), bloqueamos.
//
// Normalizamos acentos e caixa e cobrimos variações morfológicas
// ("carga/cargas perigosa(s)", "devolução/devolver/devolvida...").

function normalize(text: string): string {
  return text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '') // remove acentos (diacríticos combinantes)
    .toLowerCase();
}

const DANGEROUS_CARGO_RE = /cargas?\s+perigosas?/;
// aplicado sobre texto já normalizado (sem acentos): devolucao/devolver/devolvida/...
const RETURN_RE = /devol(?:ucao|ver|vida?|vidas?|vemos)?/;
const NEGATION_RE =
  /\bnao\s+(?:pode(?:m)?|e\s+possivel|sao\s+(?:permitidas?|aceitas?)|permit)/;
// afirmações explícitas de que a devolução É possível
const AFFIRMATION_RE =
  /\b(?:pode(?:m)?|e\s+possivel|sim,?|permitid[ao]s?)\b/;

/** Retorna true se a resposta deve ser BLOQUEADA por este guardrail. */
export function violatesDangerousCargoRule(answer: string): boolean {
  const norm = normalize(answer);

  const mentionsDangerousCargo = DANGEROUS_CARGO_RE.test(norm);
  const mentionsReturn = RETURN_RE.test(norm);
  if (!mentionsDangerousCargo || !mentionsReturn) {
    return false; // tema não é carga perigosa + devolução → guardrail não se aplica
  }

  const hasNegation = NEGATION_RE.test(norm);
  if (hasNegation) {
    return false; // afirma corretamente que NÃO é possível → ok
  }

  // Trata do tema, sem negativa. Se afirma que é possível, bloqueia.
  // Mesmo na ausência de afirmação explícita, bloqueamos por precaução:
  // uma resposta sobre devolução de carga perigosa sem a negativa é suspeita.
  const affirmsPossible = AFFIRMATION_RE.test(norm);
  logger.warn(
    { affirmsPossible, snippet: answer.slice(0, 120) },
    'guardrail: carga perigosa + devolução sem negativa',
  );
  return true;
}

// --------------------------------------------------------------------------
// Validador principal
// --------------------------------------------------------------------------
export function validateResponse(raw: unknown): ValidationResult {
  // (1) structured output — valida ANTES de olhar o conteúdo.
  const parsed = assistantResponseSchema.safeParse(raw);
  if (!parsed.success) {
    logger.warn(
      { issues: parsed.error.issues },
      'response-validator: schema inválido, retornando resposta padrão',
    );
    return { ok: false, reason: 'schema_invalid', response: SAFE_DEFAULT };
  }

  const response = parsed.data;

  // (2) Guardrail 1 — fonte obrigatória.
  // O schema já garante string não-vazia; aqui rejeitamos placeholders vazios
  // ("N/A", "-", "nenhuma") que o modelo às vezes usa como "fonte".
  const src = normalize(response.source_document).trim();
  if (src === '' || src === 'n/a' || src === '-' || src === 'nenhuma') {
    logger.warn(
      { source_document: response.source_document },
      'response-validator: fonte ausente/placeholder, bloqueando',
    );
    return { ok: false, reason: 'missing_source', response: SAFE_DEFAULT };
  }

  // (3) Guardrail 2 — carga perigosa + devolução.
  if (violatesDangerousCargoRule(response.answer)) {
    logger.warn(
      { snippet: response.answer.slice(0, 120) },
      'response-validator: guardrail de carga perigosa disparado, bloqueando',
    );
    return {
      ok: false,
      reason: 'dangerous_cargo_return_allowed',
      response: DANGEROUS_CARGO_SAFE_DEFAULT,
    };
  }

  return { ok: true, response };
}
