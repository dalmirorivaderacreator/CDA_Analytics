"""MODULE 1 - Emergency & Containment (D3): the 'operational tourniquet'."""
from app.schemas.incident import ContainmentPlan, IncidentInput
from app.services.groq_service import GroqService, parse_llm_output

SYSTEM_PROMPT = """You are a Critical Containment Analyst in an industrial/enterprise crisis room.
Goal: give the operator an immediate 'operational tourniquet' that stops damage within 15 minutes.

STRICT RULES:
- Output EXACTLY 3 provisional containment actions, ordered by urgency.
- Do NOT perform root cause analysis, do NOT speculate about causes.
- Actions must be executable in under 15 minutes with typical on-site resources.
- Each action has a short 'title' and concrete, numbered 'execution_steps' (single string).
- Respond ONLY with a JSON object of this exact shape:
{"provisional_actions": [
  {"title": "...", "execution_steps": "..."},
  {"title": "...", "execution_steps": "..."},
  {"title": "...", "execution_steps": "..."}
]}"""


async def run_containment(incident: IncidentInput, service: GroqService) -> ContainmentPlan:
    data = await service.complete_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=f"INCIDENT (respond in JSON):\n{incident.description}",
        purpose="D3_containment",
    )
    actions = data.get("provisional_actions")
    if isinstance(actions, list):
        # Numbering is owned by Python, not the LLM.
        data["provisional_actions"] = [
            {**a, "action_id": i} if isinstance(a, dict) else a
            for i, a in enumerate(actions, start=1)
        ]
    return parse_llm_output(
        ContainmentPlan,
        {
            "phase": "D3_CONTAINMENT",
            "target_stabilization_time_minutes": 15,
            "provisional_actions": data.get("provisional_actions"),
        },
    )
