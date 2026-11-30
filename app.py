"""ReqHQ - Agentic Specification Refinement (Streamlit UI).

Three screens: Input -> Questions -> Result.
The UI is a thin shell; all pipeline logic lives in src/specpipe and is
reached only through pipeline.analyze() / pipeline.finalize() and the
dataclasses in schemas.py. UI lane scope: this file and .streamlit/ only.
"""
import csv
import html
import io
import json
import re
import sys
from pathlib import Path

import requests
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from specpipe.llm import GeminiLLM, MockLLM, LLMError  # noqa: E402
from specpipe.pipeline import analyze, finalize  # noqa: E402
from specpipe.html_export import spec_html  # noqa: E402
from specpipe.upload import decode_prd_upload, decode_spec_upload  # noqa: E402
from specpipe.schemas import (  # noqa: E402
    NFR_CATEGORIES, TRACE_CRITIC, TRACE_HUMAN, TRACE_PRD,
)

MAX_LLM_RUNS_PER_SESSION = 10  # abuse guard for the shared free-tier key on a public URL
MIN_PRD_WORDS = 8  # below this there is nothing meaningful to analyse

MAX_PRD_CHARS = 20000  # keeps one request inside the free-tier model limits
TITLE_PLACEHOLDER = "Untitled product"

st.set_page_config(
    page_title="ReqHQ - turn a product idea into a traceable spec",
    page_icon="📋", layout="wide",
    menu_items={"About": "ReqHQ turns a rough product description into a "
                         "complete, trace-linked requirements spec. Every "
                         "line names its source: a PRD sentence, a critic, "
                         "or your answer."})

SAMPLES = {
    "Shopping app (demo)": (
        "Build a secure shopping app. Users can sign up with an email and "
        "password, browse products, add items to a cart and check out. "
        "The checkout must be fast. We store user profile data and order "
        "history. Admins can refund orders."),
    "Classroom poll (demo)": (
        "Teachers can create a poll with up to 4 options and share a join "
        "code. Students join with the code and vote once. Teachers see "
        "results live. The app should handle a full classroom."),
}

KIND_LABEL = {"missing_context": "Missing context",
              "vague": "Vague wording",
              "conflict": "Conflict"}
KIND_CLASS = {"missing_context": "b-kind-mc",
              "vague": "b-kind-vague",
              "conflict": "b-kind-conflict"}
TRACE_LABEL = {TRACE_PRD: "PRD", TRACE_CRITIC: "Critic",
               TRACE_HUMAN: "Your answer"}
TRACE_CLASS = {TRACE_PRD: "t-prd", TRACE_CRITIC: "t-critic",
               TRACE_HUMAN: "t-human"}
CRITIC_ICON = {"security": "🛡", "architecture": "🏗", "performance": "⚡"}

