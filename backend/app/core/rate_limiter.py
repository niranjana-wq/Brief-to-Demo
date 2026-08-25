"""Shared sliding-window guard for Gemini's free-tier quota.

Free tier limits are per Google Cloud project, not per API key — with a
single shared project across all 5 agents (per project setup), every call
in the pipeline draws from these same three counters (RPM / RPD / TPM).
Limits are read from Settings so they're one env var away from being raised
once billing is enabled or the project setup changes.

This is a single-process, in-memory guard. It's correct for one uvicorn
worker; if this ever runs with multiple workers/replicas, the counters need
to move to something shared (Redis) since free-tier quota is still one pool
across all of them.
"""

import asyncio
import time
from collections import deque

from app.core.config import get_settings


class GeminiRateLimitExceeded(Exception):
    def __init__(self, reason: str, retry_after_seconds: float):
        self.reason = reason
        self.retry_after_seconds = retry_after_seconds
        super().__init__(reason)


class GeminiRateLimiter:
    def __init__(self, rpm_limit: int, rpd_limit: int, tpm_limit: int):
        self.rpm_limit = rpm_limit
        self.rpd_limit = rpd_limit
        self.tpm_limit = tpm_limit
        self._minute_calls: deque[float] = deque()
        self._day_calls: deque[float] = deque()
        self._minute_tokens: deque[list] = deque()  # [timestamp, tokens] pairs, mutable for correction
        self._lock = asyncio.Lock()

    def _prune(self, now: float) -> None:
        while self._minute_calls and now - self._minute_calls[0] > 60:
            self._minute_calls.popleft()
        while self._minute_tokens and now - self._minute_tokens[0][0] > 60:
            self._minute_tokens.popleft()
        while self._day_calls and now - self._day_calls[0] > 86400:
            self._day_calls.popleft()

    async def check_and_reserve(self, estimated_tokens: int = 0, max_wait_seconds: float = 65.0) -> None:
        """Reserve a slot for one Gemini call, waiting out short-lived RPM/TPM
        pressure instead of failing immediately.

        This matters once callers fire calls in a burst (e.g. N modules'
        screen_generator calls plus category_designer, all in parallel via
        asyncio.gather) rather than one at a time: a burst that only
        *briefly* exceeds RPM should have its excess calls wait a few
        seconds for the 60s window to clear, not kill the whole attempt.
        RPD (daily) has no such grace — waiting a whole day mid-request
        makes no sense, so that dimension still fails fast.

        Raises GeminiRateLimitExceeded only if the daily budget is spent,
        or if RPM/TPM pressure hasn't cleared within max_wait_seconds.
        """
        waited = 0.0
        while True:
            async with self._lock:
                now = time.monotonic()
                self._prune(now)

                if len(self._day_calls) >= self.rpd_limit:
                    retry_after = 86400 - (now - self._day_calls[0])
                    raise GeminiRateLimitExceeded("rpd_exceeded", max(retry_after, 1))

                rpm_ok = len(self._minute_calls) < self.rpm_limit
                minute_token_total = sum(tokens for _, tokens in self._minute_tokens)
                tpm_ok = minute_token_total + estimated_tokens <= self.tpm_limit

                if rpm_ok and tpm_ok:
                    self._minute_calls.append(now)
                    self._day_calls.append(now)
                    self._minute_tokens.append([now, estimated_tokens])
                    return

                wait_candidates = []
                if not rpm_ok and self._minute_calls:
                    wait_candidates.append(60 - (now - self._minute_calls[0]))
                if not tpm_ok and self._minute_tokens:
                    wait_candidates.append(60 - (now - self._minute_tokens[0][0]))
                retry_after = max(min(wait_candidates) if wait_candidates else 1.0, 0.05)
                reason = "rpm_exceeded" if not rpm_ok else "tpm_exceeded"

            if waited + retry_after > max_wait_seconds:
                raise GeminiRateLimitExceeded(reason, retry_after)

            sleep_for = min(retry_after, max_wait_seconds - waited) + 0.05
            await asyncio.sleep(sleep_for)
            waited += sleep_for

    def record_actual_tokens(self, estimated_tokens: int, actual_tokens: int) -> None:
        """Best-effort correction once Gemini reports real usage_metadata,
        so the TPM window reflects reality rather than the pre-call guess.
        """
        if not self._minute_tokens:
            return
        last = self._minute_tokens[-1]
        if last[1] == estimated_tokens:
            last[1] = actual_tokens


_rate_limiter: GeminiRateLimiter | None = None


def get_rate_limiter() -> GeminiRateLimiter:
    global _rate_limiter
    if _rate_limiter is None:
        settings = get_settings()
        _rate_limiter = GeminiRateLimiter(
            rpm_limit=settings.gemini_rpm_limit,
            rpd_limit=settings.gemini_rpd_limit,
            tpm_limit=settings.gemini_tpm_limit,
        )
    return _rate_limiter
