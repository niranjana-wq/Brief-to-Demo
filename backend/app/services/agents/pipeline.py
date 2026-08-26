"""Orchestrates the agent pipeline for one POST /attempts call:

    Requirement Analyzer → Module Decomposer
        → ┬─ Category Designer → Item Generator  (sequential chain: item
          │                                        generator needs the
          │                                        real category list)
          └─ Screen Generator × N modules          (parallel with the
                                                     chain above — each
                                                     only needs its own
                                                     module's title/reqs)
        → Evaluator  (last, always: needs the fully-assembled items +
                       categories to score, so it can't join the fan-out)

Category Designer/Item Generator and the N Screen Generator calls all fire
together via asyncio.gather once Module Decomposer's output exists —
that's the actual parallel fan-out. Item Generator and Evaluator each stay
sequential relative to the step before them because of a real data
dependency (item_generator needs real category names to assign items to;
evaluator needs the true final item/category list to score) — flagging
this because it's a deliberate deviation from a fully-flat "everything
after module_decomposer runs at once" fan-out, not an oversight.

Every individual agent call's outcome (success/error/rate_limited/timeout)
is logged to agent_calls via the repository — critical for visibility given
Gemini's free-tier limits, and now more so with up to N+1 calls firing in
a burst. The assembled spec is persisted against the attempt as each stage
completes; modules are persisted before the fan-out so screen_generator's
per-module agent_calls rows (and this module's own preview_html) have a
real module id to attach to.
"""

from __future__ import annotations

import asyncio
import time
from uuid import UUID

from app.core.rate_limiter import GeminiRateLimitExceeded
from app.db import repository
from app.models.agent_call import AgentCallStatus
from app.models.module import Module
from app.services.agents.category_designer import design_categories
from app.services.agents.evaluator import evaluate_spec
from app.services.agents.item_generator import generate_items
from app.services.agents.module_decomposer import decompose_modules
from app.services.agents.requirement_analyzer import analyze_requirement
from app.services.agents.screen_generator import generate_screen
from app.services.gemini_client import is_rate_limit_error

CATEGORY_PALETTE = ["#0d9488", "#4f46e5", "#d97706", "#dc2626"]

# Fallback wait hint for an exhausted-retry Gemini 429: unlike our own
# proactive GeminiRateLimitExceeded (which knows exactly how long until its
# window clears), the raw SDK exception after call_gemini's backoff gives
# no structured retry-after value — this is just a reasonable "try again
# shortly" hint for the Retry-After header, not a measured figure.
EXHAUSTED_RETRY_FALLBACK_SECONDS = 30.0


class PipelineRateLimited(Exception):
    def __init__(self, retry_after_seconds: float):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(f"Gemini rate limit hit, retry after {retry_after_seconds:.0f}s")


async def run_agent_call(attempt_id: UUID, agent_name: str, coro):
    """Public entry point for a single one-off agent call outside the main
    pipeline fan-out (e.g. a client-requested edit to one module's screen,
    see routers/modules.py) — same agent_calls logging + rate-limit
    classification as every pipeline step, without running the full
    5-agent sequence.
    """
    return await _run_step(attempt_id, agent_name, coro)


async def _run_step(attempt_id: UUID, agent_name: str, coro):
    start = time.monotonic()
    try:
        parsed, meta = await coro
    except GeminiRateLimitExceeded as exc:
        await repository.log_agent_call(
            attempt_id, agent_name, AgentCallStatus.RATE_LIMITED, error_message=exc.reason
        )
        raise PipelineRateLimited(exc.retry_after_seconds) from exc
    except Exception as exc:  # noqa: BLE001 — any Gemini/parsing failure is logged then re-raised
        # call_gemini already retried this with backoff if it looked
        # rate-limited (see gemini_client.is_rate_limit_error) — if it's
        # still a 429/RESOURCE_EXHAUSTED here, every retry was exhausted,
        # not some unrelated failure. Log it as rate_limited, not error, so
        # agent_calls actually shows which calls were rate-limited (the
        # whole point of this table given the free-tier limits), and raise
        # the same PipelineRateLimited our proactive guard uses, so this
        # surfaces as a 429 to the client too, not a generic 500. Anything
        # else (malformed JSON, a real bug, etc.) is untouched — still
        # logged as error and re-raised as-is.
        latency_ms = int((time.monotonic() - start) * 1000)
        if is_rate_limit_error(exc):
            await repository.log_agent_call(
                attempt_id, agent_name, AgentCallStatus.RATE_LIMITED, latency_ms=latency_ms, error_message=str(exc)
            )
            raise PipelineRateLimited(EXHAUSTED_RETRY_FALLBACK_SECONDS) from exc
        await repository.log_agent_call(
            attempt_id, agent_name, AgentCallStatus.ERROR, latency_ms=latency_ms, error_message=str(exc)
        )
        raise
    await repository.log_agent_call(
        attempt_id,
        agent_name,
        AgentCallStatus.SUCCESS,
        latency_ms=meta.latency_ms,
        tokens_used=meta.tokens_used,
    )
    return parsed


async def _generate_categories_and_items(attempt_id: UUID, intent: dict, modules_for_prompt: list[dict]) -> tuple[list[dict], list[dict]]:
    """The sequential half of the fan-out: item_generator has a real data
    dependency on category_designer's output (it assigns each item to one
    of the real category names), so these two stay chained — but that
    chain runs concurrently with the screen_generator batch below, not
    after it.
    """
    category_data = await _run_step(attempt_id, "category_designer", design_categories(intent, modules_for_prompt))
    categories = category_data.get("categories", [])[:4] or [
        {"name": "Default", "description": "Uncategorized"}
    ]

    item_data = await _run_step(attempt_id, "item_generator", generate_items(intent, modules_for_prompt, categories))
    raw_items = item_data.get("items", [])[:6]
    return categories, raw_items


