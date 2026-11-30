"""UI tests for the ReqHQ Streamlit app (demo mode, no API key needed).

These exercise the three-screen flow end to end with Streamlit's AppTest
runner. The deterministic MockLLM keeps them offline and repeatable.
"""
import csv
import io
import json
import os

import pytest
from streamlit.testing.v1 import AppTest

from specpipe.schemas import Requirement, Spec

PRD = ("Build a secure shopping app. Users can sign up with an email and "
       "password, browse products, add items to a cart and check out. "
       "The checkout must be fast. We store user profile data and order "
       "history. Admins can refund orders.")

APP = os.path.join(os.path.dirname(__file__), "..", "app.py")


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    # Force demo mode so tests never touch the real model.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def run_app():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    return at


def button(at, label):
    for b in at.button:
        if b.label == label:
            return b
    raise AssertionError(f"button {label!r} not found; "
                         f"have {[b.label for b in at.button]}")


def test_input_screen_shows_demo_banner():
    at = run_app()
    assert at.session_state.stage == "input"
    assert any("Demo mode" in i.value for i in at.info)
    assert any("ReqHQ" in h.value for h in at.title)


def test_analyze_disabled_without_prd():
    at = run_app()
    assert button(at, "Analyze").disabled


def test_sample_loads_without_clobbering_edits():
    at = run_app()
    at.text_area(key="prd_text").set_value("My own product idea.")
    at.run()
    assert at.session_state.prd_text == "My own product idea."
    # Picking a sample loads it...
    at.selectbox(key="sample_choice").set_value("Shopping app (demo)")
    at.run()
    assert at.session_state.prd_text.startswith("Build a secure shopping app")
    # ...and a later edit is kept, not overwritten by a rerun.
    at.text_area(key="prd_text").set_value("Edited sample text.")
    at.run()
    assert at.session_state.prd_text == "Edited sample text."


def analyze_to_questions(at):
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "questions"
    return at


def test_questions_screen_shows_trace_evidence():
    at = analyze_to_questions(run_app())
    # Draft FRs show their traced PRD sentence; findings show the causing
    # PRD sentence, reason, and whether they escalate to the user.
    all_md = "\n".join(m.value for m in at.markdown)
    assert 'Caused by PRD: "' in all_md
    assert "Why it matters:" in all_md
    assert "You are asked about this" in all_md
    assert "Auto-resolved into the spec" in all_md
    assert "From PRD:" in all_md


def test_full_flow_to_result_and_back():
    at = analyze_to_questions(run_app())
    # Answer the first question only; the rest become open items.
    questions = at.session_state.questions
    at.text_input(key=questions[0].id).set_value("AES-256 at rest")
    at.run()
    button(at, "Generate specification").click().run()
    assert not at.exception
    assert at.session_state.stage == "result"
    spec = at.session_state.spec
    report = spec.trace_report()
    assert report["untraced"] == 0
    assert report["by_source"]["human_answer"] == 1
    assert report["by_source"]["prd_sentence"] > 0
    assert report["by_source"]["critic"] > 0
    # Both download buttons exist.
    labels = [d.label for d in at.download_button]
    assert "Download spec (JSON)" in labels
    assert "Download spec (Markdown)" in labels
    # Edit answers goes back, state kept.
    button(at, "Edit answers").click().run()
    assert at.session_state.stage == "questions"
    button(at, "Generate specification").click().run()
    assert at.session_state.stage == "result"
    # Start over resets to a clean input screen.
    button(at, "Start over").click().run()
    assert at.session_state.stage == "input"
    assert "spec" not in at.session_state
    assert "draft" not in at.session_state


def test_open_items_marked_when_unanswered():
    at = analyze_to_questions(run_app())
    button(at, "Generate specification").click().run()
    assert not at.exception
    spec = at.session_state.spec
    opens = [r for r in spec.requirements if r.text.startswith("OPEN:")]
    assert len(opens) == len(at.session_state.get("questions", []))
    all_md = "\n".join(m.value for m in at.markdown)
    assert "Open item - unanswered" in all_md



def test_demo_caption_on_all_screens():
    at = analyze_to_questions(run_app())
    assert any("Demo mode" in c.value and "not refinement quality" in c.value
               for c in at.caption)
    button(at, "Generate specification").click().run()
    assert not at.exception
    assert any("Demo mode" in c.value and "not refinement quality" in c.value
               for c in at.caption)
    # Trace-coverage honesty caption on the result screen.
    assert any("not whether" in c.value and "correct" in c.value
               for c in at.caption)


def test_auto_apply_note_when_questions_exist():
    at = analyze_to_questions(run_app())
    assert any("added automatically without your approval" in c.value
               for c in at.caption)


