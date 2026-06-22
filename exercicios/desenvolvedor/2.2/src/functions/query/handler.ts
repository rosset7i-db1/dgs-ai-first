import { app, HttpRequest, HttpResponseInit, InvocationContext } from "@azure/functions";
import { queryRequestSchema } from "./validator";

export async function queryHandler(request: HttpRequest, context: InvocationContext): Promise<HttpResponseInit> {
    if (request.method !== "POST") {
        return {
            status: 405,
            jsonBody: {
                error: "Method Not Allowed",
                message: "Use POST /api/query"
            }
        };
    }

    let rawBody: unknown;
    try {
        rawBody = await request.json();
    } catch {
        return {
            status: 400,
            jsonBody: {
                error: "Invalid JSON body",
                details: ["Request body must be valid JSON"]
            }
        };
    }

    const parsed = queryRequestSchema.safeParse(rawBody);
    if (!parsed.success) {
        return {
            status: 400,
            jsonBody: {
                error: "Validation failed",
                details: parsed.error.issues.map((issue) => ({
                    path: issue.path.join("."),
                    message: issue.message
                }))
            }
        };
    }

    context.log("query endpoint accepted request", {
        conversationId: parsed.data.conversationId ?? null
    });

    return {
        status: 202,
        jsonBody: {
            status: "accepted",
            message: "Request validated and queued for retrieval/completion pipeline",
            source_document: "pending"
        }
    };
}

app.http("query", {
    methods: ["POST"],
    authLevel: "function",
    route: "query",
    handler: queryHandler
});