async def _generate_module_screen(attempt_id: UUID, intent: dict, db_module: Module) -> None:
    """One module's screen_generator call, logged under its own module-scoped
    agent_calls row (agent_name=f"screen_generator:{db_module.id}") so
    latency/failure/rate-limit visibility applies per module, same as every
    other agent. Persists preview_html directly rather than returning it,
    since this runs as one of several parallel gather() tasks with no
    single "next step" to hand a return value to.
    """
    result = await _run_step(
        attempt_id,
        f"screen_generator:{db_module.id}",
        generate_screen(
            db_module.title,
            [r.requirement_text for r in db_module.requirements],
            intent.get("agent_name", "Agent"),
            intent.get("agent_tagline", ""),
        ),
    )
    await repository.set_module_preview_html(db_module.id, result["html"])


async def run_pipeline(attempt_id: UUID, requirement_text: str, attachment_text: str | None) -> dict:
    pipeline_start = time.monotonic()

    intent = await _run_step(
        attempt_id, "requirement_analyzer", analyze_requirement(requirement_text, attachment_text)
    )

    module_data = await _run_step(attempt_id, "module_decomposer", decompose_modules(intent))
    modules = module_data.get("modules", [])[:5] or [
        {"title": "Workflow", "requirements": ["Handles this part of the workflow"]}
    ]

    # --- persist modules + requirements now, ahead of the fan-out, so
    # screen_generator has a real module id to log against and to store
    # preview_html on ---
    persisted_modules = []
    for order, module in enumerate(modules):
        db_module = await repository.create_module(attempt_id, module.get("title", f"Module {order + 1}"), order)
        for req_order, req_text in enumerate(module.get("requirements", [])[:6]):
            await repository.add_requirement(db_module.id, req_text, req_order)
        # Each repository call opens its own session/transaction, so
        # add_requirement() above mutated a DIFFERENT Module instance than
        # db_module (a fresh load, not the same Python object) — re-fetch
        # so persisted_modules actually reflects the requirements just added.
        db_module = await repository.get_module(db_module.id)
        persisted_modules.append(db_module)

    modules_for_prompt = [
        {"title": m.title, "requirements": [r.requirement_text for r in m.requirements]} for m in persisted_modules
    ]

    # --- the actual parallel fan-out: category_designer→item_generator
    # chain, plus one screen_generator call per module, all at once ---
    (categories, raw_items), *_ = await asyncio.gather(
        _generate_categories_and_items(attempt_id, intent, modules_for_prompt),
        *(_generate_module_screen(attempt_id, intent, m) for m in persisted_modules),
    )

    # --- persist categories ---
    persisted_categories = []
    for order, category in enumerate(categories):
        db_category = await repository.create_category(
            attempt_id,
            category.get("name", f"Category {order + 1}"),
            category.get("description"),
            CATEGORY_PALETTE[order % len(CATEGORY_PALETTE)],
            order,
        )
        persisted_categories.append(db_category)

    module_by_title = {m.title: m for m in persisted_modules}
    category_by_name = {c.name: c for c in persisted_categories}

    # --- persist items, matched back to modules/categories by name ---
    persisted_items = []
    for order, raw_item in enumerate(raw_items):
        module = module_by_title.get(raw_item.get("module_title")) or persisted_modules[
            order % len(persisted_modules)
        ]
        category = category_by_name.get(raw_item.get("category_name")) or persisted_categories[
            order % len(persisted_categories)
        ]
        confidence = min(99, max(70, int(raw_item.get("confidence", 88))))
        db_item = await repository.create_item(
            attempt_id,
            module.id,
            category.id,
            raw_item.get("title", f"Item {order + 1}"),
            raw_item.get("content", ""),
            confidence,
            raw_item.get("reasoning"),
            order,
        )
        persisted_items.append(db_item)

    # --- evaluate the fully assembled spec ---
    spec_for_eval = {
        "modules": [
            {"title": m.title, "requirements": [r.requirement_text for r in m.requirements]}
            for m in persisted_modules
        ],
        "categories": [{"name": c.name} for c in persisted_categories],
        "items": [{"title": i.title, "confidence": i.confidence} for i in persisted_items],
    }
    eval_data = await _run_step(attempt_id, "evaluator", evaluate_spec(spec_for_eval))

    generation_ms = int((time.monotonic() - pipeline_start) * 1000)

    await repository.update_attempt_spec(
        attempt_id,
        agent_name=intent.get("agent_name", "Generated Agent"),
        agent_tagline=intent.get("agent_tagline", "Reads each item and decides what happens next."),
        input_label=intent.get("input_label", "Incoming Items"),
        eval_overall=float(eval_data.get("overall", 7.5)),
        eval_coverage=int(eval_data.get("coverage", 80)),
        eval_confidence=int(eval_data.get("confidence", 85)),
        eval_completeness=int(eval_data.get("completeness", 80)),
        generation_ms=generation_ms,
    )

    # persisted_modules was captured before the fan-out above, so its
    # in-memory preview_html is still whatever it was at that point (None)
    # — _generate_module_screen() set the real value via a separate
    # repository call, which returns its own fresh object rather than
    # mutating this one. Re-fetch so the response actually carries the
    # generated screens instead of empty previewHtml for every module.
    persisted_modules = [await repository.get_module(m.id) for m in persisted_modules]

    return {
        "modules": persisted_modules,
        "categories": persisted_categories,
        "items": persisted_items,
        "generation_ms": generation_ms,
    }
