"""Gap keywords must identify a clause, not words every requirement starts with."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from reqhq.benchmark.models import GapCategory, GapClause, GoldGapManifest
from reqhq.benchmark.oracle_sim import _STOPWORDS, FrozenOracleSimulator
from reqhq.evaluation.runner import _GENERIC_KEYWORDS, _extract_keywords


def test_skips_product_and_system_openers() -> None:
    assert _extract_keywords("The product shall provide a searchable catalogue.") == ["searchable", "catalogue"]
    assert _extract_keywords("The system shall allow police personnel to search cases.") == [
        "police",
        "personnel",
        "search",
    ]


def test_limit_still_applies() -> None:
    assert _extract_keywords("alpha123 bravo456 charlie789 delta0123", limit=2) == ["alpha123", "bravo456"]


def test_generic_question_no_longer_reveals_gap() -> None:
    clause = GapClause(
        clause_id="G1",
        category=GapCategory.BOUNDARY,
        text="The product shall display monthly invoices to customers.",
        keywords=_extract_keywords("The product shall display monthly invoices to customers."),
    )
    manifest = GoldGapManifest(
        spec_id="kw",
        seed=1,
        drop_ratio=0.30,
        total_clauses=1,
        stripped_clauses=[clause],
        retained_clauses=[],
    )
    oracle = FrozenOracleSimulator(manifest)
    assert oracle.answer_question("Does the product need a dark mode?").matched_clause_ids == []
    assert oracle.answer_question("How should monthly invoices be shown?").matched_clause_ids == ["G1"]


_words = st.sampled_from(
    sorted(_GENERIC_KEYWORDS | {"system", "shall", "should", "invoice", "latency", "encrypted", "report"})
)


@settings(derandomize=True, max_examples=50, deadline=None)
@given(words=st.lists(_words, min_size=1, max_size=12))
def test_pbt_keywords_never_generic(words: list[str]) -> None:
    keywords = _extract_keywords(" ".join(words))
    assert len(keywords) <= 3
    assert len(set(keywords)) == len(keywords)
    for kw in keywords:
        assert kw not in _GENERIC_KEYWORDS
        assert kw not in _STOPWORDS
        assert len(kw) >= 6
