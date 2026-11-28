"""Rate-paced wrapper for running a cloud provider as the primary (cloud-only) provider."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import time

from reqhq.llm.providers.base import LLMProvider, LLMRequest, LLMResponse, ProviderError, RateLimitError


@dataclass
class PacingStats:
    """Call counters so a run can report how many requests really reached the model."""

    calls: int = 0
    succeeded: int = 0
    rate_limited: int = 0
    failed: int = 0

    def as_dict(self) -> dict[str, int]:
        return {
            "calls": self.calls,
            "succeeded": self.succeeded,
            "rate_limited": self.rate_limited,
            "failed": self.failed,
        }


class PacedProvider:
    """Wrap a provider: keep a minimum gap between calls and wait out HTTP 429s.

    Used by ``eval ablate --cloud-only`` where the cloud model is the only model, so
    a rate limit must be waited out instead of silently falling back to heuristics.
    A call that still fails after ``max_rate_limit_retries`` raises and is counted
    in ``stats.failed``.
    """

    def __init__(
        self,
        inner: LLMProvider,
        *,
        min_interval_seconds: float = 4.0,
        max_rate_limit_retries: int = 5,
        default_retry_after_seconds: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.inner = inner
        self.name = inner.name
        self.is_local = inner.is_local
        self.default_model = inner.default_model
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self.max_rate_limit_retries = max(0, max_rate_limit_retries)
        self.default_retry_after_seconds = max(0.0, default_retry_after_seconds)
        self._sleep = sleep
        self._clock = clock
        self._last_call: float | None = None
        self.stats = PacingStats()

    def _wait_for_slot(self) -> None:
        if self._last_call is not None:
            remaining = self.min_interval_seconds - (self._clock() - self._last_call)
            if remaining > 0.0:
                self._sleep(remaining)
        self._last_call = self._clock()

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.stats.calls += 1
        attempt = 0
        while True:
            self._wait_for_slot()
            try:
                response = self.inner.generate(request)
            except RateLimitError as exc:
                self.stats.rate_limited += 1
                if attempt >= self.max_rate_limit_retries:
                    self.stats.failed += 1
                    raise
                attempt += 1
                wait = exc.retry_after if exc.retry_after is not None else self.default_retry_after_seconds
                self._sleep(max(0.0, wait))
                continue
            except ProviderError:
                self.stats.failed += 1
                raise
            self.stats.succeeded += 1
            return response


__all__ = ["PacedProvider", "PacingStats"]
