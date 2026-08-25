"""Agent 3 — Category Designer.

Takes the intent + the already-designed modules and produces 3-4
routing/outcome categories — a separate dimension from modules; this is
what each example item gets sorted into.
"""

import json

from app.services.gemini_client import GeminiCallResult, call_gemini, parse_json_response

PROMPT_TEMPLATE = """Business intent:
{intent_json}

Modules already designed:
{modules_json}

Design 3 to 4 routing/outcome categories for this agent — a separate \
dimension from the modules above (these are what each example item gets \
sorted into). Each needs a name and a short description (under 8 words).

Respond with ONLY valid JSON, no markdown fences, matching exactly:
{{"categories": [{{"name": "...", "description": "..."}}]}}
"""


async def design_categories(intent: dict, modules: list[dict]) -> tuple[dict, GeminiCallResult]:
    prompt = PROMPT_TEMPLATE.format(intent_json=json.dumps(intent), modules_json=json.dumps(modules))
    result = await call_gemini(prompt, agent_name="category_designer", estimated_tokens=500)
    return parse_json_response(result.text), result
