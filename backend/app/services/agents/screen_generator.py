"""Screen Generator — one call per module, run in parallel with the other
agents (see pipeline.py) since it only depends on module_decomposer's
output, not on categories/items/evaluation.

Generates a single self-contained HTML+CSS+(vanilla JS) snippet mocking up
a domain-realistic screen for one module — e.g. a live map/driver-assignment
view for a "Dispatch & Routing" module on a food-delivery agent, not a
generic routing dashboard. The model invents its own 2-4 small plausible
example records to populate the mockup — the real items from item_generator
don't exist yet at this point in the pipeline (this agent runs concurrently
with, not after, category_designer/item_generator).

--- RENDERING CONTRACT (security-critical — see schemas/module.py) ---
The returned HTML is UNTRUSTED MODEL OUTPUT. The frontend must render it
only inside a sandboxed iframe via srcdoc, never injected into the main
app's DOM or evaluated in the app's JS context:

    <iframe
      srcdoc="{{ escaped previewHtml }}"
      sandbox="allow-scripts allow-forms"
      style="width:100%; height:100%; border:0;"
    />

Product decision (confirmed, not open): generated screens must be
genuinely interactive, so the sandbox now grants `allow-scripts
allow-forms`. Deliberately still NOT granted: `allow-same-origin` (no
access to the parent's cookies/storage/DOM), `allow-top-navigation` (can't
navigate the real app away), `allow-popups` (can't open new windows). The
generated JS can freely manipulate its own iframe's DOM but has no path
out of that sandbox — which is exactly why the validation below (no
fetch/XHR/WebSocket/EventSource/import/external URL) still matters just as
much as before: `allow-scripts` lets scripts run, it does NOT block
network calls on its own, so those have to be caught here, not by the
sandbox attribute.

--- VALIDATION (this is a strict, validated output format) ---
- Size-capped at MAX_SNIPPET_BYTES.
- Rejects any external reference: `<script src=`, `fetch(`, `XMLHttpRequest`,
  `WebSocket(`, `EventSource(`, any `import` statement, `@import` in CSS, or
  any http(s):// / protocol-relative URL. Inline vanilla JS with real local
  DOM logic (addEventListener, classList, textContent, etc.) is required,
  not just allowed — see PROMPT_TEMPLATE.
- On rejection, retries with a stricter prompt (up to MAX_ATTEMPTS total
  calls). A genuine Gemini/network error on an attempt is treated the same
  as a validation rejection here (retried, not fatal) — the one exception
  is GeminiRateLimitExceeded from our own proactive limiter, which is
  re-raised untouched so it still surfaces as a real 429 upstream instead
  of being silently swallowed into a fallback.
- If every attempt still fails, falls back to a plain, safe, static
  HTML/CSS-only placeholder (no JS, no model content at all) rather than
  failing the whole attempt — one module's preview screen not working
  shouldn't take down the rest of the generated demo.
"""

from __future__ import annotations

import re

from app.core.rate_limiter import GeminiRateLimitExceeded
from app.services.gemini_client import GeminiCallResult, call_gemini

MAX_SNIPPET_BYTES = 28 * 1024  # ~28KB
MAX_ATTEMPTS = 3  # 1 initial + 2 stricter retries

_FORBIDDEN_PATTERNS = [
    re.compile(r"<script[^>]*\bsrc\s*=", re.IGNORECASE),
    re.compile(r"\bfetch\s*\(", re.IGNORECASE),
    re.compile(r"\bXMLHttpRequest\b", re.IGNORECASE),
    re.compile(r"\bWebSocket\s*\(", re.IGNORECASE),
    re.compile(r"\bEventSource\s*\(", re.IGNORECASE),
    re.compile(r"(^|[^.\w])import\s", re.IGNORECASE),
    re.compile(r"@import\s", re.IGNORECASE),
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"//[a-zA-Z0-9][\w-]*(?:\.[a-zA-Z]{2,})+", re.IGNORECASE),  # protocol-relative URLs, e.g. src="//cdn..."
]

