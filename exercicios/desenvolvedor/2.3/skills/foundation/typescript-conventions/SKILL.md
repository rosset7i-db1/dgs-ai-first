# SKILL: foundation/typescript-conventions

## Frase de ativacao
Use esta skill quando o pedido envolver geracao ou refatoracao de codigo TypeScript no projeto NovaTech Assistant.

## Contexto
Esta skill define convencoes minimas para garantir consistencia de codigo em Azure Functions, servicos de RAG e componentes React. Toda skill de Domain e Artifact depende destas regras.

## Regras prescritivas
1. Use TypeScript estrito: nao introduza `any`; prefira tipos explicitos e `unknown` com narrowing.
2. Valide entradas externas com Zod antes de usar dados em logica de negocio.
3. Prefira funcoes pequenas com retorno tipado; evite funcoes com efeitos colaterais nao documentados.
4. Use imports absolutos consistentes com o projeto (ou relativos curtos) e sem imports nao utilizados.
5. Nunca use `console.log` em codigo de producao; use logger estruturado do projeto.
6. Trate erros de forma explicita e converta para erros de dominio/infra com metadados.
7. Nomeie arquivos por responsabilidade (`handler.ts`, `validator.ts`, `service.ts`, `types.ts`).
8. Exporte apenas o necessario; evite exports em massa sem criterio.

## DO - Exemplo correto
```ts
import { z } from "zod";

const requestSchema = z.object({
  question: z.string().trim().min(5).max(1000)
});

type RequestBody = z.infer<typeof requestSchema>;

export function parseRequestBody(payload: unknown): RequestBody {
  return requestSchema.parse(payload);
}
```

## DON'T - Exemplo incorreto
```ts
export function parseRequestBody(payload: any) {
  if (!payload.question) {
    console.log("invalid payload");
  }
  return payload;
}
```

Problemas no exemplo incorreto:
- Usa `any` e perde seguranca de tipo.
- Nao valida formato/tamanho da pergunta.
- Usa `console.log` em vez de logger estruturado.
- Retorna payload invalido sem falhar cedo.

## Anti-padroes comuns de LLM (evitar)
- Criar helpers genericos sem responsabilidade clara.
- Retornar `toBeDefined` como validacao principal em testes.
- Capturar erro com `catch (e) {}` e ignorar contexto.
- Duplicar schemas Zod em multiplos arquivos em vez de reutilizar.
- Misturar validacao de entrada com chamada de infraestrutura no mesmo metodo.

## Checklist rapido antes de finalizar
- Ha `any` introduzido? Se sim, substituir.
- Entradas HTTP/externas estao validadas por schema?
- O retorno publico esta tipado e documentado?
- Logs seguem padrao estruturado e sem segredos?
- O codigo esta em arquivo/pasta corretos da arquitetura?
