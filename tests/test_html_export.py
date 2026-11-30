"""Tests for the self-contained HTML spec export."""

import html

from specpipe.html_export import spec_html
from specpipe.schemas import Requirement, Spec


def _spec():
    return Spec(title="Shopping <app> - Specification", requirements=[
        Requirement(id="FR-1", kind="FR", text="Users can sign up.",
                    trace_kind="prd_sentence",
                    trace_ref="Users can sign up.", user_confirmed=True),
        Requirement(id="NFR-1", kind="security",
                    text="OPEN: encryption at rest? - shall be decided",
                    trace_kind="critic", trace_ref="security",
                    user_confirmed=False),
        Requirement(id="NFR-2", kind="performance",
                    text="p95 <= 2s (specified: 500 ms)",
                    trace_kind="human_answer", trace_ref="q1",
                    user_confirmed=True),
    ])


def test_html_export_is_a_full_escaped_document():
    out = spec_html(_spec())
    assert out.startswith("<!DOCTYPE html>")
    assert "<style>" in out and "</html>" in out
    # Title is escaped, not raw markup.
    assert "Shopping &lt;app&gt; - Specification" in out
    assert "Shopping <app>" not in out


def test_html_export_lists_every_requirement_with_source():
    spec = _spec()
    out = spec_html(spec)
    for r in spec.requirements:
        assert r.id in out and html.escape(r.text) in out
    assert "From PRD" in out
    assert "From your answers" in out
    # The OPEN line is labelled and styled as an open item.
    assert "Open item" in out
    assert 'class="open"' in out
    # Summary counts match the spec's own trace report.
    assert "3 requirements" in out
    assert "1 open item" in out


def test_html_export_handles_empty_spec():
    out = spec_html(Spec(title="Empty", requirements=[]))
    assert "no requirement lines" in out
    assert "<table>" not in out


def test_html_export_is_deterministic():
    assert spec_html(_spec()) == spec_html(_spec())
