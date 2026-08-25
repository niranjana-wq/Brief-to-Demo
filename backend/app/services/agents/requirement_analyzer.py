"""Agent 1 — Requirement Analyzer.

Turns the raw requirement text (+ optional attached file content) into a
structured intent summary, including the agent identity fields the rest of
the pipeline and the frontend need (agentName/agentTagline/inputLabel).
This summary itself is internal only — never shown to the client.
"""

from app.services.gemini_client import GeminiCallResult, call_gemini, parse_json_response

PROMPT_TEMPLATE = """You are analyzing a business requirement submitted to a B2B "instant demo" tool.

Requirement text:
{requirement_text}

{attachment_block}

Summarize this as JSON only, no markdown fences, matching exactly:
{{"agent_name": "short product-style name for the resulting agent, e.g. 'Ticket Router'", "agent_tagline": "one sentence, under 12 words", "input_label": "plural noun for incoming items, e.g. 'Support Tickets'", "domain": "short label, e.g. 'support ticket routing'", "goal": "one sentence, what the agent should accomplish", "key_signals": ["up to 5 short phrases describing what data/fields matter"]}}
"""


async def analyze_requirement(
    requirement_text: str, attachment_text: str | None
) -> tuple[dict, GeminiCallResult]:
    attachment_block = (
        f"Attached document notes:\n{attachment_text}" if attachment_text else "(no attachment)"
    )
    prompt = PROMPT_TEMPLATE.format(requirement_text=requirement_text, attachment_block=attachment_block)
    result = await call_gemini(prompt, agent_name="requirement_analyzer", estimated_tokens=600)
    return parse_json_response(result.text), result
