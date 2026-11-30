"""Null-control check for the oracle's question-to-gap matching.

Asks each document's oracle two sets of "questions":

* ``own``: one question per stripped gap that quotes the gap text (should match ~all);
* ``unrelated``: the requirement texts of a different gold project (should match ~none).

If ``unrelated`` recall is high, the matcher credits gaps to text that does not
target them, and every recall number built on the oracle (Layer 1, Layer 2,
ablations) is inflated by the same amount.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from reqhq.benchmark.gap_injector import GapInjector
from reqhq.benchmark.models import FrozenGoldDocument, GapClause, GoldGapManifest
from reqhq.benchmark.oracle_sim import FrozenOracleSimulator
from reqhq.benchmark.pure_bridge import load_frozen_promise_nfr_gold, load_frozen_pure_gold
from reqhq.evaluation.runner import _extract_keywords, _kind_to_gap_category


class MatcherControlResult(BaseModel):
    """Mean recall of the oracle for targeted vs. unrelated questions."""

    model_config = ConfigDict(extra="forbid")

    n_docs: int = Field(..., ge=0)
    own_recall: float = Field(..., ge=0.0, le=1.0)
    unrelated_recall: float = Field(..., ge=0.0, le=1.0)
    per_doc: dict[str, tuple[float, float]]


def _manifest_for(doc: FrozenGoldDocument, seed: int) -> GoldGapManifest:
    clauses = [
        GapClause(
            clause_id=f"{doc.item_id}-{req['id']}",
            category=_kind_to_gap_category(req["kind"]),
            text=req["text"],
            keywords=_extract_keywords(req["text"]),
        )
        for req in doc.requirements
    ]
    return GapInjector(seed=seed).inject(
        spec_id=doc.item_id, title=doc.item_id, clauses=clauses, drop_ratio=0.30
    ).manifest


def _recall(manifest: GoldGapManifest, questions: list[str]) -> float:
    oracle = FrozenOracleSimulator(manifest)
    for question in questions:
        if question.strip():
            oracle.answer_question(question)
    return oracle.score_session().gap_recall


def run_matcher_control(
    docs: list[FrozenGoldDocument], *, seed: int = 42, offset: int = 7
) -> MatcherControlResult:
    """Score targeted vs. unrelated questions; ``offset`` picks the unrelated project."""
    per_doc: dict[str, tuple[float, float]] = {}
    for idx, doc in enumerate(docs):
        manifest = _manifest_for(doc, seed + idx)
        own_qs = [f"What are the requirements about {c.text}" for c in manifest.stripped_clauses]
        other = docs[(idx + offset) % len(docs)]
        unrelated_qs = [] if other.item_id == doc.item_id else [r["text"] for r in other.requirements]
        per_doc[doc.item_id] = (round(_recall(manifest, own_qs), 4), round(_recall(manifest, unrelated_qs), 4))

    n = len(per_doc)
    own = sum(v[0] for v in per_doc.values()) / n if n else 0.0
    unrelated = sum(v[1] for v in per_doc.values()) / n if n else 0.0
    return MatcherControlResult(
        n_docs=n,
        own_recall=round(own, 4),
        unrelated_recall=round(unrelated, 4),
        per_doc=per_doc,
    )


def load_dev_gold(frozen_root: Path | str = Path("data/frozen")) -> list[FrozenGoldDocument]:
    """Frozen PURE dev gold + PROMISE NFR dev projects (same set the ablations use)."""
    root = Path(frozen_root)
    docs = load_frozen_pure_gold(root, split="dev", strict_fail_closed=False)
    docs.extend(load_frozen_promise_nfr_gold(root, split="dev"))
    return docs


def main(frozen_root: Path | str = Path("data/frozen")) -> str:
    """Run the control on the dev gold and return the result as JSON text."""
    result = run_matcher_control(load_dev_gold(frozen_root))
    return json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True)


__all__ = ["MatcherControlResult", "load_dev_gold", "main", "run_matcher_control"]
