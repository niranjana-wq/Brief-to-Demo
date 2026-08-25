"""Thin wrapper around the Gemini SDK: one call in, rate-limit guard +
retry/backoff on 429s out. Every agent module calls call_gemini() rather
than touching the SDK client directly, so the guard/backoff/logging
behavior lives in exactly one place.

Uses `google-genai` (the `google.generativeai` package it replaces is fully
end-of-life — no more updates or bug fixes — so there's no reason to build
a new backend on it).
"""

from __future__ import annotations

import asyncio
import json
import random
import time

from google import genai
from google.genai import types

from app.core.config import get_settings
from app.core.rate_limiter import get_rate_limiter

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        settings = get_settings()
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


class GeminiCallResult:
    def __init__(self, text: str, latency_ms: int, tokens_used: int | None):
        self.text = text
        self.latency_ms = latency_ms
        self.tokens_used = tokens_used


def is_rate_limit_error(exc: Exception) -> bool:
    """Same heuristic call_gemini uses internally to decide whether to
    retry — exposed so callers (the pipeline) can classify an exception
    that survives every retry the same way, instead of re-deriving it.
    """
    return "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)


async def call_gemini(
    prompt: str,
    *,
    agent_name: str,
    max_retries: int = 3,
    estimated_tokens: int = 800,
) -> GeminiCallResult:
    """Fire one Gemini call, guarded by the shared free-tier rate limiter
    and wrapped in exponential backoff + jitter on 429/RESOURCE_EXHAUSTED.

    Raises GeminiRateLimitExceeded (from core.rate_limiter) if the shared
    budget is already spent — callers should not retry that themselves,
    the pipeline surfaces it to the client as a 429 with Retry-After.
    Raises the underlying SDK exception if every retry is exhausted.
    """
    settings = get_settings()
    client = _get_client()
    limiter = get_rate_limiter()

    await limiter.check_and_reserve(estimated_tokens)

    call_config = types.GenerateContentConfig(
        # We never pass tools, so automatic function calling has nothing to
        # do — disabling it silences the SDK's own "not recommended for
        # generate_content" warning and skips whatever extra bookkeeping it
        # does per call.
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        # No default timeout exists otherwise, and the SDK has been observed
        # taking noticeably longer than raw REST for the same call — bound
        # it so a degraded call can't hang the request indefinitely.
        http_options=types.HttpOptions(timeout=settings.gemini_request_timeout_ms),
    )

    attempt = 0
    while True:
        start = time.monotonic()
        try:
            response = await client.aio.models.generate_content(
                model=settings.gemini_model, contents=prompt, config=call_config
            )
            latency_ms = int((time.monotonic() - start) * 1000)
            usage = response.usage_metadata
            tokens_used = usage.total_token_count if usage else None
            if tokens_used:
                limiter.record_actual_tokens(estimated_tokens, tokens_used)
            return GeminiCallResult(text=response.text or "", latency_ms=latency_ms, tokens_used=tokens_used)
        except Exception as exc:  # noqa: BLE001 — SDK raises several transient error types
            is_rate_limited = is_rate_limit_error(exc)
            attempt += 1
            if attempt > max_retries or not is_rate_limited:
                raise
            backoff = (2**attempt) + random.uniform(0, 1)
            await asyncio.sleep(backoff)


def parse_json_response(text: str) -> dict:
    """Every agent prompt demands raw JSON with no markdown fences, but
    Gemini sometimes wraps it anyway — strip defensively before parsing.
    """
    cleaned = text.replace("```json", "").replace("```", "").strip()
    return json.loads(cleaned)