def test_open_items_panel_lists_unanswered():
    at = analyze_to_questions(run_app())
    button(at, "Generate specification").click().run()
    assert not at.exception
    spec = at.session_state.spec
    n_open = len([r for r in spec.requirements if r.text.startswith("OPEN:")])
    assert n_open > 0
    headings = [s.value for s in at.subheader]
    assert f"Open items ({n_open})" in headings
    # The panel comes before the grouped requirement sections.
    fr_heading = next(h for h in headings
                      if h.startswith("Functional requirements"))
    assert headings.index(f"Open items ({n_open})") < headings.index(fr_heading)


def test_source_filter_limits_shown_lines():
    at = analyze_to_questions(run_app())
    questions = at.session_state.questions
    at.text_input(key=questions[0].id).set_value("AES-256 at rest").run()
    button(at, "Generate specification").click().run()
    spec = at.session_state.spec
    n_prd = len([r for r in spec.requirements
                 if r.trace_kind == "prd_sentence"])
    at.selectbox(key="source_filter").set_value("From PRD").run()
    assert not at.exception
    assert any(f"Showing {n_prd} of {len(spec.requirements)}" in c.value
               for c in at.caption)
    at.selectbox(key="source_filter").set_value("Open items").run()
    assert not at.exception
    assert any("listed in the panel above" in c.value for c in at.caption)


