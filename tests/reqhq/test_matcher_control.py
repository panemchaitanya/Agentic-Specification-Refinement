"""Tests for the oracle matcher null-control check."""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import given, settings, strategies as st

from reqhq.benchmark.models import FrozenGoldDocument
from reqhq.evaluation.matcher_control import load_dev_gold, main, run_matcher_control

REPO_ROOT = Path(__file__).resolve().parents[2]
FROZEN = REPO_ROOT / "data" / "frozen"


def _doc(item_id: str, texts: list[str]) -> FrozenGoldDocument:
    return FrozenGoldDocument(
        item_id=item_id,
        split="dev",
        prd_path=f"synthetic/{item_id}.txt",
        source_sha256="0" * 64,
        status="FROZEN - synthetic test fixture",
        verified_by=["test"],
        requirements=[{"id": f"G{i}", "kind": "FR", "text": t} for i, t in enumerate(texts, start=1)],
    )


BILLING = _doc(
    "billing",
    [
        "Invoices shall be emailed to customers every month.",
        "Refunds shall be processed within five business days.",
        "Payment cards shall be tokenised before storage.",
        "Late payments shall trigger a reminder notification.",
    ],
)
TELESCOPE = _doc(
    "telescope",
    [
        "The mirror shall be cooled to minus eighty degrees.",
        "Exposure frames shall be archived nightly.",
        "Dome rotation shall stop during high winds.",
        "Calibration lamps shall run before each observation.",
    ],
)


def test_unrelated_domains_do_not_match() -> None:
    result = run_matcher_control([BILLING, TELESCOPE], offset=1)
    assert result.n_docs == 2
    assert result.own_recall == 1.0
    assert result.unrelated_recall == 0.0
    assert set(result.per_doc) == {"billing", "telescope"}


def test_single_doc_has_no_unrelated_questions() -> None:
    result = run_matcher_control([BILLING], offset=1)
    assert result.per_doc["billing"][1] == 0.0


def test_empty_input() -> None:
    result = run_matcher_control([])
    assert result.n_docs == 0
    assert result.own_recall == 0.0
    assert result.unrelated_recall == 0.0


def test_real_dev_gold_leak_stays_below_current_level() -> None:
    """Guard against regressions: generic-keyword fix brought this from 0.734 to ~0.455."""
    result = run_matcher_control(load_dev_gold(FROZEN))
    assert result.n_docs == 14
    assert result.own_recall >= 0.99
    assert result.unrelated_recall < 0.5


def test_main_returns_json() -> None:
    data = json.loads(main(FROZEN))
    assert data["n_docs"] == 14
    assert 0.0 <= data["unrelated_recall"] <= 1.0


@settings(derandomize=True, max_examples=25, deadline=None)
@given(offset=st.integers(min_value=0, max_value=5), seed=st.integers(min_value=0, max_value=1000))
def test_pbt_recalls_in_bounds(offset: int, seed: int) -> None:
    result = run_matcher_control([BILLING, TELESCOPE], seed=seed, offset=offset)
    for own, unrelated in result.per_doc.values():
        assert 0.0 <= own <= 1.0
        assert 0.0 <= unrelated <= 1.0
    assert result.own_recall == 1.0
