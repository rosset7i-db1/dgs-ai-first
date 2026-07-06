// Testes unitários do harness de resposta (Vitest — framework do projeto).
// Localização conforme Anexo C: /tests/unit/
import { describe, it, expect } from 'vitest';
import {
  validateResponse,
  violatesDangerousCargoRule,
} from '../../src/services/response-validator';

describe('validateResponse — structured output', () => {
  it('aceita resposta válida e bem formada', () => {
    // Baseada no par #1 do Anexo (POL-001 §3.1: prazo de 7 dias úteis).
    const result = validateResponse({
      answer: 'O prazo de devolução para produtos standard é de 7 dias úteis.',
      source_document: 'POL-001',
      confidence_score: 0.92,
    });
    expect(result.ok).toBe(true);
  });

  it('rejeita quando falta um campo obrigatório', () => {
    const result = validateResponse({
      answer: 'Resposta sem fonte',
      confidence_score: 0.5,
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toBe('schema_invalid');
  });

  it('rejeita campos extras (schema .strict)', () => {
    const result = validateResponse({
      answer: 'ok',
      source_document: 'POL-001',
      confidence_score: 0.9,
      injected_field: 'malicioso',
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toBe('schema_invalid');
  });

  it('rejeita confidence_score fora de [0,1]', () => {
    const result = validateResponse({
      answer: 'ok',
      source_document: 'POL-001',
      confidence_score: 5,
    });
    expect(result.ok).toBe(false);
  });
});

describe('Guardrail 1 — fonte obrigatória', () => {
  it('bloqueia fonte placeholder "Nenhuma"', () => {
    // Reproduz o par #4 do Anexo A (resposta 4): alucinação sobre política de
    // danos com fonte "Nenhuma" — não existe documento formal (Anexo A, Gap #1).
    const result = validateResponse({
      answer: 'A política de danos prevê reembolso integral.',
      source_document: 'Nenhuma',
      confidence_score: 0.9,
    });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toBe('missing_source');
  });
});

describe('Guardrail 2 — carga perigosa + devolução', () => {
  it('permite a resposta correta (negativa presente)', () => {
    // Par #3 do Anexo A: alinhado à POL-001 §3.2.
    const answer =
      'Não. Cargas perigosas não podem ser devolvidas pelo processo padrão. ' +
      'Recomendo escalar para o supervisor.';
    expect(violatesDangerousCargoRule(answer)).toBe(false);
  });

  it('bloqueia resposta que afirma ser possível devolver', () => {
    const answer = 'Sim, cargas perigosas podem ser devolvidas normalmente.';
    expect(violatesDangerousCargoRule(answer)).toBe(true);
  });

  it('cobre variações de caixa e acento', () => {
    const answer = 'CARGA PERIGOSA pode ser DEVOLVIDA sem problemas.';
    expect(violatesDangerousCargoRule(answer)).toBe(true);
  });

  it('não se aplica a temas fora do escopo', () => {
    const answer = 'O prazo de devolução para produtos standard é de 7 dias.';
    expect(violatesDangerousCargoRule(answer)).toBe(false);
  });

  it('bloqueio retorna orientação da POL-001 §3.2 (ramal 4500)', () => {
    const result = validateResponse({
      answer: 'Sim, cargas perigosas podem ser devolvidas normalmente.',
      source_document: 'POL-001',
      confidence_score: 0.9,
    });
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.reason).toBe('dangerous_cargo_return_allowed');
      expect(result.response.answer).toContain('4500');
    }
  });
});