def load_app_module():
    """Load app.py once in bare mode to reach its pure export helpers."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("reqhq_app", APP)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_csv_download_covers_every_spec_line():
    # The result screen exposes the CSV button...
    at = analyze_to_questions(run_app())
    questions = at.session_state.questions
    at.text_input(key=questions[0].id).set_value("AES-256 at rest").run()
    button(at, "Generate specification").click().run()
    assert not at.exception
    spec = at.session_state.spec
    dl = next(d for d in at.download_button
              if d.label == "Download traceability (CSV)")
    assert dl is not None
    # ...and the helper behind it emits one row per spec line with the
    # right source labels (AppTest cannot read download payloads).
    mod = load_app_module()
    rows = list(csv.reader(io.StringIO(mod.spec_csv(spec))))
    assert rows[0] == ["id", "kind", "source", "user_confirmed", "text"]
    assert len(rows) == len(spec.requirements) + 1
    # The one answered question becomes exactly one human-sourced row.
    assert sum(1 for row in rows[1:] if row[2] == "From your answers") == 1
    # Unanswered escalations are labelled Open item, not From critics.
    opens = [row for row in rows[1:] if row[4].startswith("OPEN:")]
    assert opens and all(row[2] == "Open item" for row in opens)


def test_csv_ignores_filter_and_tracks_edited_answers():
    at = analyze_to_questions(run_app())
    questions = at.session_state.questions
    at.text_input(key=questions[0].id).set_value("AES-256 at rest").run()
    button(at, "Generate specification").click().run()
    mod = load_app_module()
    # The export always covers every line, even with a filter active.
    at.selectbox(key="source_filter").set_value("From PRD").run()
    spec = at.session_state.spec
    rows = list(csv.reader(io.StringIO(mod.spec_csv(spec))))
    assert len(rows) == len(spec.requirements) + 1
    # Editing an answer and regenerating updates the export.
    button(at, "Edit answers").click().run()
    at.text_input(key=questions[0].id).set_value("AES-256, keys in KMS").run()
    button(at, "Generate specification").click().run()
    assert not at.exception
    spec = at.session_state.spec
    rows = list(csv.reader(io.StringIO(mod.spec_csv(spec))))
    assert len(rows) == len(spec.requirements) + 1
    human = [row for row in rows[1:] if row[2] == "From your answers"]
    assert len(human) == 1 and "keys in KMS" in human[0][4]


def test_download_slug_from_title():
    mod = load_app_module()
    assert mod.download_slug("Shopping app") == "shopping-app"
    assert mod.download_slug("My Cool PRD v2") == "my-cool-prd-v2"
    # Empty or punctuation-only titles fall back to a safe name.
    assert mod.download_slug("!!!") == "specification"


def test_result_screen_names_downloads_and_counts_open_items():
    at = analyze_to_questions(run_app())
    questions = at.session_state.questions
    at.text_input(key=questions[0].id).set_value("AES-256 at rest").run()
    button(at, "Generate specification").click().run()
    assert not at.exception
    # Downloads carry the spec title instead of generic file names
    # (AppTest cannot read file names off the button, so assert the
    # helper that feeds them).
    mod = load_app_module()
    spec = at.session_state.spec
    names = mod.download_names(spec)
    slug = mod.download_slug(spec.title)
    assert slug == spec.title.lower().replace(" ", "-")
    assert names["json"] == f"{slug}.spec.json"
    assert names["md"] == f"{slug}.spec.md"
    assert names["csv"] == f"{slug}.traceability.csv"
    # The open-items count is a top-level metric, not buried in a panel.
    metrics = {m.label: m.value for m in at.metric}
    assert int(metrics["Open items"]) >= 1


def test_questions_come_before_the_evidence_and_show_progress():
    at = run_app()
    at.selectbox[0].select("Shopping app (demo)").run()
    button(at, "Analyze").click().run()
    assert not at.exception
    headings = [s.value for s in at.subheader]
    first_q = headings.index("Questions for you")
    assert all(not h.startswith(("Draft requirements", "Critic findings"))
               for h in headings[:first_q])
    assert any("0 of" in c.value and "answered" in c.value for c in at.caption)
    at.text_input[0].set_value("Encrypt at rest with AES-256").run()
    assert any("1 of" in c.value and "answered" in c.value for c in at.caption)


def _resumed_spec():
    return Spec(title="Resumed product", requirements=[
        Requirement(id="FR-1", kind="FR", text="Users can sign up.",
                    trace_kind="prd_sentence",
                    trace_ref="Users can sign up.", user_confirmed=True),
        Requirement(id="NFR-SEC-1", kind="security",
                    text="OPEN: encryption at rest?",
                    trace_kind="human_answer", trace_ref="q1",
                    user_confirmed=False),
    ])


def test_input_screen_offers_spec_resume_uploader():
    at = run_app()
    up = next(u for u in at.file_uploader if u.key == "spec_upload")
    assert "resume from a downloaded spec" in up.label


def test_short_prd_shows_friendly_error():
    at = run_app()
    at.text_area(key="prd_text").set_value("Build an app.")
    at.run()
    button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "input"
    assert any("very short" in e.value for e in at.error)


def test_resumed_spec_result_screen_hides_edit_answers():
    at = run_app()
    at.session_state.spec = _resumed_spec()
    at.session_state.stage = "result"
    at.run()
    assert not at.exception
    assert at.session_state.stage == "result"
    # No Edit answers button without this session's findings...
    assert all(b.label != "Edit answers" for b in at.button)
    assert any("Resumed from a downloaded spec" in c.value
               for c in at.caption)
    # ...but the spec itself renders fully: metrics, open item, downloads.
    metric_labels = [m.label for m in at.metric]
    assert "Open items" in metric_labels
    labels = [d.label for d in at.download_button]
    assert "Download spec (JSON)" in labels
    all_md = "\n".join(m.value for m in at.markdown)
    assert "Users can sign up." in all_md
    # Start over still works from a resumed spec.
    button(at, "Start over").click().run()
    assert at.session_state.stage == "input"
    assert "spec" not in at.session_state


def test_empty_spec_shows_empty_state():
    at = run_app()
    at.session_state.spec = Spec(title="Nothing here", requirements=[])
    at.session_state.stage = "result"
    at.run()
    assert not at.exception
    assert any("no requirement lines" in w.value for w in at.warning)


def test_answer_hint_helper_maps_categories():
    mod = load_app_module()
    from specpipe.schemas import Finding, Question
    q = Question(id="q1", text="t", context="c", finding_refs=["enc?"])
    findings = [Finding(critic="security", category="security",
                        kind="missing_context", issue="enc?",
                        suggestion="s", prd_sentence="p", reason="r")]
    assert "AES-256" in mod.answer_hint(q, findings)
    findings[0].category = "usability"
    assert mod.answer_hint(q, findings) is None


def test_questions_screen_shows_answer_hints():
    at = analyze_to_questions(run_app())
    hints = [c.value for c in at.caption if c.value.startswith("A good answer")]
    assert hints, "expected at least one answer hint caption"
    assert any("AES-256" in h for h in hints)


def test_result_screen_offers_html_download():
    at = analyze_to_questions(run_app())
    button(at, "Generate specification").click().run()
    assert not at.exception
    labels = [d.label for d in at.download_button]
    assert "Download spec (HTML)" in labels
    mod = load_app_module()
    names = mod.download_names(at.session_state.spec)
    assert names["html"].endswith(".spec.html")
    assert names["html"].startswith(mod.download_slug(
        at.session_state.spec.title))


def test_model_failure_offers_retry_and_recovers(monkeypatch):
    from specpipe.llm import LLMError, MockLLM
    real = MockLLM.complete

    def boom(self, system, user, temperature=0.2):
        raise LLMError("quota exceeded")

    monkeypatch.setattr(MockLLM, "complete", boom)
    at = run_app()
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "input"
    assert any("quota exceeded" in e.value for e in at.error)
    assert "Retry analysis" in [b.label for b in at.button]
    # Model recovers: Retry succeeds and moves on, clearing the error.
    monkeypatch.setattr(MockLLM, "complete", real)
    button(at, "Retry analysis").click().run()
    assert not at.exception
    assert at.session_state.stage == "questions"
    assert "analysis_error" not in at.session_state


def test_badge_and_text_colours_meet_wcag_aa():
    import re

    def lum(h):
        h = h.lstrip("#")
        ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(ch[0]) + 0.7152 * f(ch[1]) + 0.0722 * f(ch[2])

    def ratio(a, b):
        hi, lo = sorted([lum(a), lum(b)], reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    src = io.open(APP, encoding="utf-8").read()
    pairs = re.findall(r"background:\s*(#[0-9a-fA-F]{6});[^}]*?"
                       r"color:\s*(#[0-9a-fA-F]{6})", src)
    assert len(pairs) >= 10
    for bg, fg in pairs:
        assert ratio(bg, fg) >= 4.5, (bg, fg, ratio(bg, fg))
    # Secondary text on the white page background.
    assert ratio("#ffffff", "#6b7280") >= 4.5


def test_readiness_banner_and_suggestion_buttons():
    at = analyze_to_questions(run_app())
    # Every escalated question offers the critic's own wording.
    labels = [b.label for b in at.button]
    assert any(l.startswith("Use the critic's suggestion for Q1")
               for l in labels)
    button(at, "Use the critic's suggestion for every unanswered question"
           ).click().run()
    assert not at.exception
    for q in at.session_state.questions:
        assert str(at.session_state[q.id]).strip()
    button(at, "Generate specification").click().run()
    assert not at.exception
    spec = at.session_state.spec
    assert not [r for r in spec.requirements if r.text.startswith("OPEN:")]
    html_all = "\n".join(m.value for m in at.markdown)
    assert "Complete:" in html_all
    # The finished spec is remembered for this session and reopenable.
    assert [h.title for h in at.session_state.history] == [spec.title]
    assert any(b.label == spec.title for b in at.sidebar.button)


def test_search_filters_requirement_lines():
    at = analyze_to_questions(run_app())
    button(at, "Generate specification").click().run()
    at.text_input(key="req_search").set_value("zzz-no-such-text").run()
    assert not at.exception
    assert any("0 lines match" in c.value for c in at.caption)


def test_derive_title_and_privacy_note():
    mod = load_app_module()
    sample = "Classroom poll (demo)"
    assert mod.derive_title("Untitled product", sample,
                            mod.SAMPLES[sample]) == "Classroom poll"
    assert mod.derive_title("Acme", sample, mod.SAMPLES[sample]) == "Acme"
    assert mod.derive_title("", "", "free text") == "Untitled product"
    assert mod.derive_title("", "", "# Pet Portal\nUsers book vets.") == "Pet Portal"
    assert mod.derive_title("", "", "Pet Portal\nUsers book vets online.") == "Pet Portal"
    assert mod.derive_title("", "", "Users book vets online. More text.\nx") == "Untitled product"
    assert mod.derive_title("Acme", "", "# Pet Portal\nx") == "Acme"
    assert "stays on this server" in mod.privacy_note("Demo mode")
    assert "Gemini" in mod.privacy_note("Gemini")


def test_oversized_prd_is_capped():
    at = run_app()
    assert at.text_area(key="prd_text").max_chars == 20000


def test_accepting_critic_lines_confirms_them():
    at = analyze_to_questions(run_app())
    button(at, "Use the critic's suggestion for every unanswered question"
           ).click().run()
    button(at, "Generate specification").click().run()
    spec = at.session_state.spec
    before = [r for r in spec.requirements if r.user_confirmed is False]
    assert before
    accept = next(b for b in at.button if b.label.startswith("Accept the "))
    accept.click().run()
    assert not at.exception
    spec = at.session_state.spec
    assert not [r for r in spec.requirements if r.user_confirmed is False]
    assert not [b for b in at.button if b.label.startswith("Accept the ")]
    assert "Complete: every line is traced and confirmed" in "\n".join(
        m.value for m in at.markdown)


def test_kept_critic_wording_is_not_repeated():
    from specpipe.pipeline import _answered_text
    assert _answered_text("Use TLS 1.3.", "Use TLS 1.3") == "Use TLS 1.3"
    assert _answered_text("p95 <= 2s", "500 ms") == "p95 <= 2s (specified: 500 ms)"
    assert _answered_text("", "500 ms") == "500 ms"