PROMPT_TEMPLATE = """You are generating a single self-contained HTML mockup screen for one module of a demo AI agent.

Agent: {agent_name} — {agent_tagline}
Module: {module_title}
Module requirements:
{requirements_bullets}

Design a small, visually convincing, DOMAIN-REALISTIC mockup screen for exactly this module — not a generic dashboard. For example, a "Dispatch & Routing" module for a food-delivery agent should look like a live map / driver-assignment view, not an abstract chart; a "Ticket Queue" module for a support agent should look like an actual ticket list/queue UI. Invent 2 to 4 small plausible example records specific to this module's domain and actually render them in the mockup (realistic-looking names, IDs, statuses — whatever fits the domain).

This screen MUST be genuinely interactive, not just decorative. Include at least one real, working interaction — a tab switch, a filter toggle, an expand/collapse section, or a button that changes displayed state — implemented with plain DOM APIs (addEventListener, classList.toggle/add/remove, textContent, style changes). When someone clicks it, something visible on screen must actually change. Static markup with a `<script>` that does nothing observable is not acceptable output.

Visual theme — MUST match exactly, every module in this demo is shown side by side and they must look like one consistent product, not a random assortment of styles:
- Light theme only: page/card background #ffffff or #f8fafc, primary text #0f172a, secondary/muted text #64748b.
- Base font: system sans-serif stack (e.g. -apple-system, "Segoe UI", Roboto, sans-serif).
- Accent color for buttons/highlights/active states: #14b8a6 (teal), on white text.
- Borders/dividers: #e2e8f0. Rounded corners (6-10px). Generous whitespace, small readable font sizes (13-15px body).
- Never use a dark background for the root container or any large surface — small dark badges/pills are fine if the rest of the screen stays light.

Strict output rules:
- Respond with ONLY the HTML snippet, no markdown fences, no explanation before or after.
- Fully self-contained: one root container element, with all CSS in a single inline <style> tag and your interactive behavior in a single inline <script> tag — both INSIDE the snippet, nothing external.
- NEVER include: <script src="...">, fetch(), XMLHttpRequest, WebSocket(), EventSource(), any `import` statement, @import in CSS, or any http:// / https:// / protocol-relative URL of any kind (no external images, fonts, or scripts — use CSS shapes, emoji, or inline SVG instead of image URLs).
- Keep it under roughly {max_kb}KB of code — a small focused mockup, not a full app.
- The inline <script> tag itself is required, not optional — it just must only ever touch elements inside this snippet, and never make a network call of any kind (the sandbox blocks nothing about network calls on its own — that restriction is enforced by validation, not the sandbox, so treat it as a hard rule regardless).
{strict_suffix}"""

STRICT_SUFFIX = """
This is a retry: your previous attempt was rejected for: {rejection_reason}
Fix that specific issue and re-read the strict output rules above — output ONLY the raw HTML snippet, nothing else.
"""

# Used instead of PROMPT_TEMPLATE when a client asks to change an already-
# generated screen (see edit_screen()/EditScreenRequest) — the model edits
# the existing markup rather than inventing a fresh screen, so a request
# scoped to one module (e.g. "add a date filter") doesn't reshuffle example
# data, layout, or theme that the client already reviewed and liked.
EDIT_PROMPT_TEMPLATE = """You are editing an existing self-contained HTML mockup screen for one module of a demo AI agent.

Agent: {agent_name} — {agent_tagline}
Module: {module_title}
Module requirements:
{requirements_bullets}

Here is the CURRENT screen HTML, exactly as previously generated:
--- CURRENT HTML START ---
{existing_html}
--- CURRENT HTML END ---

Requested change: {edit_instruction}

Apply exactly this change. Preserve everything else about the current screen — same overall layout, color theme, structure, and example data/records — unless the requested change specifically requires touching them. Output the FULL updated HTML snippet (not a diff, not just the changed part).

Visual theme — MUST match exactly, every module in this demo is shown side by side and they must look like one consistent product:
- Light theme only: page/card background #ffffff or #f8fafc, primary text #0f172a, secondary/muted text #64748b.
- Base font: system sans-serif stack (e.g. -apple-system, "Segoe UI", Roboto, sans-serif).
- Accent color for buttons/highlights/active states: #14b8a6 (teal), on white text.
- Borders/dividers: #e2e8f0. Rounded corners (6-10px).
- Never use a dark background for the root container or any large surface.

Strict output rules:
- Respond with ONLY the HTML snippet, no markdown fences, no explanation before or after.
- Fully self-contained: one root container element, with all CSS in a single inline <style> tag and your interactive behavior in a single inline <script> tag — both INSIDE the snippet, nothing external.
- NEVER include: <script src="...">, fetch(), XMLHttpRequest, WebSocket(), EventSource(), any `import` statement, @import in CSS, or any http:// / https:// / protocol-relative URL of any kind.
- Keep it under roughly {max_kb}KB of code.
- Keep the screen genuinely interactive (real DOM-API-driven interaction), same as the current one.
{strict_suffix}"""


