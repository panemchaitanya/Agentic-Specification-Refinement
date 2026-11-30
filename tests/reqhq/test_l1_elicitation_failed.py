"""Layer 1: a failed live elicitation call is flagged and left out of H1.

Before this, a ProviderError (Ollama timeout, cloud quota) produced a Layer 1 record
with iterative_recall = 0 that H1 counted as measured evidence against the system.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hypothesis import example, given, settings
from hypothesis import strategies as st

from reqhq.analysis.hypotheses import _evaluate_h1
from reqhq.analysis.models import HypothesisVerdictStatus
from reqhq.evaluation import EvalOrchestrator, EvalRunConfig, RunMode
from reqhq.evaluation.models import Layer1Record
from reqhq.llm import MockProvider, ProviderError, ProviderRouter
from reqhq.llm.hardware_profiler import HardwareProfile, HardwareTier

REPO_ROOT = Path(__file__).resolve().parents[2]
DEV_GOLD = REPO_ROOT / "data" / "frozen" / "gold" / "dev" / "pure-0000_-_cctns.gold.json"


class _FastProfiler:
    @staticmethod
    def detect(tier_override: int | None = None) -> HardwareProfile:
        return HardwareProfile(
            tier=HardwareTier(0),
            gpu_name="Test-GPU",
            vram_gb=2.0,
            ram_gb=16.0,
            cpu_cores=8,
            os_name="Windows",
            detection_method="test",
        )


def _record(i: int, *, iter_recall: float, failed: bool = False) -> dict[str, Any]:
    return {
        "record_id": f"l1_{i}",
        "item_id": f"pure_{i}",
        "single_pass_recall": 0.2,
        "iterative_recall": iter_recall,
        "questions_asked": 0 if failed else 4,
        "exhaustive_baseline_questions": 10,
        "error_events": ["QUOTA_FALLBACK: 503"] if failed else [],
        "elicitation_failed": failed,
    }


def test_layer1_record_flag_defaults_false_for_old_records() -> None:
    rec = Layer1Record(
        record_id="L1:x",
        item_id="x",
        split="dev",
        seed=42,
        run_mode=RunMode.MOCK,
        gold_verified=True,
        single_pass_recall=0.1,
        iterative_recall=0.5,
        iterative_precision=0.5,
        iterative_f1=0.5,
        all_cloud_f1=0.5,
        questions_asked=3,
        exhaustive_baseline_questions=10,
        redundant_question_rate=0.0,
        cloud_requests=0,
        all_cloud_requests=1,
        cloud_tokens=0,
        all_cloud_tokens=1,
        wall_clock_sec=0.1,
    )
    assert rec.elicitation_failed is False


def test_h1_excludes_failed_records_and_reports_count() -> None:
    clean = [_record(i, iter_recall=0.8) for i in range(6)]
    failed = [_record(100 + i, iter_recall=0.0, failed=True) for i in range(3)]
    result = _evaluate_h1(clean + failed, seed=42, n_resamples=50)
    assert result.metrics["n_items"] == 6
    assert result.metrics["n_excluded_elicitation_failures"] == 3
    assert result.metrics["mean_iterative_recall"] == 0.8


def test_h1_quarantined_when_every_record_failed() -> None:
    failed = [_record(i, iter_recall=0.0, failed=True) for i in range(4)]
    result = _evaluate_h1(failed, seed=42, n_resamples=50)
    assert result.status == HypothesisVerdictStatus.QUARANTINED_MOCK_OR_INCOMPLETE
    assert "All 4 Layer 1 records are failed" in result.rationale


def test_runner_flags_failed_live_elicitation(tmp_path: Path) -> None:
    # Dev split only: copy one frozen dev gold doc into a synthetic root.
    frozen = tmp_path / "frozen"
    (frozen / "gold" / "dev").mkdir(parents=True)
    (frozen / "gold" / "dev" / "dev_doc.gold.json").write_text(
        DEV_GOLD.read_text(encoding="utf-8"), encoding="utf-8"
    )
    router = ProviderRouter(
        MockProvider("ollama", is_local=True, responses=[ProviderError("503", provider="ollama")]),
        strict_local=True,
        enable_cache=False,
    )
    orch = EvalOrchestrator(
        EvalRunConfig(out_dir=tmp_path / "out", layers=[1], mode=RunMode.LIVE),
        frozen_root=frozen,
        hardware_profiler=_FastProfiler(),
        live_router=router,
    )
    recs = orch.run_layer1()
    assert len(recs) == 1
    assert recs[0].elicitation_failed is True
    assert recs[0].iterative_recall == 0.0
    assert any("QUOTA_FALLBACK" in e for e in recs[0].error_events)


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    recalls=st.lists(
        st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=8,
    ),
    n_failed=st.integers(min_value=0, max_value=5),
)
@example(recalls=[0.0], n_failed=0)
@example(recalls=[1.0], n_failed=5)
def test_pbt_failed_records_never_change_h1(recalls: list[float], n_failed: int) -> None:
    clean = [_record(i, iter_recall=r) for i, r in enumerate(recalls)]
    failed = [_record(1000 + i, iter_recall=0.0, failed=True) for i in range(n_failed)]
    base = _evaluate_h1(clean, seed=7, n_resamples=50)
    mixed = _evaluate_h1(clean + failed, seed=7, n_resamples=50)
    assert mixed.status == base.status
    for key, value in base.metrics.items():
        if key != "n_excluded_elicitation_failures":
            assert mixed.metrics[key] == value
    assert mixed.metrics["n_excluded_elicitation_failures"] == n_failed
