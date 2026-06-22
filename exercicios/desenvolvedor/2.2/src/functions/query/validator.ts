import { z } from "zod";

export const queryRequestSchema = z.object({
    question: z.string().trim().min(5).max(1000),
    conversationId: z.string().uuid().optional()
});

export type QueryRequest = z.infer<typeof queryRequestSchema>;

export const queryResponseSchema = z.object({
    answer: z.string(),
    source_document: z.string(),
    confidence: z.number().min(0).max(1),
    warning: z.string().optional()
});

export type QueryResponse = z.infer<typeof queryResponseSchema>;
