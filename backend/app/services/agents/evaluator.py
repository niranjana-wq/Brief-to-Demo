"""Agent 5 — Evaluator.

Scores the fully assembled spec server-side. Never trusts or reuses any
score the client might send — this agent is the only source of truth for
eval_overall / eval_coverage / eval_confidence / eval_completeness.
"""

import json

from app.services.gemini_client import GeminiCallResult, call_gemini, parse_json_response

PROMPT_TEMPLATE = """Assess the quality of this generated agent demo spec:
{spec_json}

Score it as JSON only, no markdown fences, matching exactly:
{{"coverage": 0-100 how well the modules cover a real end-to-end workflow, "confidence": 0-100 overall confidence in the categorization quality, "completeness": 0-100 how complete the requirements are, "overall": 0-10 one decimal place, a weighted holistic score}}
"""


async def evaluate_spec(spec: dict) -> tuple[dict, GeminiCallResult]:
    prompt = PROMPT_TEMPLATE.format(spec_json=json.dumps(spec))
    result = await call_gemini(prompt, agent_name="evaluator", estimated_tokens=400)
    return parse_json_response(result.text), result
