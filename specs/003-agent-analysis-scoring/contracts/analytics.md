# Contract: Analytics changes

Shapes: [data-model.md](../data-model.md). All `GET`, JSON; 502 `Problem` with
`details.service = "Ingestion"` when Ingestion cannot be reached; 422 on a bad parameter.

| Path | Query | Returns |
|------|-------|---------|
| `/metrics/agents` | `version_mode=latest\|all` | `AgentsView` |
| `/metrics/paths` | `version_mode`, `agent_type=all\|human\|ai` (default all) | `PathsView` |
| `/metrics/scoring` | `version_mode` | `ScoringView` |
| `/scoring/judge-sample` | none (always latest versions) | `[JudgeSampleItem]` (used by the AI service only) |
| `/metrics/summary` | unchanged | `MetricsSummary`; every rate and share gains optional `confidence` |
| `/metrics/spend` | unchanged | `SpendView`; every `Figure` gains optional `confidence` |

Analytics reads Ingestion `GET /call-versions`, `/campaigns`, `/locations`, `/conversations`,
`/agents`. No other values in existing responses change (FR-228).