CSS = """
<style>
/* Keep wide layout readable */
.block-container {max-width: 1080px; padding-top: 2.5rem;}

/* Wizard step indicator */
.steps {display: flex; align-items: center; gap: 10px; margin: 2px 0 20px 0;}
.step {display: flex; align-items: center; gap: 7px; font-size: 14px; color: #6b7280;}
.step .num {width: 24px; height: 24px; border-radius: 50%; background: #e5e7eb;
  color: #374151; display: inline-flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 600;}
.step.active {color: #111827; font-weight: 600;}
.step.active .num {background: #4F6BED; color: #ffffff;}
.step.done .num {background: #d1fae5; color: #065f46;}
.step-sep {width: 42px; height: 1px; background: #e5e7eb;}

/* Badges and trace chips */
.badge {display: inline-block; padding: 1px 9px; border-radius: 999px;
  font-size: 12px; font-weight: 600; margin: 0 4px 2px 0; white-space: nowrap;}
.b-fr {background: #eff6ff; color: #1d4ed8;}
.b-nfr {background: #f5f3ff; color: #6d28d9;}
.b-kind-mc {background: #fee2e2; color: #b91c1c;}
.b-kind-vague {background: #fef3c7; color: #92400e;}
.b-kind-conflict {background: #ffedd5; color: #c2410c;}
.b-ask {background: #fee2e2; color: #b91c1c;}
.b-auto {background: #d1fae5; color: #065f46;}
.b-open {background: #fee2e2; color: #b91c1c;}
.t-prd {background: #dbeafe; color: #1e40af;}
.t-critic {background: #ffedd5; color: #9a3412;}
.t-human {background: #d1fae5; color: #065f46;}

/* Cards and quotes */
.req-card {border: 1px solid #e5e7eb; border-radius: 10px;
  padding: 10px 14px; margin: 0 0 8px 0;}
.req-card .trace {font-size: 12.5px; color: #6b7280; margin-top: 4px;}
.quote {border-left: 3px solid #d1d5db; padding: 2px 10px; color: #4b5563;
  font-style: italic; margin: 4px 0 6px 0; font-size: 13.5px;}
.small-note {font-size: 12.5px; color: #6b7280;}

/* Landing: value line and three-step explainer */
.lede {font-size: 18px; line-height: 1.5; margin: 0 0 14px 0;}
.how {display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
  margin: 6px 0 18px 0;}
.how .how-card {border: 1px solid rgba(128,128,128,0.35); border-radius: 10px;
  padding: 10px 14px; font-size: 14px; line-height: 1.45;}
.how .how-card b {display: block; margin-bottom: 2px;}

/* Result readiness banner */
.ready {border-radius: 10px; padding: 12px 16px; margin: 0 0 12px 0;
  font-size: 15px; line-height: 1.45;}
.ready-ok {background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0;}
.ready-open {background: #fffbeb; color: #92400e; border: 1px solid #fde68a;}

/* Phones and narrow windows */
@media (max-width: 640px) {
  .block-container {padding: 1rem 1rem 3rem 1rem;}
  h1 {font-size: 1.7rem !important; line-height: 1.2 !important;
      padding-top: 0.25rem !important;}
  h2, h3 {font-size: 1.25rem !important;}
  .steps {gap: 6px; margin-bottom: 12px;}
  .step {font-size: 13px;}
  .step:not(.active) .lbl {display: none;}
  .step-sep {width: 18px;}
  [data-testid="stFileUploaderDropzone"] {padding: 0.6rem;}
  [data-testid="stFileUploaderDropzoneInstructions"] {display: none;}
  [data-testid="stButton"], [data-testid="stDownloadButton"],
  [data-testid="stButton"] button, [data-testid="stDownloadButton"] button,
  .stButton, .stDownloadButton, .stButton > button,
  .stDownloadButton > button {width: 100% !important;}
  .stElementContainer:has(.stButton), .stElementContainer:has(.stDownloadButton),
  [data-testid="stElementContainer"]:has([data-testid="stButton"]),
  [data-testid="stElementContainer"]:has([data-testid="stDownloadButton"])
    {width: 100% !important;}
  [data-testid="stMetricValue"] {font-size: 1.5rem !important;}
  [data-testid="stMetric"] {padding: 0 !important;}
  .how {grid-template-columns: 1fr;}
  .lede {font-size: 16px;}
  .req-card {padding: 8px 10px;}
}
</style>
"""

STEPS = [("input", "Describe"), ("questions", "Review & answer"),
         ("result", "Specification")]


