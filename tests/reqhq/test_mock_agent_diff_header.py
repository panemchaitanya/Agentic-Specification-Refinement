"""MockCodingAgent diff patches must carry a correct hunk header."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from reqhq.harness.experiment import MockCodingAgent
from reqhq.harness.models import ExperimentCondition

_HUNK_RE = re.compile(r"^@@ -0,0 \+1,(\d+) @@$", re.MULTILINE)


@pytest.mark.parametrize("condition", list(ExperimentCondition))
def test_hunk_header_matches_added_line_count(condition: ExperimentCondition, tmp_path: Path) -> None:
    result = MockCodingAgent().run_trial(
        case_id="case-diff",
        condition=condition,
        seed=1,
        workspace_dir=tmp_path / "ws",
        bundle_dir=None,
        timeout_seconds=5.0,
    )
    header = _HUNK_RE.search(result.diff_patch)
    assert header is not None
    added = [line for line in result.diff_patch.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert int(header.group(1)) == len(added)
    module_src = (tmp_path / "ws" / "domain_logic.py").read_text(encoding="utf-8")
    assert len(added) == len(module_src.splitlines())
