"""Tests for PacedProvider (rate pacing + 429 handling)."""

from __future__ import annotations

from typing import Any

from hypothesis import given, settings, strategies as st
import pytest

from reqhq.llm import LLMRequest, LLMResponse, ProviderError, RateLimitError
from reqhq.llm.paced import CloudRunAbortedError, PacedProvider


class _FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class _ScriptedProvider:
    name = "fake"
    is_local = False
    default_model = "fake-1"

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls = 0

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return LLMResponse(text=step, provider=self.name, model=self.default_model)


def _req() -> LLMRequest:
    return LLMRequest(prompt="hello")


def _paced(script: list[Any], fc: _FakeClock, **kwargs: Any) -> PacedProvider:
    return PacedProvider(_ScriptedProvider(script), sleep=fc.sleep, clock=fc.clock, **kwargs)


def test_passes_through_identity_and_success() -> None:
    fc = _FakeClock()
    p = _paced(["ok"], fc)
    assert (p.name, p.is_local, p.default_model) == ("fake", False, "fake-1")
    assert p.generate(_req()).text == "ok"
    assert p.stats.as_dict() == {"calls": 1, "succeeded": 1, "rate_limited": 0, "failed": 0}
    assert fc.sleeps == []


def test_keeps_minimum_gap_between_calls() -> None:
    fc = _FakeClock()
    p = _paced(["a", "b"], fc, min_interval_seconds=4.0)
    p.generate(_req())
    fc.now += 1.0
    p.generate(_req())
    assert fc.sleeps == [3.0]


def test_no_wait_when_gap_already_passed() -> None:
    fc = _FakeClock()
    p = _paced(["a", "b"], fc, min_interval_seconds=2.0)
    p.generate(_req())
    fc.now += 5.0
    p.generate(_req())
    assert fc.sleeps == []


def test_waits_out_rate_limit_using_retry_after_then_default() -> None:
    fc = _FakeClock()
    script = [
        RateLimitError("slow down", provider="fake", retry_after=7.0),
        RateLimitError("slow down", provider="fake"),
        "ok",
    ]
    p = _paced(script, fc, min_interval_seconds=0.0, default_retry_after_seconds=30.0)
    assert p.generate(_req()).text == "ok"
    assert 7.0 in fc.sleeps and 30.0 in fc.sleeps
    assert p.stats.as_dict() == {"calls": 1, "succeeded": 1, "rate_limited": 2, "failed": 0}


def test_gives_up_after_max_rate_limit_retries() -> None:
    fc = _FakeClock()
    script = [RateLimitError("no", provider="fake", retry_after=1.0) for _ in range(3)]
    p = _paced(script, fc, min_interval_seconds=0.0, max_rate_limit_retries=2)
    with pytest.raises(RateLimitError):
        p.generate(_req())
    assert p.stats.as_dict() == {"calls": 1, "succeeded": 0, "rate_limited": 3, "failed": 1}


def test_other_provider_errors_are_counted_and_raised() -> None:
    fc = _FakeClock()
    p = _paced([ProviderError("boom", provider="fake", status_code=500)], fc)
    with pytest.raises(ProviderError):
        p.generate(_req())
    assert p.stats.failed == 1
    assert p.stats.succeeded == 0


def test_negative_settings_are_clamped() -> None:
    p = PacedProvider(
        _ScriptedProvider([]),
        min_interval_seconds=-1.0,
        max_rate_limit_retries=-3,
        default_retry_after_seconds=-5.0,
    )
    assert p.min_interval_seconds == 0.0
    assert p.max_rate_limit_retries == 0
    assert p.default_retry_after_seconds == 0.0


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    limits=st.integers(min_value=0, max_value=4),
    retries=st.integers(min_value=0, max_value=4),
)
def test_pbt_stats_add_up(limits: int, retries: int) -> None:
    fc = _FakeClock()
    script: list[Any] = [RateLimitError("x", provider="fake", retry_after=0.5) for _ in range(limits)]
    script.append("ok")
    p = _paced(script, fc, min_interval_seconds=0.0, max_rate_limit_retries=retries)
    if limits <= retries:
        assert p.generate(_req()).text == "ok"
        assert p.stats.succeeded == 1 and p.stats.failed == 0
        assert p.stats.rate_limited == limits
    else:
        with pytest.raises(RateLimitError):
            p.generate(_req())
        assert p.stats.failed == 1 and p.stats.succeeded == 0
        assert p.stats.rate_limited == retries + 1
    assert p.stats.calls == 1


# --- abort_on_failure (cloud-only runs) ---------------------------------------


