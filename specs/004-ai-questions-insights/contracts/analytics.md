# Contract: Analytics changes

Shapes are in [data-model.md](../data-model.md). Analytics stays stateless: every answer is
computed from Ingestion data per request.

| Method | Path | Returns / behaviour |
|--------|------|---------------------|
| GET | `/query/options` | `QueryOptions`: allowed metrics, groupings, known campaigns, channels, locations and agents, agent types, outcomes, data date range, 3 example questions, and the Ask page's ready-made questions (`quick_questions`, up to 6, examples first; `question_groups`, 7 topics, 42 questions; FR-306a). Works with no data (empty lists, `data_range` null) |
| POST | `/query` | Body `StructuredQuestion`; returns `QueryAnswer`. 422 `Problem` naming the field for an unknown metric, grouping, filter key or a `limit` out of 1–50. No matching calls returns 200 with `has_rows: false` and `empty_message` naming the data's date range |
| GET | `/calls/{call_id}/history` | Unchanged, plus `has_conversation: bool` |

Rules (R2 to R4):

- **Same definitions**: every figure uses the same definition as the Dashboard, Spend and
  Agents pages. For the same filters, `POST /query` returns the same value as those pages.
  This is tested against them and against `tests/query_reference.py`.
- **Version mode**: `latest` keeps one version per call (the newest `updated_at`); `all`
  counts every version.
- **Rates**: each rate carries numerator, denominator, `denominator_label` and the shared
  confidence badge. Not qualified and unanswered calls stay in denominators out of calls.
- **Spend**: spend-based metrics use daily budget × days in the period. Rows grouped by agent,
  agent type or outcome get `value: null` and a note.
- **Errors**: 502 `Problem` naming "Ingestion" when Ingestion can't be reached, as on the other
  routes.
