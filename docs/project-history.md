# Project history and MVP reference

## Timeline

1. **Specification.** Started from an architecture brief: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Groq, four domain modules and strict validation rules.
2. **Backend build.** Configuration → schemas → Groq service → engine modules → endpoints → `main.py` → persistence → tests → README.
3. **Location.** `/home` was not writable, so the project lives in `/home/dalmiro/cda_backend`.
4. **First tests.** 12 tests passing with a fake LLM service (no network, no key).
5. **Detour to Anthropic (reverted).** The project was briefly migrated to another provider and then moved back to Groq; no references remain.
6. **Real Groq run.** `llama-3.3-70b-versatile` returned 404 for the account, so the default became `openai/gpt-oss-120b`. The free-tier rate limit (429) appeared on the last phase.
7. **Test console.** Single-page UI served by the backend, tested in a real browser against real Groq.
8. **Analytics engineering conversion.** Telemetry, DuckDB warehouse, dbt project, synthetic data, dashboard, CI, English documentation (this repository state).

## Domain modules

| Phase | Endpoint | Behaviour | Python-side controls |
|---|---|---|---|
| D3 | `POST /api/v1/crisis/containment` | Exactly 3 provisional actions executable in under 15 minutes; no root-cause speculation | Schema requires 3 actions; ids 1–3 assigned by Python; otherwise 502 |
| D2/D4 | `POST /api/v1/diagnosis/analyze` | IS / IS NOT matrix (what, where, when, how much) → three-leg root cause (technical occurrence, detection escape, management-system failure) | Gate before the LLM (422 `MATRIX_INCOMPLETE`) |
| D5/D6 | `POST /api/v1/poka-yoke/design` | 1–6 safeguards, then an adversarial audit with loopholes and a Rabbit Part Test protocol | Unknown `safeguard_id` → 502 (`semantic_violation`) |
| D7/D8 | `POST /api/v1/yokoten/closure` | Concept map plus horizontal deployments and lessons | Unique node ids, edges only to existing nodes, else 502 |

Example gate rejection:

```json
{"detail": {"error": "MATRIX_INCOMPLETE",
            "message": "Dimension 'WHERE' requires both 'IS' and 'IS_NOT' entries. Missing: is_not_where.",
            "missing_fields": ["is_not_where"],
            "action_required": "Operator must provide the missing IS / IS NOT entries."}}
```

## LLM service

`groq.AsyncGroq` with `response_format={"type": "json_object"}`, temperature 0.0–0.2 (default 0.1), bounded retries with exponential backoff on rate limits, connection errors and 5xx. HTTP mapping: 429 exhausted rate limit, 503 no connection or no key, 502 invalid response or provider error. Output is always re-validated against Pydantic schemas. The service is injectable, so tests replace it.

## Configuration

`GROQ_API_KEY`, `GROQ_MODEL` (default `openai/gpt-oss-120b`), `GROQ_TEMPERATURE`, `GROQ_TIMEOUT_SECONDS`, `GROQ_MAX_RETRIES`, `DB_URL`, `CORS_ORIGINS`. Port 8000 was occupied on the development machine, so 8765 is used.

## Deviations from the original specification

| Topic | Specification | Reality | Reason |
|---|---|---|---|
| Model | `llama-3.3-70b-versatile` | `openai/gpt-oss-120b` | 404 on the account used |
| Endpoints | three endpoint files | Yokoten lives in `endpoints_poka_yoke.py`; `db.py` and the console added | Cover module 4, persistence, manual testing |
| Matrix fields | no default | default `""` | The gate returns a clear field-level 422 instead of a generic schema error |
| Action numbering | from the LLM | from Python | Guarantees ids 1–3 |

## Known limitations and risks

1. **The model can invent facts.** In one run the detection-escape leg claimed inspection runs "mainly on day shift", which the matrix did not say. Mitigation pending: require evidence to be literal quotes from the matrix and verify in Python.
2. **Language.** With a Spanish incident the model answered with English headings; prompts should say "answer in the language of the input".
3. **Free-tier rate limits** make chained calls return 429; the UI retries, API clients must too.
4. **Latency.** Reasoning models range from ~2 s (containment) to ~34 s (Yokoten); measure D3 under real load.
5. **No authentication**, open CORS: local development only.
6. **Key hygiene.** The Groq key was shared in a chat session; rotate it if a card is ever attached.

## Suggested next steps

Evidence-grounding check · answer-in-input-language prompts · case read endpoints · authentication and multi-tenancy · opt-in integration tests against Groq · container, PostgreSQL and secrets management · Alembic migrations · scheduled orchestration of the pipeline.
