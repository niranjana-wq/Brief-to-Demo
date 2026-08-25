"""Agent 2 — Module Decomposer.

Takes the structured intent from the Requirement Analyzer and breaks the
solution into 3-5 distinct functional modules, each with 3-4 requirement
bullets the client can review/edit in the demo dashboard.
"""

import json

from app.services.gemini_client import GeminiCallResult, call_gemini, parse_json_response

PROMPT_TEMPLATE = """Business intent:
{intent_json}

Break this into 3 to 5 distinct functional modules for a demo agent (e.g. \
intake, decision logic, routing/output — whatever genuinely fits this \
specific use case). Each module needs a short title (under 4 words) and 3 \
to 4 concise requirement bullets (under 12 words each).

Respond with ONLY valid JSON, no markdown fences, matching exactly:
{{"modules": [{{"title": "...", "requirements": ["...", "..."]}}]}}
"""


async def decompose_modules(intent: dict) -> tuple[dict, GeminiCallResult]:
    prompt = PROMPT_TEMPLATE.format(intent_json=json.dumps(intent))
    result = await call_gemini(prompt, agent_name="module_decomposer", estimated_tokens=500)
    return parse_json_response(result.text), result
