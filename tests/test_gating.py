import pytest

from app.engine.diagnosis import MatrixIncompleteError, validate_matrix_completeness
from app.schemas.matrix import MatrixIsIsNotInput

URL = "/api/v1/diagnosis/analyze"

COMPLETE = {
    "incident_description": "Weld defects on line 3",
    "is_what": "Porosity in weld seams",
    "is_not_what": "Other seam types are clean",
    "is_where": "Line 3, station 4",
    "is_not_where": "Lines 1 and 2",
    "is_when": "Night shift, since Monday",
    "is_not_when": "Day shift",
    "is_how_much": "12% of units",
    "is_not_how_much": "No customer returns yet",
}

LLM_OK = {
    "technical_occurrence": {"statement": "Shielding gas flow drops", "supporting_evidence": ["Line 3 only"]},
    "detection_escape": {"statement": "No in-line gas sensor", "supporting_evidence": ["12% reached packing"]},
    "management_system_failure": {"statement": "No night-shift gas check standard", "supporting_evidence": ["Night shift only"]},
}


def test_missing_where_is_not_returns_422_without_calling_groq(client, fake_groq):
    payload = {**COMPLETE, "is_not_where": ""}
    r = client.post(URL, json=payload)

    assert r.status_code == 422
    detail = r.json()["detail"]
    assert detail["error"] == "MATRIX_INCOMPLETE"
    assert detail["missing_fields"] == ["is_not_where"]
    assert "Dimension 'WHERE' requires both 'IS' and 'IS_NOT' entries." in detail["message"]
    assert fake_groq.calls == []  # Groq never invoked


def test_omitted_and_whitespace_fields_are_rejected(client, fake_groq):
    payload = {k: v for k, v in COMPLETE.items() if k != "is_what"}
    payload["is_when"] = "   "
    r = client.post(URL, json=payload)

    assert r.status_code == 422
    assert set(r.json()["detail"]["missing_fields"]) == {"is_what", "is_when"}
    assert fake_groq.calls == []


def test_empty_body_lists_all_eight_fields(client, fake_groq):
    r = client.post(URL, json={})
    assert r.status_code == 422
    assert len(r.json()["detail"]["missing_fields"]) == 8
    assert fake_groq.calls == []


def test_complete_matrix_reaches_groq_and_returns_root_cause(client, fake_groq):
    fake_groq.responses.append(LLM_OK)
    r = client.post(URL, json=COMPLETE)

    assert r.status_code == 200
    body = r.json()
    assert body["phase"] == "D2_D4_DIAGNOSIS"
    assert body["root_cause"]["technical_occurrence"]["statement"]
    assert len(fake_groq.calls) == 1


def test_malformed_llm_output_is_502(client, fake_groq):
    fake_groq.responses.append({"technical_occurrence": {"statement": "x"}})
    r = client.post(URL, json=COMPLETE)
    assert r.status_code == 502


def test_validator_message_matches_spec():
    m = MatrixIsIsNotInput(**{**COMPLETE, "is_not_what": ""})
    with pytest.raises(ValueError, match="Dimension 'WHAT' requires both 'IS' and 'IS_NOT' entries."):
        validate_matrix_completeness(m)


def test_validator_passes_on_complete_matrix():
    validate_matrix_completeness(MatrixIsIsNotInput(**COMPLETE))


def test_validator_error_type():
    with pytest.raises(MatrixIncompleteError):
        validate_matrix_completeness(MatrixIsIsNotInput())
