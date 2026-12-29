# Contract: Ingestion changes

Shapes: [data-model.md](../data-model.md). The service's `openapi.json` is regenerated from code.

| Method | Path | Change |
|--------|------|--------|
| POST | `/uploads/{file_type}?mode=merge\|replace` | `file_type` gains `conversations` and `agents`; same `UploadSummary` and 422 `Problem` as today |
| GET | `/conversations` | New. All stored conversations: `[{call_id, steps: [str], objection_raised: bool, transcript}]` |
| GET | `/agents` | New. All stored agents: `[{agent_id, name, type}]` |

Required columns: conversations `call_id, steps, objection_raised, transcript`; agents
`agent_id, name, type`. A file missing a required column is rejected whole (422) with
`details.missing_columns`, as today. Replace clears only that file type's table.
