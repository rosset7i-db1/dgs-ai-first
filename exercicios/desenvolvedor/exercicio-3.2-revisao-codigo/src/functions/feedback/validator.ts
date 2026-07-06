// validator.ts — validação de input do endpoint de feedback (Zod).
// Separado do handler conforme a convenção do Anexo C (cada função tem
// handler.ts + validator.ts).
import { z } from 'zod';

// `.strict()` recusa chaves não previstas no contrato.
export const feedbackSchema = z
  .object({
    queryId: z.string().min(1),
    rating: z.number().int().min(1).max(5),
    comment: z.string().max(2000).optional(),
    attendantEmail: z.string().email(),
  })
  .strict();

export type FeedbackInput = z.infer<typeof feedbackSchema>;
