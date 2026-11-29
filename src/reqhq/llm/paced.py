"""Rate-paced wrapper for running a cloud provider as the primary (cloud-only) provider."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import time
from typing import NoReturn

from reqhq.llm.providers.base import LLMProvider, LLMRequest, LLMResponse, ProviderError, RateLimitError


class CloudRunAbortedError(RuntimeError):
    """Raised instead of ProviderError so callers cannot quietly fall back to heuristics.

    Critics catch ProviderError and switch to their deterministic fallback. In a
    cloud-only run that would mix heuristic findings into results labelled live, so
    the paced provider raises this (not a ProviderError subclass) to stop the run.
    """


_DAILY_QUOTA_MARKERS = ("per day", "perday", "requests_per_day", "daily")


def _is_daily_quota(exc: RateLimitError) -> bool:
    text = str(exc).lower()
    return any(marker in text for marker in _DAILY_QUOTA_MARKERS)


def _is_transient(exc: ProviderError) -> bool:
    """Network failure (no HTTP status) or a server-side 5xx."""
    return exc.status_code is None or exc.status_code >= 500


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
    in ``stats.failed``. With ``abort_on_failure=True`` the failure is raised as
    :class:`CloudRunAbortedError` instead, and a daily-quota 429 (or a retry-after
    longer than ``max_wait_seconds``) aborts right away instead of retrying.

    ``max_transient_retries`` retries network errors and HTTP 5xx (a read timeout,
    a dropped connection, a 503) after ``transient_backoff_seconds`` before giving
    up. Client errors such as 400/401 are never retried. The default 0 keeps the
    old fail-fast behaviour.
    """

    def __init__(
        self,
        inner: LLMProvider,
        *,
        min_interval_seconds: float = 4.0,
        max_rate_limit_retries: int = 5,
        default_retry_after_seconds: float = 30.0,
        max_wait_seconds: float = 300.0,
        max_transient_retries: int = 0,
        transient_backoff_seconds: float = 20.0,
        abort_on_failure: bool = False,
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
        self.max_wait_seconds = max(0.0, max_wait_seconds)
        self.max_transient_retries = max(0, max_transient_retries)
        self.transient_backoff_seconds = max(0.0, transient_backoff_seconds)
        self.abort_on_failure = bool(abort_on_failure)
        self.transient_retries = 0
        self._sleep = sleep
        self._clock = clock
        self._last_call: float | None = None
        self.stats = PacingStats()
        self.abort_reason: str | None = None

    def _fail(self, exc: ProviderError, reason: str) -> NoReturn:
        self.stats.failed += 1
        if self.abort_on_failure:
            self.abort_reason = reason
            raise CloudRunAbortedError(f"{reason}: {exc}") from exc
        raise exc

    def _wait_for_slot(self) -> None:
        if self._last_call is not None:
            remaining = self.min_interval_seconds - (self._clock() - self._last_call)
            if remaining > 0.0:
                self._sleep(remaining)
        self._last_call = self._clock()

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.stats.calls += 1
        attempt = 0
        transient_attempt = 0
        while True:
            self._wait_for_slot()
            try:
                response = self.inner.generate(request)
            except RateLimitError as exc:
                self.stats.rate_limited += 1
                wait = exc.retry_after if exc.retry_after is not None else self.default_retry_after_seconds
                if self.abort_on_failure and _is_daily_quota(exc):
                    self._fail(exc, "daily quota exhausted")
                if self.abort_on_failure and wait > self.max_wait_seconds:
                    self._fail(exc, f"retry-after {wait:.0f}s is longer than {self.max_wait_seconds:.0f}s")
                if attempt >= self.max_rate_limit_retries:
                    self._fail(exc, "still rate limited after retries")
                attempt += 1
                self._sleep(max(0.0, wait))
                continue
            except ProviderError as exc:
                if _is_transient(exc) and transient_attempt < self.max_transient_retries:
                    transient_attempt += 1
                    self.transient_retries += 1
                    self._sleep(self.transient_backoff_seconds)
                    continue
                self._fail(exc, "provider error")
            self.stats.succeeded += 1
            return response


__all__ = ["CloudRunAbortedError", "PacedProvider", "PacingStats"]
