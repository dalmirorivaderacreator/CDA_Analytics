"""MODULE 3 - Poka-Yoke design (D5) and Hacker Ethical Auditor / provocation test (D6)."""
from app import telemetry
from app.schemas.poka_yoke import (
    HackerAudit,
    PokaYokeDesign,
    PokaYokeRequest,
    PokaYokeResponse,
)
from app.services.groq_service import GroqService, GroqServiceError, parse_llm_output

D5_SYSTEM_PROMPT = """You are a Poka-Yoke (error-proofing) engineer (8D step D5).
Design physical, logical or procedural constraints that make the described failure IMPOSSIBLE to repeat
(prevention by design, not by reminders, training or 'be more careful').
Cover all three legs of the root cause where possible (technical_occurrence, detection_escape, management_system_failure).
Use ONLY the facts given; do not invent equipment or systems that are not implied.

Respond ONLY with a JSON object:
{"safeguards": [
  {"safeguard_id": 1, "type": "physical|logical|procedural",
   "addresses_leg": "technical_occurrence|detection_escape|management_system_failure",
   "title": "...", "description": "...", "why_failure_becomes_impossible": "..."}
]}
Provide 1 to 6 safeguards with sequential safeguard_id starting at 1."""

D6_SYSTEM_PROMPT = """You are an Ethical Hacker acting as Devil's Advocate auditor (8D step D6).
Destructively criticize the proposed Poka-Yoke safeguards: find human, logical, procedural and
edge-case loopholes (bypasses, workarounds, shortcuts under pressure, failure of the safeguard itself).
Then write a step-by-step 'Rabbit Part Test' (Provocation Test) protocol to intentionally try to force the
failure in the field, to prove the safeguard holds. Tests must be safe to run (include safety precautions and abort criteria).

Respond ONLY with a JSON object:
{"loopholes": [{"safeguard_id": 1, "loophole": "...", "exploit_scenario": "...", "severity": "low|medium|high|critical"}],
 "rabbit_part_test": {"objective": "...", "safety_precautions": ["..."],
   "steps": [{"step_number": 1, "safeguard_id": 1, "action": "...", "expected_safe_outcome": "...", "failure_indicator": "..."}],
   "abort_criteria": "..."}}"""


async def run_poka_yoke(req: PokaYokeRequest, service: GroqService) -> PokaYokeResponse:
    rc = req.root_cause.model_dump_json(indent=2)
    context = f"INCIDENT:\n{req.incident_description}\n\nROOT CAUSE (3 legs):\n{rc}"

    # D5 - design
    d5_raw = await service.complete_json(
        system_prompt=D5_SYSTEM_PROMPT,
        user_prompt=f"{context}\n\nRespond in JSON.",
        purpose="D5_design",
    )
    design = parse_llm_output(PokaYokeDesign, d5_raw)

    # D6 - adversarial audit of the D5 output
    d6_raw = await service.complete_json(
        system_prompt=D6_SYSTEM_PROMPT,
        user_prompt=(
            f"{context}\n\nPROPOSED POKA-YOKE:\n{design.model_dump_json(indent=2)}\n\nRespond in JSON."
        ),
        purpose="D6_audit",
    )
    audit = parse_llm_output(HackerAudit, d6_raw)

    # Guard against the auditor referencing safeguards that do not exist.
    valid_ids = {s.safeguard_id for s in design.safeguards}
    refs = [lh.safeguard_id for lh in audit.loopholes] + [
        s.safeguard_id for s in audit.rabbit_part_test.steps
    ]
    if any(r not in valid_ids for r in refs):
        telemetry.mark_last_call("semantic_violation")
        raise GroqServiceError(
            502, "Auditor referenced an unknown safeguard_id; please retry.", "semantic_violation"
        )

    return PokaYokeResponse(safeguards=design.safeguards, hacker_audit=audit)
