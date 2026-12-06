"""MODULE 4 - Cognitive closure & Yokoten (D7/D8): chunk mapping."""
from app.schemas.yokoten import YokotenRequest, YokotenResponse
from app.services.groq_service import GroqService, parse_llm_output

SYSTEM_PROMPT = """You institutionalize learning (8D steps D7/D8) using chunk mapping and Yokoten (horizontal deployment).
Synthesize the entire autopsied case into a relational concept map, then propose where else
(other plants, lines, units, teams) the same failure could recur and what to deploy there.

RULES:
- Use ONLY facts from the case file. Do not invent data.
- concept_map.nodes: 6-14 short 'chunks'. Each has unique 'id' (e.g. "n1"), 'label', and 'category' in
  incident|symptom|cause|control_gap|policy_gap|safeguard|lesson.
- concept_map.edges: relations between chunks; 'source' and 'target' MUST be ids of nodes you defined.
  'relation' is a short verb phrase (e.g. "causes", "escaped because of", "prevented by").
- lessons_learned: concise institutional lessons.
- horizontal_deployments: each with target_unit, action, rationale, priority (low|medium|high).

Respond ONLY with a JSON object:
{"concept_map": {"nodes": [...], "edges": [...]}, "lessons_learned": ["..."], "horizontal_deployments": [...]}"""


async def run_yokoten(req: YokotenRequest, service: GroqService) -> YokotenResponse:
    case_file = req.model_dump_json(indent=2, exclude_none=True)
    data = await service.complete_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=f"CASE FILE (respond in JSON):\n{case_file}",
        purpose="D7_concept_map",
    )
    return parse_llm_output(YokotenResponse, {"phase": "D7_D8_YOKOTEN", **data})