def esc(text):
    """HTML-escape any string that came from the user or the model."""
    return html.escape(str(text), quote=True)


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def steps(current):
    """Render the three-step wizard indicator."""
    order = [k for k, _ in STEPS]
    idx = order.index(current)
    parts = ['<div class="steps">']
    for i, (key, label) in enumerate(STEPS):
        cls = "step active" if i == idx else ("step done" if i < idx else "step")
        parts.append(f'<div class="{cls}"><span class="num">{i + 1}</span>'
                     f'<span class="lbl">{esc(label)}</span></div>')
        if i < len(STEPS) - 1:
            parts.append('<div class="step-sep"></div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def get_llm():
    """Pick the real model when a key is configured, else the demo mock."""
    if st.session_state.get("force_demo"):
        return MockLLM(), ("Demo mode (model unavailable - deterministic "
                           "mock)")
    key = None
    try:
        key = st.secrets.get("GEMINI_API_KEY", None)
    except Exception:
        key = None
    import os
    if key or os.environ.get("GEMINI_API_KEY"):
        try:
            return GeminiLLM(api_key=key), "Gemini"
        except LLMError:
            pass
    return MockLLM(), "Demo mode (no API key - deterministic mock)"


def go(stage):
    st.session_state.stage = stage
    st.rerun()


def sidebar(mode):
    with st.sidebar:
        st.header("ReqHQ")
        st.caption("Turn a rough product description into a complete, "
                   "trace-linked specification.")
        st.markdown(f"**Model mode:** {esc(mode)}")
        if mode != "Gemini":
            st.caption("Demo mode shows the full flow with a deterministic "
                       "mock; it is not model-quality output.")
        st.divider()
        st.caption("How it works: an orchestrator drafts functional "
                   "requirements; Security, Architecture and Performance "
                   "critics flag missing or vague NFRs; only unresolved "
                   "gaps and conflicts are escalated to you. Every final "
                   "line is traced to a PRD sentence, a critic, or your "
                   "answer.")
        hist = st.session_state.get("history", [])
        if hist:
            st.markdown("**Recent specs (this session)**")
            for i, h in enumerate(hist):
                st.button(h.title, key=f"hist_{i}", on_click=open_history,
                          args=(i,), use_container_width=True)
            st.caption("Download a spec to keep it. History is cleared "
                       "when you close the tab.")
        st.caption("Privacy: " + privacy_note(mode))
        st.divider()
        st.caption("Built by Team ReqHQ - Autonomous Software Engineering "
                   "(CS6.403), IIIT-H, Monsoon 2026.")


def remember(spec):
    """Keep finished specs for this browser session so the user can go
    back to an earlier one without re-uploading it."""
    hist = st.session_state.setdefault("history", [])
    hist[:] = [h for h in hist if h.title != spec.title]
    hist.insert(0, spec)
    del hist[8:]


def open_history(i):
    hist = st.session_state.get("history", [])
    if i >= len(hist):
        return
    spec = hist[i]
    for k in ("prd", "draft", "findings", "questions", "answers"):
        st.session_state.pop(k, None)
    st.session_state.spec = spec
    st.session_state.title = spec.title
    st.session_state.stage = "result"


def privacy_note(mode):
    """Say plainly where the user's text goes."""
    if mode == "Gemini":
        return ("your description is sent to Google's Gemini API to be "
                "analysed. Nothing is stored by ReqHQ after you close the "
                "tab.")
    return ("in demo mode your text stays on this server and is processed "
            "by a built-in mock. Nothing is stored after you close the "
            "tab.")


def derive_title(name, sample_choice, prd):
    """A usable spec title: the user's name, else the chosen sample's name,
    else a name taken from the first line of the PRD, else a placeholder."""
    name = (name or "").strip()
    if name and name != TITLE_PLACEHOLDER:
        return name
    if sample_choice and SAMPLES.get(sample_choice) == prd:
        return re.sub(r"\s*\(demo\)\s*$", "", sample_choice)
    return title_from_prd(prd) or name or TITLE_PLACEHOLDER


def title_from_prd(prd):
    """A name from the PRD itself: a markdown heading, or a short first line
    that is followed by more text and does not read as a sentence."""
    lines = [l.strip() for l in (prd or "").splitlines() if l.strip()]
    if not lines:
        return ""
    first = lines[0]
    if first.startswith("#"):
        return first.lstrip("#").strip()[:60]
    if len(lines) > 1 and len(first) <= 50 and not first.endswith((".", "?", "!", ":")):
        return first
    return ""


def readiness(spec):
    """Plain-language state of the spec: (css class, headline, detail)."""
    opens = open_items(spec)
    unconfirmed = [r for r in spec.requirements
                   if r.user_confirmed is False and not is_open_item(r)]
    if not spec.requirements:
        return ("ready-open", "Nothing to show yet",
                "The description was too thin to produce requirements.")
    if opens:
        n = len(opens)
        return ("ready-open",
                f"{n} open item{'s' if n != 1 else ''} to settle",
                "The spec is usable, but these gaps need an answer before "
                "engineering relies on it. Use Edit answers to close them.")
    if unconfirmed:
        n = len(unconfirmed)
        return ("ready-ok",
                "Complete: every gap is answered",
                f"{n} line{'s' if n != 1 else ''} suggested by a critic "
                "went in without your approval. Skim them before you "
                "share the spec.")
    return ("ready-ok", "Complete: every line is traced and confirmed",
            "Nothing is open. Export the spec below.")


def suggestion_for(q, findings):
    """The critic's proposed NFR text for an escalated question, if any."""
    refs = set(q.finding_refs)
    for f in findings:
        if f.issue in refs and f.suggestion:
            return f.suggestion
    return None


def use_suggestion(qid, text):
    st.session_state[qid] = text


def use_all_suggestions(questions, findings):
    for q in questions:
        if not str(st.session_state.get(q.id, "")).strip():
            text = suggestion_for(q, findings)
            if text:
                st.session_state[q.id] = text


def pending_critic_lines(spec):
    """Critic-suggested lines that went in without the user's approval."""
    return [r for r in spec.requirements
            if r.user_confirmed is False and not is_open_item(r)]


def confirm_critic_lines():
    """The user reviewed the critic-suggested lines and accepts them."""
    spec = st.session_state.get("spec")
    if spec is None:
        return
    for r in pending_critic_lines(spec):
        r.user_confirmed = True


def search_filter(reqs, query):
    """Keep lines whose id or text contains the query (case-insensitive)."""
    q = (query or "").strip().lower()
    if not q:
        return list(reqs)
    return [r for r in reqs if q in r.text.lower() or q in r.id.lower()]


def badge(text, cls):
    return f'<span class="badge {cls}">{esc(text)}</span>'


def kind_badge(kind):
    if kind == "FR":
        return badge("FR", "b-fr")
    return badge(f"NFR - {str(kind).title()}", "b-nfr")


def trace_badge(trace_kind):
    return badge(TRACE_LABEL.get(trace_kind, trace_kind),
                 TRACE_CLASS.get(trace_kind, ""))


def trace_detail(r):
    """Human-readable trace evidence for one spec line."""
    if r.trace_kind == TRACE_PRD:
        return f'From PRD: "{r.trace_ref}"'
    if r.trace_kind == TRACE_CRITIC:
        return f"From the {r.trace_ref} critic"
    if r.trace_kind == TRACE_HUMAN:
        return f"From your answer to {r.trace_ref}"
    return f"Trace: {r.trace_ref}"


def requirement_card(r):
    open_item = r.text.startswith("OPEN:")
    extra = badge("Open item - unanswered", "b-open") if open_item else ""
    # user_confirmed is optional (None on legacy pipelines): when the core
    # tracks approval of critic-suggested lines, show it.
    confirmed = getattr(r, "user_confirmed", None)
    if confirmed is True:
        extra += badge("You confirmed", "b-auto")
    elif confirmed is False:
        extra += badge("Awaiting your confirmation", "b-ask")
    st.markdown(
        f'<div class="req-card">{kind_badge(r.kind)} {trace_badge(r.trace_kind)} '
        f'{extra}<strong>{esc(r.id)}</strong> &nbsp;{esc(r.text)}'
        f'<div class="trace">{esc(trace_detail(r))}</div></div>',
        unsafe_allow_html=True)


def spec_markdown(spec):
    """Plain-Markdown export of the spec (UI-side formatting of spec data)."""
    lines = [f"# {spec.title} - Specification", "",
             "Every line is traced to a PRD sentence, a critic, "
             "or a human answer.", ""]
    frs = [r for r in spec.requirements if r.kind == "FR"]
    nfrs = [r for r in spec.requirements if r.kind != "FR"]
    lines += ["## Functional requirements", ""]
    for r in frs:
        lines.append(f"- **{r.id}**: {r.text}")
        lines.append(f"  - Trace: {TRACE_LABEL.get(r.trace_kind, r.trace_kind)}"
                     f" ({r.trace_ref})")
    lines += ["", "## Non-functional requirements", ""]
    for r in nfrs:
        lines.append(f"- **{r.id}** ({r.kind}): {r.text}")
        lines.append(f"  - Trace: {TRACE_LABEL.get(r.trace_kind, r.trace_kind)}"
                     f" ({r.trace_ref})")
    return "\n".join(lines)


def is_open_item(r):
    """An escalated question left unanswered enters the spec as OPEN:."""
    return r.text.startswith("OPEN:")


def open_items(spec):
    return [r for r in spec.requirements if is_open_item(r)]


def download_slug(title):
    """Filesystem-friendly base name for spec downloads."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "specification"


def download_names(spec):
    """Download file names for the exports, named after the spec."""
    slug = download_slug(spec.title)
    return {"json": f"{slug}.spec.json",
            "md": f"{slug}.spec.md",
            "csv": f"{slug}.traceability.csv",
            "html": f"{slug}.spec.html"}


SOURCE_LABEL = {
    TRACE_PRD: "From PRD",
    TRACE_CRITIC: "From critics",
    TRACE_HUMAN: "From your answers",
}
FILTER_CHOICES = ["All lines", "From PRD", "From critics",
                  "From your answers", "Open items"]


def source_label(r):
    if is_open_item(r):
        return "Open item"
    return SOURCE_LABEL.get(r.trace_kind, r.trace_kind)


def visible_requirements(reqs, choice):
    """Filter spec lines by where they came from (result screen)."""
    if choice == "From PRD":
        return [r for r in reqs if r.trace_kind == TRACE_PRD]
    if choice == "From critics":
        return [r for r in reqs
                if r.trace_kind == TRACE_CRITIC and not is_open_item(r)]
    if choice == "From your answers":
        return [r for r in reqs if r.trace_kind == TRACE_HUMAN]
    if choice == "Open items":
        return [r for r in reqs if is_open_item(r)]
    return list(reqs)


def spec_csv(spec):
    """Traceability export: one row per spec line with its source."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "kind", "source", "user_confirmed", "text"])
    for r in spec.requirements:
        writer.writerow([r.id, r.kind, source_label(r),
                         r.user_confirmed, r.text])
    return buf.getvalue()


def load_first_example():
    """First-run shortcut: fill the box with the first sample PRD."""
    first = next(iter(SAMPLES))
    st.session_state.sample_choice = first
    st.session_state.prd_text = SAMPLES[first]


def load_sample():
    """Copy the chosen sample into the PRD box without clobbering edits."""
    choice = st.session_state.get("sample_choice")
    if choice:
        st.session_state.prd_text = SAMPLES[choice]


def load_upload():
    """Copy an uploaded .txt/.md file into the PRD box (the user can still edit)."""
    f = st.session_state.get("prd_upload")
    if f is None:
        st.session_state.pop("upload_error", None)
        return
    text, err = decode_prd_upload(f.getvalue(), f.name)
    if err:
        st.session_state.upload_error = err
        return
    st.session_state.pop("upload_error", None)
    st.session_state.prd_text = text
    st.session_state.sample_choice = ""


def load_spec_upload():
    """Resume from a previously downloaded spec: jump to the result."""
    f = st.session_state.get("spec_upload")
    if f is None:
        return
    spec, err = decode_spec_upload(f.getvalue(), f.name)
    if err:
        st.session_state.spec_upload_error = err
        return
    st.session_state.pop("spec_upload_error", None)
    # Drop any earlier run's state so nothing stale leaks into the view.
    for k in ("prd", "draft", "findings", "questions", "answers"):
        st.session_state.pop(k, None)
    st.session_state.spec = spec
    st.session_state.title = spec.title
    remember(spec)
    go("result")


def clear_answers():
    """Forget saved answers and the answer widgets of the current questions."""
    for q in st.session_state.get("questions", []):
        st.session_state.pop(q.id, None)
    st.session_state.pop("answers", None)


def restore_answers(questions):
    """Put saved answers back into the answer boxes.

    Streamlit drops a widget's state when the widget is not drawn, so after
    the result screen the answer boxes would come back empty and a second
    "Generate specification" would silently lose the answers.
    """
    saved = st.session_state.get("answers", {})
    for q in questions:
        if q.id not in st.session_state and saved.get(q.id):
            st.session_state[q.id] = saved[q.id]


def run_analysis(prd, mode):
    """Run the pipeline with live progress. On a model or network failure,
    remember the error so the input screen can offer a Retry button."""
    try:
        with st.status("Analysing the description...",
                       expanded=True) as status:
            st.write("Drafting requirements from the PRD...")

            def on_stage(name):
                if name == "draft":
                    st.write("Draft ready. Running the three critics...")
                elif name.startswith("critic:"):
                    st.write(f"{name.split(':', 1)[1].title()} critic "
                             "review done.")
                elif name == "questions":
                    st.write("Targeted questions built.")

            result = analyze(prd, get_llm()[0], on_stage=on_stage)
            status.update(label="Analysis complete.", state="complete",
                          expanded=False)
    # GeminiLLM wraps HTTP errors in LLMError, but a read timeout or a dropped
    # connection comes through as a raw requests exception.
    except (LLMError, requests.exceptions.RequestException) as exc:
        st.session_state.analysis_error = str(exc)
        st.rerun()  # redraw the input screen with the error and Retry button
    except Exception as exc:  # noqa: BLE001 - never show a stack trace
        st.session_state.analysis_error = (
            f"unexpected {type(exc).__name__}; try again or shorten the "
            "description")
        st.rerun()
    st.session_state.pop("analysis_error", None)
    if mode == "Gemini":
        st.session_state.llm_runs = st.session_state.get("llm_runs", 0) + 1
    # New analysis means new questions: drop answers to the old ones.
    clear_answers()
    # A blank name would give a spec titled " - Specification".
    title = derive_title(st.session_state.title_input,
                         st.session_state.get("sample_choice"), prd)
    st.session_state.update(title=title, prd=prd, **result)
    go("questions")


def screen_input(mode):
    steps("input")
    st.title("ReqHQ: Agentic Specification Refinement")
    st.markdown('<p class="lede">Turn a rough product idea into a complete '
                'specification where every requirement says where it came '
                'from. Takes about a minute.</p>'
                '<div class="how">'
                '<div class="how-card"><b>1. Describe</b>Paste or upload '
                'your product description, or try an example.</div>'
                '<div class="how-card"><b>2. Review</b>Three critics check '
                'security, architecture and performance. You answer only '
                'what they cannot settle.</div>'
                '<div class="how-card"><b>3. Export</b>Get the spec as '
                'HTML, Markdown, JSON or a traceability CSV.</div></div>',
                unsafe_allow_html=True)
    st.info(f"Model mode: {mode}")  # demo-mode banner: keep visible

    st.session_state.setdefault("prd_text", "")
    if not st.session_state.prd_text.strip():
        st.button("Try it with an example (loads a sample, nothing runs yet)",
                  key="first_run_example", on_click=load_first_example)
    st.markdown("**Start from**")
    t_ex, t_up, t_res = st.tabs(["An example", "A file", "A saved spec"])
    with t_ex:
        st.selectbox("Load a sample PRD (optional)",
                     [""] + list(SAMPLES.keys()), key="sample_choice",
                     on_change=load_sample,
                     help="Loads the sample into the box below; you can edit "
                          "it before analysing.")
    with t_up:
        st.file_uploader("Or upload a PRD file (.txt or .md)",
                         type=["txt", "md"], key="prd_upload",
                         on_change=load_upload,
                         help="The text is copied into the box below, where "
                              "you can still edit it before analysing.")
        if st.session_state.get("upload_error"):
            st.error(st.session_state.upload_error)
    with t_res:
        st.file_uploader("Or resume from a downloaded spec (.json)",
                         type=["json"], key="spec_upload",
                         on_change=load_spec_upload,
                         help="Loads a spec you downloaded earlier and jumps "
                              "straight to the result screen.")
        if st.session_state.get("spec_upload_error"):
            st.error(st.session_state.spec_upload_error)
    st.markdown("**Your product description**")
    st.text_area("Product description (PRD)", key="prd_text", height=180,
                 max_chars=MAX_PRD_CHARS,
                 placeholder="Who uses it, what they can do, and anything "
                             "that must be fast, secure or reliable...")
    prd = st.session_state.prd_text
    words = len(prd.split())
    st.caption(f"{words} word{'s' if words != 1 else ''} "
               f"(limit {MAX_PRD_CHARS:,} characters)")
    st.text_input("Product name", value=TITLE_PLACEHOLDER, key="title_input",
                  help="Used as the spec title and in download file names. "
                       "Left as the default, a chosen example supplies its "
                       "own name.")

    if mode == "Gemini":
        used = st.session_state.setdefault("llm_runs", 0)
        st.caption(f"Real-model runs this session: {used}/"
                   f"{MAX_LLM_RUNS_PER_SESSION} (cap protects the free API "
                   "quota on a public link)")

    if st.session_state.get("analysis_error"):
        st.error("The model call failed, so nothing was analysed. This "
                 "is usually the free API quota or a network problem. "
                 f"Details: {st.session_state.analysis_error}")
        r1, r2 = st.columns(2)
        if r1.button("Retry analysis"):
            run_analysis(prd, mode)
        if mode == "Gemini" and r2.button("Continue in demo mode instead"):
            # Graceful fallback: show the full flow with the mock model.
            st.session_state.force_demo = True
            st.session_state.pop("analysis_error", None)
            st.rerun()

    if st.button("Analyze", type="primary", disabled=not prd.strip()):
        if len(prd.split()) < MIN_PRD_WORDS:
            st.error(f"The description is very short ({len(prd.split())} "
                     f"word{'s' if len(prd.split()) != 1 else ''}). Add a "
                     "few sentences about who uses the product and what it "
                     "must do, so the pipeline has something to work with.")
            st.stop()
        if mode == "Gemini" and st.session_state.llm_runs >= MAX_LLM_RUNS_PER_SESSION:
            st.error("Session run limit reached. This caps use of the shared "
                     "free API key on the public demo. Run locally with your "
                     "own key for more.")
            st.stop()
        run_analysis(prd, mode)


def finding_card(f, escalated):
    icon = CRITIC_ICON.get(f.critic, "🔍")
    st.markdown(
        f"{icon} {badge(f.critic.title(), 'b-nfr')} "
        f"{badge(KIND_LABEL.get(f.kind, f.kind), KIND_CLASS.get(f.kind, ''))} "
        + (badge("You are asked about this", "b-ask") if escalated
           else badge("Auto-resolved into the spec", "b-auto")),
        unsafe_allow_html=True)
    st.markdown(f"**{esc(f.issue)}**")
    st.markdown(f"*Suggested:* {esc(f.suggestion)}")
    st.markdown(f'<div class="quote">Caused by PRD: "{esc(f.prd_sentence)}"'
                f"</div>", unsafe_allow_html=True)
    st.markdown(f'<div class="small-note">Why it matters: {esc(f.reason)}'
                f"</div>", unsafe_allow_html=True)
    if f.conflicts_with:
        st.markdown(f'<div class="small-note">Conflicts with the '
                    f'{esc(f.conflicts_with)} critic.</div>',
                    unsafe_allow_html=True)
    st.markdown("")


def demo_caption(mode):
    """Demo-mode reminder on every screen; mock output is not model quality."""
    if mode != "Gemini":
        st.caption("Demo mode: output below comes from a deterministic mock "
                   "and shows the flow, not refinement quality.")


HINT_BY_CATEGORY = {
    "security": "name the standard or control, e.g. \"AES-256 at rest, "
                "TLS 1.3 in transit\"",
    "performance": "give a number, e.g. \"p95 latency <= 500 ms at 200 "
                   "concurrent users\"",
    "architecture": "name the component or limit, e.g. \"PostgreSQL, "
                    "about 10k requests a day\"",
}


def answer_hint(q, findings):
    """A concrete example hint for an escalated question, based on the
    category of the finding that raised it. None when nothing specific
    applies."""
    refs = set(q.finding_refs)
    for f in findings:
        if f.issue in refs and f.category in HINT_BY_CATEGORY:
            return HINT_BY_CATEGORY[f.category]
    return None


def screen_questions(mode):
    demo_caption(mode)
    findings = st.session_state.findings
    questions = st.session_state.questions
    draft = st.session_state.draft
    title = st.session_state.title

    steps("questions")
    st.title("Review and answer")
    st.caption(f"Product: **{title}** - the pipeline drafted requirements "
               "and the critics reviewed them. Only the gaps the critics "
               "could not settle are escalated to you.")

    c1, c2, c3 = st.columns(3)
    c1.metric("Draft requirements", len(draft))
    c2.metric("Critic findings", len(findings))
    c3.metric("Questions for you", len(questions))

    st.subheader("Questions for you")
    escalated_issues = {ref for q in questions for ref in q.finding_refs}
    auto_count = sum(1 for f in findings if f.issue not in escalated_issues)
    if not questions:
        note = "No questions need your input."
        if auto_count:
            note += (f" {auto_count} critic-suggested NFR"
                     f"{'s' if auto_count != 1 else ''} will be added "
                     "automatically - review them in the spec before "
                     "relying on it.")
        st.success(note)
    else:
        st.caption("Answering is optional. An unanswered question becomes "
                   "an open item in the spec, traced to the critic that "
                   "raised it.")
        if auto_count:
            st.caption(f"Separately, {auto_count} suggested NFR"
                       f"{'s are' if auto_count != 1 else ' is'} added "
                       "automatically without your approval (the "
                       "escalation rule) - review those lines in the "
                       "spec.")
        restore_answers(questions)
        for i, q in enumerate(questions, 1):
            st.markdown(f"**Q{i}. {esc(q.text)}**")
            st.caption(q.context)
            hint = answer_hint(q, findings)
            if hint:
                st.caption(f"A good answer would {hint}")
            st.text_input(f"Your answer to Q{i}", key=q.id,
                          label_visibility="collapsed",
                          placeholder="Your answer (optional)")
            sug = suggestion_for(q, findings)
            if sug:
                st.button(f"Use the critic's suggestion for Q{i}",
                          key=f"use_{q.id}", on_click=use_suggestion,
                          args=(q.id, sug),
                          help="Fills the box with: " + sug)

    answered = sum(1 for q in questions
                   if str(st.session_state.get(q.id, "")).strip())
    if questions:
        st.progress(answered / len(questions))
        st.caption(f"{answered} of {len(questions)} answered. Unanswered "
                   "questions stay in the spec as open items.")
        if answered < len(questions) and any(
                suggestion_for(q, findings) for q in questions):
            st.button("Use the critic's suggestion for every unanswered "
                      "question", key="use_all", on_click=use_all_suggestions,
                      args=(questions, findings),
                      help="Fills each empty box with the critic's proposed "
                           "wording. You can edit any of them before "
                           "generating.")
    gen = st.button("Generate specification", type="primary")
    if st.button("Back to description"):
        go("input")
    if gen:
        answers = {q.id: st.session_state.get(q.id, "") for q in questions}
        spec = finalize(title, draft, findings, questions, answers)
        st.session_state.answers = answers
        st.session_state.spec = spec
        remember(spec)
        go("result")

    st.divider()
    st.markdown("#### Evidence behind these questions")
    col_draft, col_find = st.columns(2, gap="large")
    with col_draft:
        st.subheader(f"Draft requirements ({len(draft)})")
        st.caption("Each draft line traces to a verbatim PRD sentence.")
        for r in draft:
            requirement_card(r)
    with col_find:
        st.subheader(f"Critic findings ({len(findings)})")
        escalated = {ref for q in questions for ref in q.finding_refs}
        for f in findings:
            finding_card(f, f.issue in escalated)


def screen_result(mode):
    demo_caption(mode)
    spec = st.session_state.spec
    steps("result")
    st.title("Final specification")
    st.caption(f"**{spec.title}** - every line below names its source.")

    if not spec.requirements:
        st.warning("This spec has no requirement lines. That usually means "
                   "the description was too thin to analyse; start over "
                   "with a fuller one.")
    opens = open_items(spec)
    cls, head, detail = readiness(spec)
    st.markdown(f'<div class="ready {cls}"><b>{esc(head)}.</b> '
                f'{esc(detail)}</div>', unsafe_allow_html=True)
    pending = pending_critic_lines(spec)
    if pending:
        n = len(pending)
        st.button(f"Accept the {n} critic-suggested line"
                  f"{'s' if n != 1 else ''}", key="accept_critic",
                  on_click=confirm_critic_lines,
                  help="Marks the lines tagged 'Awaiting your confirmation' "
                       "as reviewed and accepted. Do this after you have "
                       "read them. Open items stay open.")
    report = spec.trace_report()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("From PRD", report["by_source"][TRACE_PRD])
    c2.metric("From critics", report["by_source"][TRACE_CRITIC])
    c3.metric("From your answers", report["by_source"][TRACE_HUMAN])
    c4.metric("Open items", len(opens))
    c5.metric("Untraced", report["untraced"])
    if report.get("user_unconfirmed") is not None:
        st.caption(f"Critic-suggested lines awaiting your confirmation: "
                   f"{report['user_unconfirmed']}")
    st.caption("These counts show where each line came from, not whether "
               "the requirements are correct - correctness is measured in "
               "the frozen-split evaluation. Open items are escalations "
               "left unanswered.")

    if opens:
        st.subheader(f"Open items ({len(opens)})")
        st.caption("Escalated questions left unanswered. They stay in the "
                   "spec as open items - answer them via Edit answers "
                   "below, or treat them as follow-up work.")
        for r in opens:
            requirement_card(r)
        st.divider()

    f1, f2 = st.columns([1, 2])
    choice = f1.selectbox("Show lines", FILTER_CHOICES, key="source_filter",
                          help="Filter the requirements below by where they "
                               "came from.")
    query = f2.text_input("Search requirements", key="req_search",
                          placeholder="e.g. checkout, latency, refund")
    if choice != "All lines":
        shown = len(visible_requirements(spec.requirements, choice))
        st.caption(f"Showing {shown} of {len(spec.requirements)} lines "
                   f"({choice}).")

    if choice == "Open items":
        # The open-items panel above already lists them.
        st.caption("Open items are listed in the panel above.")
        frs, nfrs = [], []
    else:
        # Open items live in their own panel, so the groups below exclude
        # them under every other filter.
        frs = search_filter(visible_requirements(
            [r for r in spec.requirements
             if r.kind == "FR" and not is_open_item(r)], choice), query)
        nfrs = search_filter(visible_requirements(
            [r for r in spec.requirements
             if r.kind != "FR" and not is_open_item(r)], choice), query)
        if query.strip():
            st.caption(f"{len(frs) + len(nfrs)} line"
                       f"{'s' if len(frs) + len(nfrs) != 1 else ''} match "
                       f"\"{query.strip()}\".")

    if choice != "Open items":
        st.subheader(f"Functional requirements ({len(frs)})")
    for r in frs:
        requirement_card(r)

    if choice != "Open items":
        st.subheader(f"Non-functional requirements ({len(nfrs)})")

    def id_num(r):
        m = re.search(r"(\d+)$", r.id)
        return int(m.group(1)) if m else 0

    # Group by category for the completeness view, but order groups and
    # lines by id so the numbering still reads in sequence.
    groups = []
    for cat in NFR_CATEGORIES + sorted({r.kind for r in nfrs}
                                       - set(NFR_CATEGORIES)):
        group = sorted([r for r in nfrs if r.kind == cat], key=id_num)
        if group:
            groups.append((cat, group))
    groups.sort(key=lambda cg: id_num(cg[1][0]))
    if choice != "Open items":
        for cat, group in groups:
            st.markdown(f"**{cat.title()}**")
            for r in group:
                requirement_card(r)

    st.divider()
    names = download_names(spec)
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button("Download spec (JSON)",
                       json.dumps(spec.to_dict(), indent=2),
                       file_name=names["json"],
                       mime="application/json")
    d2.download_button("Download spec (Markdown)",
                       spec_markdown(spec),
                       file_name=names["md"],
                       mime="text/markdown")
    d4.download_button("Download spec (HTML)",
                       spec_html(spec),
                       file_name=names["html"],
                       mime="text/html",
                       help="A readable, self-contained page you can open "
                            "in any browser or print to PDF.")
    d3.download_button("Download traceability (CSV)",
                       spec_csv(spec),
                       file_name=names["csv"],
                       mime="text/csv",
                       help="One row per spec line: id, kind, source, "
                            "whether you confirmed it, and the text. "
                            "Always exports every line of the current "
                            "spec, whatever the filter above shows.")

    with st.expander("Preview the Markdown export"):
        st.code(spec_markdown(spec), language="markdown")
    with st.expander("Traceability table"):
        st.dataframe(
            [{"ID": r.id, "Kind": r.kind, "Source": source_label(r),
              "Confirmed": r.user_confirmed, "Text": r.text}
             for r in spec.requirements],
            hide_index=True, use_container_width=True)

    if "findings" in st.session_state:
        if st.button("Edit answers"):
            go("questions")
    else:
        st.caption("Resumed from a downloaded spec, so there are no "
                   "answers to edit. Start over to refine a new "
                   "description.")
    if st.button("Start over"):
        clear_answers()
        for k in ("prd", "draft", "findings", "questions", "spec",
                  "prd_text", "sample_choice", "prd_upload", "upload_error",
                  "spec_upload", "spec_upload_error", "analysis_error",
                  "force_demo"):
            st.session_state.pop(k, None)
        go("input")


mode = get_llm()[1]
inject_css()
sidebar(mode)

stage = st.session_state.setdefault("stage", "input")
if stage == "questions" and "findings" not in st.session_state:
    stage = "input"
if stage == "result" and "spec" not in st.session_state:
    stage = "input"
{"input": lambda: screen_input(mode),
 "questions": lambda: screen_questions(mode),
 "result": lambda: screen_result(mode)}[stage]()
