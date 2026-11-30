"""Tests for B3 (no-human) scoring from auto-added critic defaults."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from reqhq.benchmark.models import GapCategory, GapClause, GoldGapManifest
from reqhq.elicitation.models import CriticDomain, CriticFinding, FindingSeverity
from reqhq.evaluation import score_no_human_autofill


def _manifest(stripped: list[GapClause], retained_count: int = 3) -> GoldGapManifest:
    retained = [
        GapClause(
            clause_id=f"KEEP-{i}",
            category=GapCategory.BOUNDARY,
            text=f"The system shall keep retained clause number {i}.",
        )
        for i in range(retained_count)
    ]
    return GoldGapManifest(
        spec_id="spec-b3",
        seed=7,
        drop_ratio=0.30,
        total_clauses=len(stripped) + len(retained),
        stripped_clauses=stripped,
        retained_clauses=retained,
    )


def _finding(idx: int, default: str) -> CriticFinding:
    return CriticFinding(
        finding_id=f"F-{idx}",
        req_id="REQ-001",
        critic=CriticDomain.NON_FUNCTIONAL_QUALITY,
        severity=FindingSeverity.MAJOR,
        title="gap",
        description="missing quality requirement",
        suggested_question="What is expected here?",
        recommended_default=default,
    )


ENCRYPT = GapClause(
    clause_id="GAP-1",
    category=GapCategory.SECURITY,
    text="All stored passwords shall be encrypted with salted hashing.",
    keywords=["encrypted"],
)
LATENCY = GapClause(
    clause_id="GAP-2",
    category=GapCategory.NFR,
    text="Search results shall load within two seconds.",
    keywords=["two seconds"],
)


def test_matching_default_recovers_gap_without_questions() -> None:
    metrics = score_no_human_autofill(
        _manifest([ENCRYPT, LATENCY]),
        [_finding(1, "Passwords must be encrypted at rest."), _finding(2, "Add audit logging.")],
    )
    assert metrics.matched_gaps == 1
    assert metrics.total_gaps == 2
    assert metrics.gap_recall == 0.5
    assert metrics.precision == 0.5
    assert metrics.total_questions == 0
    assert metrics.questions_to_convergence == 0
    assert metrics.redundant_question_rate == 0.0


def test_blank_defaults_are_not_adopted() -> None:
    metrics = score_no_human_autofill(_manifest([ENCRYPT]), [_finding(1, ""), _finding(2, "   ")])
    assert metrics.gap_recall == 0.0
    assert metrics.precision == 0.0
    assert metrics.f1 == 0.0
    assert metrics.total_questions == 0


def test_no_findings_scores_zero() -> None:
    metrics = score_no_human_autofill(_manifest([ENCRYPT]), [])
    assert metrics.gap_recall == 0.0
    assert metrics.total_questions == 0


def test_duplicate_default_does_not_inflate_precision() -> None:
    same = "Passwords must be encrypted at rest."
    metrics = score_no_human_autofill(_manifest([ENCRYPT]), [_finding(1, same), _finding(2, same)])
    assert metrics.gap_recall == 1.0
    assert metrics.precision == 0.5


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    defaults=st.lists(
        st.sampled_from(
            [
                "",
                "Passwords must be encrypted at rest.",
                "Pages shall load within two seconds.",
                "Add audit logging for admin actions.",
                "Provide user training material.",
            ]
        ),
        max_size=8,
    )
)
def test_pbt_autofill_metrics_stay_in_bounds(defaults: list[str]) -> None:
    findings = [_finding(i, text) for i, text in enumerate(defaults)]
    metrics = score_no_human_autofill(_manifest([ENCRYPT, LATENCY]), findings)
    adopted = [text for text in defaults if text.strip()]
    assert metrics.total_questions == 0
    assert 0 <= metrics.matched_gaps <= min(metrics.total_gaps, len(adopted))
    assert 0.0 <= metrics.gap_recall <= 1.0
    assert 0.0 <= metrics.precision <= 1.0
    assert 0.0 <= metrics.f1 <= 1.0
    if not adopted:
        assert metrics.gap_recall == 0.0
