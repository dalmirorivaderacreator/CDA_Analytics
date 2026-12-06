URL = "/api/v1/crisis/containment"

ACTIONS = [
    {"title": "Isolate line", "execution_steps": "1. Stop feed. 2. Lock out."},
    {"title": "Quarantine WIP", "execution_steps": "1. Tag units. 2. Move to hold area."},
    {"title": "Notify on-call", "execution_steps": "1. Page supervisor. 2. Open bridge."},
]


def test_containment_returns_exactly_three_actions(client, fake_groq):
    # LLM-supplied ids are ignored; Python numbers them 1..3.
    fake_groq.responses.append(
        {"provisional_actions": [{**a, "action_id": 99} for a in ACTIONS]}
    )
    r = client.post(URL, json={"description": "Production line 3 is leaking coolant"})

    assert r.status_code == 200
    body = r.json()
    assert body["phase"] == "D3_CONTAINMENT"
    assert body["target_stabilization_time_minutes"] == 15
    assert [a["action_id"] for a in body["provisional_actions"]] == [1, 2, 3]
    assert len(fake_groq.calls) == 1


def test_containment_rejects_wrong_action_count(client, fake_groq):
    fake_groq.responses.append({"provisional_actions": ACTIONS[:2]})
    r = client.post(URL, json={"description": "Production line 3 is leaking coolant"})
    assert r.status_code == 502


def test_short_description_is_422_and_no_llm_call(client, fake_groq):
    r = client.post(URL, json={"description": "short"})
    assert r.status_code == 422
    assert fake_groq.calls == []


def test_prompt_forbids_root_cause_analysis(client, fake_groq):
    fake_groq.responses.append({"provisional_actions": ACTIONS})
    client.post(URL, json={"description": "Database cluster down, orders failing"})
    assert "Do NOT perform root cause analysis" in fake_groq.calls[0]["system"]
