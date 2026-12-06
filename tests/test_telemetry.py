"""Telemetry contract tests: what the analytics layer depends on."""
import uuid

import groq
import httpx
import pytest

from tests.conftest import query_db

CONTAINMENT = "/api/v1/crisis/containment"
DIAGNOSIS = "/api/v1/diagnosis/analyze"

ACTIONS = {
    "provisional_actions": [
        {"title": f"A{i}", "execution_steps": "1. do it"} for i in range(1, 4)
    ]
}
MATRIX = {
    "incident_description": "Weld defects on line 3",
    "is_what": "Porosity",
    "is_not_what": "Other seams",
    "is_where": "Line 3",
    "is_not_where": "Line 1",
    "is_when": "Night",
    "is_not_when": "Day",
    "is_how_much": "12%",
    "is_not_how_much": "No returns",
}
INCIDENT = {"description": "Production line 3 is leaking coolant onto the floor"}


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    async def _instant(_):
        return None

    monkeypatch.setattr("app.services.groq_service.asyncio.sleep", _instant)


def _rate_limit_error() -> groq.RateLimitError:
    resp = httpx.Response(429, request=httpx.Request("POST", "http://x"))
    return groq.RateLimitError("rate limited", response=resp, body=None)


def test_success_records_case_request_and_llm_call(client_with_service):
    client, _ = client_with_service([ACTIONS])
    case_id = str(uuid.uuid4())
    with client as c:
        r = c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id, "X-Client": "ui"})

    assert r.status_code == 200
    assert r.headers["X-Case-Id"] == case_id
    assert query_db("select channel from cases where case_id=?", (case_id,)) == [("ui",)]
    assert query_db(
        "select phase, http_status from api_requests where case_id=?", (case_id,)
    ) == [("D3_CONTAINMENT", 200)]
    (call,) = query_db(
        "select purpose, outcome, attempts, prompt_tokens, completion_tokens, total_tokens, latency_ms "
        "from llm_calls where case_id=?",
        (case_id,),
    )
    assert call[:6] == ("D3_containment", "success", 1, 120, 80, 200)
    assert call[6] >= 0


def test_case_id_is_generated_when_missing_or_invalid(client_with_service):
    client, _ = client_with_service([ACTIONS, ACTIONS])
    with client as c:
        r1 = c.post(CONTAINMENT, json=INCIDENT)
        r2 = c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": "not-a-uuid"})
    for r in (r1, r2):
        uuid.UUID(r.headers["X-Case-Id"])  # valid UUID generated server-side
    assert r1.headers["X-Case-Id"] != r2.headers["X-Case-Id"]


def test_two_phases_share_one_case(client_with_service):
    rc = {
        "technical_occurrence": {"statement": "s", "supporting_evidence": []},
        "detection_escape": {"statement": "s", "supporting_evidence": []},
        "management_system_failure": {"statement": "s", "supporting_evidence": []},
    }
    client, _ = client_with_service([ACTIONS, rc])
    case_id = str(uuid.uuid4())
    with client as c:
        c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id})
        c.post(DIAGNOSIS, json=MATRIX, headers={"X-Case-Id": case_id})
    assert query_db("select count(*) from cases where case_id=?", (case_id,)) == [(1,)]
    phases = query_db("select phase from api_requests where case_id=? order by id", (case_id,))
    assert phases == [("D3_CONTAINMENT",), ("D2_D4_DIAGNOSIS",)]


def test_gate_rejection_is_recorded_without_llm_call(client_with_service):
    client, sdk = client_with_service([])
    case_id = str(uuid.uuid4())
    with client as c:
        r = c.post(
            DIAGNOSIS, json={**MATRIX, "is_not_where": ""}, headers={"X-Case-Id": case_id}
        )
    assert r.status_code == 422
    assert sdk.calls == 0
    assert query_db(
        "select passed, n_missing, missing_fields from gate_checks where case_id=?", (case_id,)
    ) == [(0, 1, '["is_not_where"]')]
    assert query_db("select count(*) from llm_calls where case_id=?", (case_id,)) == [(0,)]
    assert query_db("select http_status from api_requests where case_id=?", (case_id,)) == [(422,)]


def test_retry_then_success_counts_attempts(client_with_service):
    client, sdk = client_with_service([_rate_limit_error(), ACTIONS], max_retries=2)
    case_id = str(uuid.uuid4())
    with client as c:
        r = c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id})
    assert r.status_code == 200 and sdk.calls == 2
    assert query_db("select outcome, attempts from llm_calls where case_id=?", (case_id,)) == [
        ("success", 2)
    ]


def test_exhausted_rate_limit_is_recorded_as_failure(client_with_service):
    client, _ = client_with_service([_rate_limit_error(), _rate_limit_error()], max_retries=1)
    case_id = str(uuid.uuid4())
    with client as c:
        r = c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id})
    assert r.status_code == 429
    assert query_db(
        "select outcome, attempts, http_status from llm_calls where case_id=?", (case_id,)
    ) == [("rate_limited", 2, 429)]
    assert query_db("select http_status from api_requests where case_id=?", (case_id,)) == [(429,)]


def test_schema_violation_reclassifies_the_call(client_with_service):
    client, _ = client_with_service([{"provisional_actions": ACTIONS["provisional_actions"][:2]}])
    case_id = str(uuid.uuid4())
    with client as c:
        r = c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id})
    assert r.status_code == 502
    assert query_db("select outcome from llm_calls where case_id=?", (case_id,)) == [
        ("schema_violation",)
    ]


def test_payloads_stay_out_of_analytics_tables(client_with_service):
    """Privacy by design: incident text is only in phase_records, never in telemetry tables."""
    client, _ = client_with_service([ACTIONS])
    case_id = str(uuid.uuid4())
    with client as c:
        c.post(CONTAINMENT, json=INCIDENT, headers={"X-Case-Id": case_id})
    for table in ("cases", "api_requests", "llm_calls", "gate_checks"):
        cols = [row[1] for row in query_db(f"pragma table_info({table})")]
        assert not {"request", "response", "description", "payload"} & set(cols), table
