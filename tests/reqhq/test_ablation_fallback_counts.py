"""Ablation records must say how many critic batches fell back to heuristics."""

from __future__ import annotations

import json
from pathlib import Path

from reqhq.evaluation import AblationRunner, RunMode
from reqhq.evaluation.runner import _build_offline_router
from reqhq.llm import LLMRequest, LLMResponse, ProviderError, ProviderRouter

REPO_ROOT = Path(__file__).resolve().parents[2]
FROZEN = REPO_ROOT / "data" / "frozen"


class _DeadProvider:
    name = "dead"
    is_local = True
    default_model = "none"

    def generate(self, request: LLMRequest) -> LLMResponse:
        raise ProviderError("model is down", provider=self.name)


def _records(out: Path) -> list[dict]:
    return [json.loads(line) for line in (out / "ablation_records.jsonl").read_text(encoding="utf-8").splitlines()]


def test_offline_mock_counts_every_batch_as_fallback(tmp_path: Path) -> None:
    # The offline mock returns empty text, so every critic batch uses the heuristic.
    report = AblationRunner(tmp_path / "mock", include_promise=False, frozen_root=FROZEN).run()
    for rec in _records(tmp_path / "mock"):
        assert rec["critic_batches"] > 0
        assert rec["fallback_batches"] == rec["critic_batches"]
    full = next(a for a in report.arms if a.arm == "full_5_critics")
    assert full.total_fallback_batches > 0


def test_dead_live_model_is_visible_in_records(tmp_path: Path) -> None:
    router = ProviderRouter(local_provider=_DeadProvider(), strict_local=True, enable_cache=False)
    AblationRunner(
        tmp_path / "dead", mode=RunMode.LIVE, include_promise=False, frozen_root=FROZEN, live_router=router
    ).run()
    recs = _records(tmp_path / "dead")
    assert recs
    assert all(r["fallback_batches"] == r["critic_batches"] > 0 for r in recs)


def test_old_records_without_counts_still_load(tmp_path: Path) -> None:
    out = tmp_path / "old"
    AblationRunner(out, include_promise=False, frozen_root=FROZEN).run()
    lines = []
    for rec in _records(out):
        rec.pop("critic_batches")
        rec.pop("fallback_batches")
        lines.append(json.dumps(rec))
    (out / "ablation_records.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    report = AblationRunner(out, include_promise=False, frozen_root=FROZEN).run()
    assert report.total_records == 21
    assert all(a.total_fallback_batches == 0 for a in report.arms)


def test_offline_router_helper_is_strict_local() -> None:
    assert _build_offline_router().strict_local is True
