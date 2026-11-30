"""Read-only governance test for ADR-0028 (B3 scoring, cloud-only ablations, fallback counts)."""

from __future__ import annotations

from pathlib import Path

from reqhq.adr import ADRManager
from reqhq.evaluation import ablations, matcher_control, runner
from reqhq.llm import paced

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_ADR_DIR = REPO_ROOT / "docs" / "adr"
ADR_0028_FILE = (
    "0028-fair-b3-scoring-fail-closed-cloud-only-ablations-fallback-accounting-and-generic-keyword-filtering.md"
)


def test_adr_0028_recorded_and_names_live_symbols() -> None:
    mgr = ADRManager(REAL_ADR_DIR)
    by_num = {rec.number: rec for rec in mgr.list_adrs(include_archived=True)}
    rec = by_num["0028"]
    assert rec.path.name == ADR_0028_FILE
    # Proposed until the team agrees; accepting later is a valid lifecycle step.
    assert rec.status in ("Proposed", "Accepted")
    assert rec.pr_branch == "Anjali"

    actions = [e.action for e in mgr.audit.read_entries() if e.adr_number == "0028"]
    assert actions[:1] == ["created"]

    content = rec.path.read_text(encoding="utf-8")
    for token in (
        "score_no_human_autofill()",
        "--cloud-only",
        "PacedProvider",
        "CloudRunAbortedError",
        "cloud_only_run_meta.json",
        "fallback_batches",
        "_GENERIC_KEYWORDS",
        "matcher_control",
        "docs/eval_validity_notes.md",
    ):
        assert token in content, f"ADR-0028 missing decision detail: {token}"
    assert b"\r\n" not in rec.path.read_bytes()


def test_adr_0028_symbols_exist_in_code() -> None:
    assert callable(ablations.score_no_human_autofill)
    assert "fallback_batches" in ablations.AblationItemRecord.model_fields
    assert "product" in runner._GENERIC_KEYWORDS
    assert callable(matcher_control.run_matcher_control)
    assert issubclass(paced.CloudRunAbortedError, RuntimeError)
