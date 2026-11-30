"""Data contracts for the ReqHQ specification-refinement pipeline.

These schemas are the stable contracts every stage depends on:
FR/NFR records with trace, critic findings with a pointer to the PRD
sentence that caused them, human questions, and the final spec.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

# NFR category taxonomy from the proposal's completeness penalty.
NFR_CATEGORIES = [
    "security",
    "performance",
    "scalability",
    "reliability",
    "usability",
    "other",
]

# Trace source kinds: where a spec line came from.
TRACE_PRD = "prd_sentence"
TRACE_CRITIC = "critic"
TRACE_HUMAN = "human_answer"


@dataclass
class Requirement:
    """One functional or non-functional requirement with its trace."""
    id: str
    kind: str  # "FR" or an NFR category from NFR_CATEGORIES
    text: str
    trace_kind: str  # TRACE_PRD / TRACE_CRITIC / TRACE_HUMAN
    trace_ref: str  # PRD sentence quote, critic name, or question id
    # Whether a human actually stated or answered this line:
    # True for PRD-stated and human-answered lines, False for lines a
    # critic auto-applied (vague fixes) or left OPEN. None = legacy/unknown.
    user_confirmed: Optional[bool] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Finding:
    """A critic's report of a missing or vague NFR.

    prd_sentence is the exact PRD sentence that caused the flag.
    kind is "missing_context" (needs business input) or "vague"
    (present but unquantified) or "conflict" (clashes with another finding).
    """
    critic: str  # "security" | "architecture" | "performance"
    category: str  # NFR category
    kind: str  # "missing_context" | "vague" | "conflict"
    issue: str  # what is missing or vague
    suggestion: str  # the NFR text the critic proposes
    prd_sentence: str  # exact sentence that caused the flag
    reason: str  # why this matters
    conflicts_with: Optional[str] = None  # other critic name, for conflicts

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Question:
    """A targeted question for the human."""
    id: str
    text: str
    context: str  # why the pipeline is asking (which findings)
    finding_refs: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# Version of the downloaded spec JSON shape. Files saved before this
# field existed are version 1; resume accepts any version up to the
# current one so older downloads keep loading.
SPEC_SCHEMA_VERSION = 2


@dataclass
class Spec:
    """The final, trace-linked specification."""
    title: str
    requirements: list = field(default_factory=list)  # list[Requirement]

    def to_dict(self) -> dict:
        return {"schema_version": SPEC_SCHEMA_VERSION,
                "title": self.title,
                "requirements": [r.to_dict() for r in self.requirements]}

    def trace_report(self) -> dict:
        """Count of spec lines by trace source; every line must be traced."""
        counts = {TRACE_PRD: 0, TRACE_CRITIC: 0, TRACE_HUMAN: 0}
        untraced = 0
        for r in self.requirements:
            if r.trace_kind in counts:
                counts[r.trace_kind] += 1
            else:
                untraced += 1
        unconfirmed = sum(1 for r in self.requirements
                          if r.user_confirmed is False)
        return {"by_source": counts, "untraced": untraced,
                "user_unconfirmed": unconfirmed,
                "total": len(self.requirements)}


def spec_from_dict(data) -> Spec:
    """Rebuild a Spec from its downloaded JSON form, or raise ValueError
    with a message the UI can show as-is.

    Accepts unknown extra keys so newer exports stay loadable; requires a
    non-empty title and well-formed requirement lines.
    """
    if not isinstance(data, dict):
        raise ValueError("This file is not a ReqHQ spec (it should be a "
                         "JSON object with a title and requirements).")
    version = data.get("schema_version", 1)
    if not isinstance(version, int) or isinstance(version, bool):
        raise ValueError("This spec file has an invalid schema_version; "
                         "it may be corrupt.")
    if version > SPEC_SCHEMA_VERSION:
        raise ValueError(
            f"This spec was saved by a newer version of ReqHQ (schema "
            f"v{version}); update the app and try again.")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("This spec file has no title; it may be corrupt "
                         "or from a different tool.")
    reqs = data.get("requirements")
    if not isinstance(reqs, list):
        raise ValueError("This spec file has no requirements list; it may "
                         "be corrupt or from a different tool.")
    out = []
    for i, item in enumerate(reqs, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Requirement {i} is malformed in this file.")
        fields = {k: item.get(k) for k in
                  ("id", "kind", "text", "trace_kind", "trace_ref")}
        if any(not isinstance(v, str) for v in fields.values()):
            raise ValueError(f"Requirement {i} is missing fields in this "
                             "file; it may be from an older version.")
        uc = item.get("user_confirmed")
        if uc is not None and not isinstance(uc, bool):
            raise ValueError(f"Requirement {i} has an invalid "
                             "user_confirmed flag in this file.")
        out.append(Requirement(user_confirmed=uc, **fields))
    return Spec(title=title.strip(), requirements=out)
