# Contract: Ingestion changes

Additive only. Shapes are in [data-model.md](../data-model.md). Errors use `Problem`, as before.

| Method | Path | Returns / behaviour |
|--------|------|---------------------|
| GET | `/data-state` | `DataState`: `{upload_id, uploaded_at}` of the latest finished upload; both null before any upload. Read by the AI service to key saved readings and takeaways (R5) |
| GET | `/call-versions?call_id=X` | New optional `call_id` query parameter: only that call's versions, oldest first; `[]` when unknown. Without it the route is unchanged |
| GET | `/conversations/{call_id}` | One `Conversation`; 404 `Problem` "No conversation data for this call." when none. `call_id` is one path segment (IDs with spaces or slashes are URL-encoded) |

Read by the AI service for call summaries (R10). Nothing here sends data to the AI. The AI
service chooses the fields it puts in a prompt (FR-319).
