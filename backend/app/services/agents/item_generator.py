"""Agent 4 — Item Generator.

Takes modules + categories and generates exactly 6 realistic example items,
distributed across both, each with a confidence score and short reasoning —
these are the records shown in the demo's live preview.
"""

import json

from app.services.gemini_client import GeminiCallResult, call_gemini, parse_json_response

PROMPT_TEMPLATE = """Business intent:
{intent_json}

Modules:
{modules_json}

Categories:
{categories_json}

Generate exactly 6 realistic example items for this demo. Distribute them \
across the categories and modules above sensibly. Each item needs a short \
title (under 8 words), one realistic content example (under 22 words), a \
category, a module, a confidence integer between 78 and 99 (varied across \
items), and a short reasoning (under 14 words) for why the agent chose \
that category.

Respond with ONLY valid JSON, no markdown fences, matching exactly:
{{"items": [{{"title": "...", "content": "...", "category_name": "must match a category name above", "module_title": "must match a module title above", "confidence": 90, "reasoning": "..."}}]}}
"""


async def generate_items(
    intent: dict, modules: list[dict], categories: list[dict]
) -> tuple[dict, GeminiCallResult]:
    prompt = PROMPT_TEMPLATE.format(
        intent_json=json.dumps(intent),
        modules_json=json.dumps(modules),
        categories_json=json.dumps(categories),
    )
    result = await call_gemini(prompt, agent_name="item_generator", estimated_tokens=700)
    return parse_json_response(result.text), result
