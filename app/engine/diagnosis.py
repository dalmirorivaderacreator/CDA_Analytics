"""MODULE 2 - IS / IS NOT matrix gate + 3-legged root cause (D2/D4)."""
from app.schemas.matrix import DiagnosisResponse, MatrixIsIsNotInput, RootCause3Legged
from app.services.groq_service import GroqService, parse_llm_output

# (dimension label, IS field, IS NOT field)
_DIMENSIONS = [
    ("WHAT", "is_what", "is_not_what"),
    ("WHERE", "is_where", "is_not_where"),
    ("WHEN", "is_when", "is_not_when"),
    ("HOW MUCH", "is_how_much", "is_not_how_much"),
]


class MatrixIncompleteError(ValueError):
    """Poka-Yoke gate failure. `missing_fields` lists every empty field."""

    def __init__(self, message: str, missing_fields: list[str]):
        super().__init__(message)
        self.missing_fields = missing_fields


def validate_matrix_completeness(data: MatrixIsIsNotInput) -> None:
    """Gate: all 4 dimensions need BOTH 'IS' and 'IS NOT'. Pure Python, no LLM call."""
    messages: list[str] = []
    missing: list[str] = []
    for label, is_f, not_f in _DIMENSIONS:
        gaps = [f for f in (is_f, not_f) if not (getattr(data, f) or "").strip()]
        if gaps:
            missing.extend(gaps)
            messages.append(f"Dimension '{label}' requires both 'IS' and 'IS_NOT' entries.")
    if missing:
        raise MatrixIncompleteError(
            " ".join(messages) + f" Missing: {', '.join(missing)}.", missing
        )


SYSTEM_PROMPT = """You are a root cause analyst applying the IS / IS NOT method and 3-legged root cause analysis (8D, steps D2 and D4).

ANTI-HALLUCINATION RULES:
- Use ONLY facts present in the operator's IS / IS NOT matrix. Do not invent data, systems, people or measurements.
- Reason from the DISTINCTIONS between IS and IS NOT.
- If the matrix does not support a conclusion for a leg, say so explicitly in that leg's statement.

Break the root cause into exactly three legs:
1. technical_occurrence: physical/logical mechanism of the failure.
2. detection_escape: why the existing control/firewall missed it.
3. management_system_failure: organizational policy/standard gap.

Respond ONLY with a JSON object of this exact shape (each leg has a statement and evidence quoted from the matrix):
{"technical_occurrence": {"statement": "...", "supporting_evidence": ["..."]},
 "detection_escape": {"statement": "...", "supporting_evidence": ["..."]},
 "management_system_failure": {"statement": "...", "supporting_evidence": ["..."]}}"""


def _render_matrix(m: MatrixIsIsNotInput) -> str:
    lines = [f"Incident: {m.incident_description or '(not provided)'}", ""]
    for label, is_f, not_f in _DIMENSIONS:
        lines.append(f"{label}:\n  IS: {getattr(m, is_f)}\n  IS NOT: {getattr(m, not_f)}")
    return "\n".join(lines)


async def run_diagnosis(matrix: MatrixIsIsNotInput, service: GroqService) -> DiagnosisResponse:
    # POKA-YOKE GATE: must pass before ANY LLM call is made.
    validate_matrix_completeness(matrix)

    data = await service.complete_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=f"IS / IS NOT MATRIX (respond in JSON):\n{_render_matrix(matrix)}",
        purpose="D4_root_cause",
    )
    root_cause = parse_llm_output(RootCause3Legged, data)
    return DiagnosisResponse(matrix=matrix, root_cause=root_cause)