def test_abort_daily_quota_stops_without_retrying() -> None:
    fc = _FakeClock()
    daily = RateLimitError("Generate content requests per day limit exceeded", provider="fake")
    p = _paced([daily, "never reached"], fc, min_interval_seconds=0.0, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError, match="daily quota"):
        p.generate(_req())
    assert p.abort_reason == "daily quota exhausted"
    assert p.stats.as_dict() == {"calls": 1, "succeeded": 0, "rate_limited": 1, "failed": 1}
    assert fc.sleeps == []


def test_abort_when_retry_after_too_long() -> None:
    fc = _FakeClock()
    long_wait = RateLimitError("slow down", provider="fake", retry_after=4000.0)
    p = _paced([long_wait], fc, min_interval_seconds=0.0, abort_on_failure=True, max_wait_seconds=300.0)
    with pytest.raises(CloudRunAbortedError, match="retry-after 4000s"):
        p.generate(_req())
    assert fc.sleeps == []


def test_abort_after_retries_and_on_provider_error() -> None:
    fc = _FakeClock()
    script = [RateLimitError("x", provider="fake", retry_after=1.0) for _ in range(2)]
    p = _paced(script, fc, min_interval_seconds=0.0, max_rate_limit_retries=1, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError, match="still rate limited"):
        p.generate(_req())

    p2 = _paced([ProviderError("boom", provider="fake", status_code=500)], fc, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError, match="provider error") as info:
        p2.generate(_req())
    assert not isinstance(info.value, ProviderError)
    assert isinstance(info.value.__cause__, ProviderError)


def test_short_rate_limit_still_retried_in_abort_mode() -> None:
    fc = _FakeClock()
    script = [RateLimitError("per minute", provider="fake", retry_after=20.0), "ok"]
    p = _paced(script, fc, min_interval_seconds=0.0, abort_on_failure=True)
    assert p.generate(_req()).text == "ok"
    assert p.abort_reason is None
    assert 20.0 in fc.sleeps


def test_transient_errors_are_retried_then_succeed() -> None:
    # A Gemini read timeout arrives as ProviderError without an HTTP status.
    fc = _FakeClock()
    script = [
        ProviderError("The read operation timed out", provider="fake"),
        ProviderError("503 UNAVAILABLE", provider="fake", status_code=503),
        "ok",
    ]
    p = _paced(script, fc, min_interval_seconds=0.0, max_transient_retries=3,
               transient_backoff_seconds=20.0, abort_on_failure=True)
    assert p.generate(_req()).text == "ok"
    assert p.transient_retries == 2
    assert fc.sleeps == [20.0, 20.0]
    assert p.stats.as_dict() == {"calls": 1, "succeeded": 1, "rate_limited": 0, "failed": 0}
    assert p.abort_reason is None


def test_transient_retries_run_out_then_abort() -> None:
    fc = _FakeClock()
    script = [ProviderError("timed out", provider="fake")] * 3
    p = _paced(script, fc, min_interval_seconds=0.0, max_transient_retries=2, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError, match="provider error"):
        p.generate(_req())
    assert p.transient_retries == 2
    assert p.stats.failed == 1


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_client_errors_are_never_retried(status: int) -> None:
    fc = _FakeClock()
    p = _paced([ProviderError("bad", provider="fake", status_code=status), "ok"], fc,
               min_interval_seconds=0.0, max_transient_retries=3, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError):
        p.generate(_req())
    assert p.transient_retries == 0


def test_default_keeps_fail_fast_on_transient_errors() -> None:
    fc = _FakeClock()
    p = _paced([ProviderError("timed out", provider="fake"), "ok"], fc, abort_on_failure=True)
    with pytest.raises(CloudRunAbortedError):
        p.generate(_req())
    assert p.transient_retries == 0


@settings(derandomize=True, max_examples=50, deadline=None)
@given(n_fail=st.integers(min_value=0, max_value=6), budget=st.integers(min_value=0, max_value=6))
def test_pbt_transient_retry_budget(n_fail: int, budget: int) -> None:
    fc = _FakeClock()
    script: list[Any] = [ProviderError("timed out", provider="fake")] * n_fail + ["ok"]
    p = _paced(script, fc, min_interval_seconds=0.0, max_transient_retries=budget,
               transient_backoff_seconds=5.0, abort_on_failure=True)
    if n_fail <= budget:
        assert p.generate(_req()).text == "ok"
        assert p.transient_retries == n_fail
    else:
        with pytest.raises(CloudRunAbortedError):
            p.generate(_req())
        assert p.transient_retries == budget
    assert fc.sleeps == [5.0] * p.transient_retries