def _validate_snippet(html: str) -> str | None:
    """Returns None if the snippet is safe to use, else a short reason."""
    if not html or not html.strip():
        return "empty response"
    size = len(html.encode("utf-8"))
    if size > MAX_SNIPPET_BYTES:
        return f"snippet is {size} bytes, over the {MAX_SNIPPET_BYTES}-byte limit"
    for pattern in _FORBIDDEN_PATTERNS:
        if pattern.search(html):
            return f"contains a forbidden reference matching /{pattern.pattern}/"
    return None


def _extract_html(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:html)?\s*", "", cleaned)
    cleaned = re.sub(r"```\s*$", "", cleaned)
    return cleaned.strip()


def _safe_placeholder(module_title: str) -> str:
    """No JS, no external anything, no model-generated content at all —
    used only when every generation attempt fails validation or keeps
    erroring, so the attempt still completes with something on screen.
    """
    safe_title = module_title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        '<div style="height:100%;min-height:220px;display:flex;align-items:center;'
        'justify-content:center;flex-direction:column;gap:10px;font-family:sans-serif;'
        'background:#f1f5f9;color:#475569;text-align:center;padding:24px;box-sizing:border-box;">'
        '<div style="font-size:32px;">🧩</div>'
        f'<div style="font-weight:700;font-size:15px;color:#0f172a;">{safe_title}</div>'
        '<div style="font-size:12.5px;max-width:280px;">A live preview for this module '
        "couldn't be generated right now.</div>"
        "</div>"
    )


async def generate_screen(
    module_title: str,
    requirements: list[str],
    agent_name: str,
    agent_tagline: str,
    *,
    edit_instruction: str | None = None,
    existing_html: str | None = None,
) -> tuple[dict, GeminiCallResult]:
    """Generates a fresh screen, or — when edit_instruction/existing_html are
    given (see edit_screen() below) — edits the current one in place. On
    exhausted retries: a fresh generation falls back to the safe static
    placeholder (as before); an edit instead falls back to the CURRENT html
    unchanged, since discarding a screen the client already approved just
    because one edit attempt failed would be worse than a no-op.
    """
    requirements_bullets = "\n".join(f"- {r}" for r in requirements) or "- (no specific requirements listed)"
    is_edit = edit_instruction is not None and existing_html is not None

    total_latency_ms = 0
    total_tokens = 0
    rejection_reason: str | None = None

    for attempt in range(MAX_ATTEMPTS):
        strict_suffix = STRICT_SUFFIX.format(rejection_reason=rejection_reason) if attempt > 0 else ""
        if is_edit:
            prompt = EDIT_PROMPT_TEMPLATE.format(
                agent_name=agent_name,
                agent_tagline=agent_tagline,
                module_title=module_title,
                requirements_bullets=requirements_bullets,
                existing_html=existing_html,
                edit_instruction=edit_instruction,
                max_kb=MAX_SNIPPET_BYTES // 1024,
                strict_suffix=strict_suffix,
            )
        else:
            prompt = PROMPT_TEMPLATE.format(
                agent_name=agent_name,
                agent_tagline=agent_tagline,
                module_title=module_title,
                requirements_bullets=requirements_bullets,
                max_kb=MAX_SNIPPET_BYTES // 1024,
                strict_suffix=strict_suffix,
            )

        try:
            result = await call_gemini(prompt, agent_name="screen_generator", estimated_tokens=1800)
        except GeminiRateLimitExceeded:
            raise  # must still surface as a real 429, never silently swallowed
        except Exception as exc:  # noqa: BLE001 — treated as a retryable validation-style failure, not fatal
            rejection_reason = f"Gemini call failed: {exc}"
            continue

        total_latency_ms += result.latency_ms
        total_tokens += result.tokens_used or 0

        html = _extract_html(result.text)
        rejection_reason = _validate_snippet(html)
        if rejection_reason is None:
            meta = GeminiCallResult(text=html, latency_ms=total_latency_ms, tokens_used=total_tokens or None)
            return {"html": html, "used_fallback": False, "rejection_reason": None}, meta

    fallback_html = existing_html if is_edit else _safe_placeholder(module_title)
    meta = GeminiCallResult(text=fallback_html, latency_ms=total_latency_ms, tokens_used=total_tokens or None)
    return {"html": fallback_html, "used_fallback": True, "rejection_reason": rejection_reason}, meta
