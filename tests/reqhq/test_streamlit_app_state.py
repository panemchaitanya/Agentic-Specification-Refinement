"""Regression tests for the Streamlit UI (app.py) in demo mode.

Two bugs found while testing the UI by hand:
- answers were lost after "Edit answers" (Streamlit drops a widget's state
  when the widget is not drawn on the result screen), so a second
  "Generate specification" silently removed them from the spec;
- a model error during "Analyze" (quota, network) crashed the page with a
  traceback instead of showing a message.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import requests
from hypothesis import example, given, settings
from hypothesis import strategies as st
from streamlit.testing.v1 import AppTest

import specpipe.pipeline as pipeline
from specpipe.llm import LLMError

APP = str(Path(__file__).resolve().parents[2] / "app.py")

PRD = (
    "Build a secure shopping app. Users can sign up with an email and "
    "password, browse products, add items to a cart and check out. "
    "The checkout must be fast. We store user profile data and order "
    "history. Admins can refund orders."
)


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def _button(at: AppTest, label: str):
    for b in at.button:
        if b.label == label:
            return b
    raise AssertionError(f"button {label!r} not found; have {[b.label for b in at.button]}")


def _to_questions() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    _button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "questions"
    assert at.session_state.questions, "demo PRD should raise at least one question"
    return at


def _human_lines(at: AppTest) -> int:
    return at.session_state.spec.trace_report()["by_source"]["human_answer"]


def _round_trip(answer: str) -> AppTest:
    at = _to_questions()
    qid = at.session_state.questions[0].id
    at.text_input(key=qid).set_value(answer)
    at.run()
    _button(at, "Generate specification").click().run()
    _button(at, "Edit answers").click().run()
    assert at.session_state.stage == "questions"
    return at


def test_answers_survive_edit_answers_and_regenerate() -> None:
    at = _round_trip("AES-256 at rest")
    qid = at.session_state.questions[0].id
    assert at.text_input(key=qid).value == "AES-256 at rest"
    _button(at, "Generate specification").click().run()
    assert not at.exception
    assert _human_lines(at) == 1


def test_cleared_answer_is_not_brought_back() -> None:
    at = _round_trip("AES-256 at rest")
    qid = at.session_state.questions[0].id
    at.text_input(key=qid).set_value("")
    at.run()
    _button(at, "Generate specification").click().run()
    assert _human_lines(at) == 0


def test_start_over_and_new_analysis_forget_old_answers() -> None:
    at = _round_trip("AES-256 at rest")
    _button(at, "Generate specification").click().run()
    _button(at, "Start over").click().run()
    assert at.session_state.stage == "input"
    assert "answers" not in at.session_state
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    _button(at, "Analyze").click().run()
    qid = at.session_state.questions[0].id
    assert at.text_input(key=qid).value == ""


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_product_name_falls_back_to_untitled(name: str) -> None:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.text_area(key="prd_text").set_value(PRD)
    at.text_input(key="title_input").set_value(name)
    at.run()
    _button(at, "Analyze").click().run()
    assert at.session_state.title == "Untitled product"
    _button(at, "Generate specification").click().run()
    assert at.session_state.spec.title == "Untitled product"


def test_model_error_on_analyze_shows_message_not_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fail(*_args, **_kwargs):
        raise LLMError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(pipeline, "analyze", _fail)
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    _button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "input"
    messages = [e.value for e in at.error]
    assert any("model call failed" in m and "429" in m for m in messages)


def test_network_timeout_on_analyze_shows_message_not_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Found with a real Gemini key: a 90 s read timeout is not wrapped in LLMError.
    def _timeout(*_args, **_kwargs):
        raise requests.exceptions.ReadTimeout("Read timed out. (read timeout=90)")

    monkeypatch.setattr(pipeline, "analyze", _timeout)
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.text_area(key="prd_text").set_value(PRD)
    at.run()
    _button(at, "Analyze").click().run()
    assert not at.exception
    assert at.session_state.stage == "input"
    assert any("model call failed" in e.value and "timed out" in e.value for e in at.error)


@settings(derandomize=True, max_examples=15, deadline=None)
@given(
    answer=st.text(
        alphabet=st.characters(min_codepoint=32, max_codepoint=0x2FFF, exclude_categories=("Cs",)),
        min_size=1,
        max_size=40,
    ).filter(lambda s: s.strip())
)
@example(answer="x")
@example(answer="  padded answer  ")
def test_pbt_any_answer_survives_round_trip(answer: str) -> None:
    at = _round_trip(answer)
    qid = at.session_state.questions[0].id
    assert at.text_input(key=qid).value == answer
