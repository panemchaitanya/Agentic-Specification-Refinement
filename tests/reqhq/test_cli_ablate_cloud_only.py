"""Tests for eval ablate --cloud-only wiring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from reqhq.cli import _build_cloud_only_router, app
from reqhq.evaluation import LiveExecutionUnavailableError
from reqhq.evaluation.runner import _build_offline_router
from reqhq.llm import LLMRequest, LLMResponse
from reqhq.llm.paced import PacedProvider


class _NoCallProvider:
    name = "fake"
    is_local = False
    default_model = "fake-1"

    def generate(self, request: LLMRequest) -> LLMResponse:
        raise AssertionError("not expected")

def test_build_cloud_only_router_needs_gemini_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("REQHQ_VAULT_PATH", str(tmp_path / "empty.vault.enc"))
    with pytest.raises(LiveExecutionUnavailableError, match="GEMINI_API_KEY"):
        _build_cloud_only_router(sessions_dir=tmp_path, min_interval_seconds=1.0)


def test_build_cloud_only_router_uses_paced_gemini(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-123456789")
    monkeypatch.setenv("REQHQ_VAULT_PATH", str(tmp_path / "empty.vault.enc"))
    router, paced = _build_cloud_only_router(sessions_dir=tmp_path, min_interval_seconds=2.5)
    assert router.local_provider is paced
    assert router.cloud_providers == []
    assert paced.name == "gemini"
    assert paced.min_interval_seconds == 2.5


def test_cli_ablate_cloud_only_option_checks(tmp_path: Path) -> None:
    runner = CliRunner()
    out = str(tmp_path / "o")
    res = runner.invoke(app, ["eval", "ablate", "--out", out, "--cloud-only"])
    assert res.exit_code == 1
    assert "--cloud-only requires --mode live" in res.output
    res = runner.invoke(
        app, ["eval", "ablate", "--out", out, "--mode", "live", "--cloud-only", "--strict-local"]
    )
    assert res.exit_code == 1
    assert "--strict-local" in res.output


def test_cli_ablate_cloud_only_writes_run_meta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    offline = _build_offline_router()
    paced = PacedProvider(_NoCallProvider(), min_interval_seconds=0.0)
    paced.stats.calls = 3
    paced.stats.succeeded = 2
    paced.stats.failed = 1
    seen: dict[str, Any] = {}

    def _fake_builder(**kwargs: Any) -> tuple[Any, Any]:
        seen.update(kwargs)
        return offline, paced

    monkeypatch.setattr("reqhq.cli._build_cloud_only_router", _fake_builder)
    out = tmp_path / "cloud_only"
    res = CliRunner().invoke(
        app,
        [
            "eval", "ablate", "--out", str(out), "--mode", "live", "--cloud-only",
            "--no-include-promise", "--min-interval", "1.5",
        ],
    )
    assert res.exit_code == 0, res.output
    assert "Cloud-only calls: 3 | ok=2 | rate_limited=0 | failed=1" in res.output
    assert "mode=live" in res.output
    assert seen["min_interval_seconds"] == 1.5
    meta = json.loads((out / "cloud_only_run_meta.json").read_text(encoding="utf-8"))
    assert meta["setup"] == "cloud_only"
    assert meta["provider"] == "fake"
    assert meta["stats"] == {"calls": 3, "succeeded": 2, "rate_limited": 0, "failed": 1}
    assert b"\r\n" not in (out / "cloud_only_run_meta.json").read_bytes()


def test_cli_ablate_cloud_only_abort_keeps_meta_and_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from reqhq.llm.paced import CloudRunAbortedError

    paced = PacedProvider(_NoCallProvider(), min_interval_seconds=0.0, abort_on_failure=True)
    paced.abort_reason = "daily quota exhausted"

    class _AbortingRunner:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def run(self) -> Any:
            raise CloudRunAbortedError("daily quota exhausted: 429")

    monkeypatch.setattr("reqhq.cli._build_cloud_only_router", lambda **kwargs: (_build_offline_router(), paced))
    monkeypatch.setattr("reqhq.evaluation.AblationRunner", _AbortingRunner)
    out = tmp_path / "aborted"
    out.mkdir()
    res = CliRunner().invoke(app, ["eval", "ablate", "--out", str(out), "--mode", "live", "--cloud-only"])
    assert res.exit_code == 2
    assert "Stopped: daily quota exhausted" in res.output
    meta = json.loads((out / "cloud_only_run_meta.json").read_text(encoding="utf-8"))
    assert meta["aborted"] == "daily quota exhausted"
