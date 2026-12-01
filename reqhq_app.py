"""ReqHQ v2 - Local-First Agentic Specification Refinement (Streamlit Workbench).

Run with:
    .venv/Scripts/python.exe -m streamlit run reqhq_app.py

Kept separate from legacy v1 `app.py` (`src/specpipe/`) per ADR-0002.
All pipeline orchestration lives in `src/reqhq/ui/v2_workbench.py`.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
import sys
import time

import streamlit as st

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from reqhq.ui.v2_workbench import (  # noqa: E402
    SAMPLE_PRDS,
    RouterCallMetrics,
    RuntimeStatus,
    SynthesisResult,
    WorkbenchMode,
    WorkbenchSessionResult,
    count_open_findings,
    inspect_runtime_status,
    list_saved_sessions,
    load_saved_session,
    package_bundle_zip_bytes,
    start_workbench_session,
    submit_workbench_answers,
    synthesize_workbench_bundle,
)

SESSIONS_DIR = Path(".reqhq_sessions")

st.set_page_config(
    page_title="ReqHQ v2 - Local-First Specification Refinement",
    page_icon="🛡️",
    layout="wide",
    menu_items={
        "About": (
            "ReqHQ v2 runs 5 sequential local critics on Ollama (TIER_0), "
            "routes requirements across Software/Process/Training tracks, verifies "
            "logic with Alloy 6.2 + Vacuity Gate, and emits tamper-locked "
            "Pydantic + Hypothesis guardrails."
        )
    },
)

CSS = """
<style>
.block-container {max-width: 1120px; padding-top: 2rem;}
.steps {display: flex; align-items: center; gap: 10px; margin: 4px 0 22px 0; flex-wrap: wrap;}
.step {display: flex; align-items: center; gap: 7px; font-size: 14px; color: #64748b;}
.step .num {width: 26px; height: 26px; border-radius: 50%; background: #e2e8f0;
  color: #334155; display: inline-flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700;}
.step.active {color: #0f172a; font-weight: 700;}
.step.active .num {background: #0f766e; color: #ffffff;}
.step.done {color: #0f766e; font-weight: 600;}
.step.done .num {background: #ccfbf1; color: #0f766e;}
.step-sep {width: 36px; height: 2px; background: #cbd5e1;}
.badge {display: inline-block; padding: 2px 9px; border-radius: 999px;
  font-size: 12px; font-weight: 700; margin: 0 4px 2px 0; white-space: nowrap;}
.b-local {background: #ccfbf1; color: #115e59;}
.b-cloud {background: #dbeafe; color: #1e40af;}
.b-mock {background: #f1f5f9; color: #475569;}
.b-blocker {background: #fee2e2; color: #991b1b;}
.b-major {background: #fef3c7; color: #92400e;}
.b-minor {background: #e0f2fe; color: #075985;}
.b-ok {background: #dcfce7; color: #166534;}
.b-sw {background: #dbeafe; color: #1e40af;}
.b-proc {background: #fef3c7; color: #92400e;}
.b-train {background: #f3e8ff; color: #6b21a8;}
.b-hyb {background: #ccfbf1; color: #115e59;}
.card {border: 1px solid #cbd5e1; border-radius: 10px; padding: 12px 16px;
  margin-bottom: 10px; background: #ffffff;}
.card-soft {border: 1px solid #cbd5e1; border-left: 4px solid #0f766e;
  border-radius: 0 10px 10px 0; padding: 12px 16px; margin-bottom: 12px; background: #f8fafc;}
.small-muted {font-size: 12.5px; color: #64748b;}
</style>
"""

STEPS = [
    ("input", "1. Describe / Upload PRD"),
    ("elicit", "2. 5-Critic Delta Q&A"),
    ("bundle", "3. Verified Spec & Locked Bundle"),
]

MODE_LABELS: dict[WorkbenchMode, str] = {
    WorkbenchMode.LOCAL_FIRST: "Local-First (Ollama + Cloud Failover)",
    WorkbenchMode.STRICT_LOCAL: "Strict Local (100% Ollama, 0 Cloud)",
    WorkbenchMode.OFFLINE_MOCK: "Offline Demo (Instant Mock)",
}

CRITIC_LABELS: dict[str, str] = {
    "functional_completeness": "Functional Completeness",
    "non_functional_quality": "NFR (Perf / Security / SLA)",
    "logical_consistency": "Logical Consistency",
    "process_operational": "Process & Human Ops",
    "training_adoption": "Training & Adoption",
}

TRACK_BADGE: dict[str, str] = {
    "software": "b-sw",
    "process": "b-proc",
    "training": "b-train",
    "hybrid": "b-hyb",
}


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _badge(label: str, css_class: str) -> str:
    return f'<span class="badge {css_class}">{_esc(label)}</span>'


def _render_steps(current_stage: str) -> None:
    order = [key for key, _ in STEPS]
    idx = order.index(current_stage)
    parts = ['<div class="steps">']
    for i, (_, label) in enumerate(STEPS):
        cls = "step active" if i == idx else ("step done" if i < idx else "step")
        parts.append(
            f'<div class="{cls}"><span class="num">{i + 1}</span>{_esc(label)}</div>'
        )
        if i < len(STEPS) - 1:
            parts.append('<div class="step-sep"></div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def _merge_metrics(
    base: RouterCallMetrics,
    delta: RouterCallMetrics,
) -> RouterCallMetrics:
    providers = list(base.providers_seen)
    for provider in delta.providers_seen:
        if provider not in providers:
            providers.append(provider)
    return RouterCallMetrics(
        local_calls=base.local_calls + delta.local_calls,
        cloud_calls=base.cloud_calls + delta.cloud_calls,
        cached_hits=base.cached_hits + delta.cached_hits,
        total_tokens=base.total_tokens + delta.total_tokens,
        cloud_tokens=base.cloud_tokens + delta.cloud_tokens,
        pii_redactions=base.pii_redactions + delta.pii_redactions,
        providers_seen=providers,
    )


def _init_session_state() -> None:
    defaults: dict[str, object] = {
        "v2_stage": "input",
        "v2_mode": WorkbenchMode.LOCAL_FIRST,
        "v2_prd_text": "",
        "v2_session_result": None,
        "v2_state": None,
        "v2_metrics": RouterCallMetrics(),
        "v2_synthesis": None,
        "v2_use_live_alloy": True,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


@st.cache_data(ttl=15, show_spinner=False)
def _cached_runtime_status() -> RuntimeStatus:
    return inspect_runtime_status(SESSIONS_DIR, check_ollama=True)


def _render_sidebar(status: RuntimeStatus) -> tuple[WorkbenchMode, bool]:
    with st.sidebar:
        st.header("ReqHQ v2 Workbench")
        st.caption(
            "Local-first 5-stage specification refinement: Smart Ingestion -> "
            "5 Local Critics -> Socio-Tech Triage -> Alloy 6.2 + Vacuity Gate -> "
            "Tamper-Locked PBT Guardrails."
        )

        # Execution Mode selector
        mode_options = list(WorkbenchMode)
        current_mode: WorkbenchMode = st.session_state["v2_mode"]
        chosen_mode = st.radio(
            "Execution Mode",
            options=mode_options,
            index=mode_options.index(current_mode),
            format_func=lambda m: MODE_LABELS[m],
        )
        st.session_state["v2_mode"] = chosen_mode

        use_live_alloy = st.checkbox(
            "Run Live Alloy 6.2 + Vacuity Gate",
            value=status.alloy_available and chosen_mode != WorkbenchMode.OFFLINE_MOCK,
            disabled=(not status.alloy_available) or (chosen_mode == WorkbenchMode.OFFLINE_MOCK),
            help="Runs headless Java 21 + Alloy 6.2 JAR when available; falls back to MockAlloyAnalyzer otherwise.",
        )
        st.session_state["v2_use_live_alloy"] = use_live_alloy

        st.divider()
        st.subheader("Local-First Runtime Status")
        st.markdown(
            f"**Hardware:** `TIER_{status.hardware_tier}` ({_esc(status.gpu_name)}, "
            f"`{status.vram_gb:.1f} GB` VRAM)"
        )
        if status.ollama_running and status.ollama_has_model:
            ollama_badge = _badge(f"Ollama Ready: {status.local_model}", "b-local")
        elif status.ollama_running:
            ollama_badge = _badge(
                f"Ollama Up (pull {status.local_model})", "b-major"
            )
        else:
            ollama_badge = _badge("Ollama Offline", "b-blocker")
        st.markdown(f"**Primary SLM:** {ollama_badge}", unsafe_allow_html=True)

        if chosen_mode == WorkbenchMode.STRICT_LOCAL:
            cloud_badge = _badge("Disabled (Strict Local)", "b-local")
        elif chosen_mode == WorkbenchMode.OFFLINE_MOCK:
            cloud_badge = _badge("Disabled (Mock Mode)", "b-mock")
        else:
            providers = []
            if status.gemini_configured:
                providers.append("Gemini")
            if status.groq_configured:
                providers.append("Groq")
            if providers:
                cloud_badge = _badge(
                    f"Vault Failover: {' + '.join(providers)}", "b-cloud"
                )
            else:
                cloud_badge = _badge("No Cloud Keys (Local Only)", "b-mock")
        st.markdown(f"**Cloud Escalation:** {cloud_badge}", unsafe_allow_html=True)

        alloy_badge = (
            _badge("Alloy 6.2 JAR Ready", "b-ok")
            if status.alloy_available
            else _badge("Alloy Mock Fallback", "b-mock")
        )
        st.markdown(f"**Formal Solver:** {alloy_badge}", unsafe_allow_html=True)

        if st.button("Refresh Runtime Probe", use_container_width=True):
            _cached_runtime_status.clear()
            st.rerun()

        # Live call telemetry
        metrics: RouterCallMetrics = st.session_state["v2_metrics"]
        if metrics.total_calls > 0:
            st.divider()
            st.subheader("Live Call Telemetry")
            c1, c2 = st.columns(2)
            c1.metric("Local Calls", metrics.local_calls)
            c2.metric("Cloud Calls", metrics.cloud_calls)
            c3, c4 = st.columns(2)
            c3.metric("Local Share", f"{metrics.local_share_pct:.1f}%")
            c4.metric("Cache Hits", metrics.cached_hits)
            if metrics.providers_seen:
                st.caption(f"Providers used: `{', '.join(metrics.providers_seen)}`")

        # Session Resume
        saved_ids = list_saved_sessions(SESSIONS_DIR)
        if saved_ids:
            st.divider()
            st.subheader("Resume Saved Session")
            selected = st.selectbox(
                "Persisted sessions",
                options=saved_ids[:20],
                label_visibility="collapsed",
            )
            if st.button("Load Session", use_container_width=True):
                loaded = load_saved_session(selected, SESSIONS_DIR)
                st.session_state["v2_state"] = loaded
                st.session_state["v2_synthesis"] = None
                st.session_state["v2_stage"] = "elicit"
                st.rerun()

        st.divider()
        if st.button("Start New Session", use_container_width=True):
            st.session_state["v2_stage"] = "input"
            st.session_state["v2_state"] = None
            st.session_state["v2_session_result"] = None
            st.session_state["v2_synthesis"] = None
            st.session_state["v2_metrics"] = RouterCallMetrics()
            st.rerun()

        st.caption(
            "Team ReqHQ (CS6.403 Autonomous Software Engineering, IIIT Hyderabad). "
            "Legacy v1 demo remains untouched in `app.py`."
        )

    return chosen_mode, use_live_alloy


def _make_live_progress_reporter(status_box: object, progress_bar: object):
    """Build a callback that updates Streamlit's status title, progress bar, and step log live."""
    t_start = time.perf_counter()

    def _on_progress(message: str, fraction: float) -> None:
        elapsed = time.perf_counter() - t_start
        pct = int(round(min(1.0, max(0.0, fraction)) * 100))
        icon = "✅" if ("complete" in message.lower() or pct >= 100) else "⏳"
        progress_bar.progress(min(1.0, max(0.0, fraction)), text=f"{pct}% — {message}")
        status_box.update(label=f"{icon} [{pct}%] {message}")
        st.markdown(f"`+{elapsed:5.1f}s` {icon} {message}")

    return _on_progress


def _render_input_screen(status: RuntimeStatus, mode: WorkbenchMode) -> None:
    st.title("ReqHQ v2 — Local-First Specification Refinement")
    st.write(
        "Paste a rough PRD or upload a document (`.txt`, `.md`, `.pdf`, `.docx`). "
        "ReqHQ runs **5 sequential local critics** on Ollama (`qwen3:4b`) first, asks "
        "only high-value clarifying questions, routes requirements across **Software / "
        "Process / Training** tracks, verifies invariants in **Alloy 6.2 + Vacuity Gate**, "
        "and seals **Pydantic + Hypothesis PBT guardrails** with SHA-256 tamper protection."
    )

    if mode != WorkbenchMode.OFFLINE_MOCK and not (
        status.ollama_running and status.ollama_has_model
    ):
        st.warning(
            f"Local Ollama daemon or model `{status.local_model}` was not detected at "
            f"`{status.ollama_base_url}`. Start Ollama (`ollama serve` / `ollama pull "
            f"{status.local_model}`), or switch Execution Mode in the sidebar to "
            "**Offline Demo (Instant Mock)** to preview the full 5-stage UI immediately."
        )

    st.subheader("Quick-Start Demo PRDs")
    cols = st.columns(len(SAMPLE_PRDS))
    for col, (title, info) in zip(cols, SAMPLE_PRDS.items()):
        with col:
            st.markdown(
                f'<div class="card"><strong>{_esc(title)}</strong><br>'
                f'<span class="small-muted">{_esc(info["tagline"])}</span></div>',
                unsafe_allow_html=True,
            )
            if st.button(f"Load: {title.split(' (')[0]}", key=f"sample_{title}", use_container_width=True):
                st.session_state["v2_prd_text"] = info["text"]
                st.rerun()

    st.subheader("Provide Your PRD")
    uploaded = st.file_uploader(
        "Upload a PRD document (.txt, .md, .pdf, .docx) — optional",
        type=["txt", "md", "pdf", "docx"],
    )
    prd_text = st.text_area(
        "Or paste a PRD / problem statement",
        value=st.session_state["v2_prd_text"],
        height=190,
        placeholder=(
            "Example: Build a refund SLA engine that auto-approves requests under $100, "
            "requires finance sign-off above $500, and trains support agents quarterly..."
        ),
    )
    st.session_state["v2_prd_text"] = prd_text

    run_label = (
        "Analyze with Local Ollama (5 Critics)"
        if mode != WorkbenchMode.OFFLINE_MOCK
        else "Run Instant Offline Demo (5 Critics)"
    )
    if st.button(run_label, type="primary", use_container_width=True):
        if uploaded is None and not prd_text.strip():
            st.error("Please paste a PRD or upload a file before analyzing.")
            return
        try:
            with st.status(
                "Starting Stage 1 (Smart Ingestion) & Stage 2 (5 Local Critics)...",
                expanded=True,
            ) as status_box:
                st.write(f"Mode: **{MODE_LABELS[mode]}** | Primary model: `{status.local_model}`")
                progress_bar = st.progress(0.0, text="0% — Preparing local-first pipeline...")
                on_progress = _make_live_progress_reporter(status_box, progress_bar)
                result: WorkbenchSessionResult = start_workbench_session(
                    prompt_text=None if uploaded is not None else prd_text,
                    upload_name=uploaded.name if uploaded is not None else None,
                    upload_bytes=uploaded.getvalue() if uploaded is not None else None,
                    mode=mode,
                    sessions_dir=SESSIONS_DIR,
                    local_model=status.local_model,
                    progress_callback=on_progress,
                )
                status_box.update(
                    label=(
                        f"✅ Turn 1 complete — {len(result.state.graph.nodes)} requirements, "
                        f"{len(result.state.findings)} findings, "
                        f"{len(result.state.pending_questions)} questions"
                    ),
                    state="complete",
                )
        except Exception as exc:
            st.error(f"Analysis failed: {exc}")
            return

        st.session_state["v2_session_result"] = result
        st.session_state["v2_state"] = result.state
        st.session_state["v2_metrics"] = result.metrics
        st.session_state["v2_synthesis"] = None
        st.session_state["v2_stage"] = "elicit"
        st.rerun()


def _render_elicit_screen(
    status: RuntimeStatus,
    mode: WorkbenchMode,
    use_live_alloy: bool,
) -> None:
    state = st.session_state["v2_state"]
    if state is None:
        st.session_state["v2_stage"] = "input"
        st.rerun()
        return

    open_counts = count_open_findings(state)
    metrics: RouterCallMetrics = st.session_state["v2_metrics"]

    st.title(f"Stage 2: 5-Critic Delta Q&A (`{state.session_id}`)")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Requirements", len(state.graph.nodes))
    k2.metric("Open Blockers", open_counts["blocker"])
    k3.metric("Open Majors", open_counts["major"])
    k4.metric("Pending Qs", len(state.pending_questions))
    k5.metric("Local Share", f"{metrics.local_share_pct:.0f}%")

    if state.converged:
        st.success(
            "Convergence gate reached (0 unresolved BLOCKER/MAJOR findings)! "
            "You can proceed directly to Stages 3–5 synthesis & formal Alloy 6.2 verification."
        )
    else:
        st.info(
            "Answer any subset of the targeted questions below to run a fast **delta-only** "
            "re-check (only touched requirements are re-evaluated), or finalize now and record "
            "remaining defaults as explicit unconfirmed assumptions (`ADR-AXXX`)."
        )

    # Pending questions form (answer-before-evidence flow)
    st.subheader("Targeted Clarifying Questions")
    answers_collected: list[dict[str, str]] = []
    if state.pending_questions:
        for idx, q in enumerate(state.pending_questions, 1):
            sev = q.severity.value
            sev_badge = _badge(sev.upper(), f"b-{sev}")
            req_tags = " ".join(_badge(rid, "b-mock") for rid in q.req_ids)
            st.markdown(
                f'<div class="card-soft">{sev_badge} {req_tags} '
                f'<span class="small-muted">Info gain: {q.info_gain_score:.2f}</span>'
                f'<br><strong>Q{idx}. {_esc(q.prompt)}</strong></div>',
                unsafe_allow_html=True,
            )
            default_hint = q.default_assumption.strip()
            widget_key = f"ans_{state.session_id}_t{state.turn_count}_{q.question_id}"
            if default_hint:
                col_hint, col_btn = st.columns([4, 1])
                col_hint.caption(f"Suggested default: {default_hint}")
                if col_btn.button("Use default", key=f"use_{widget_key}", use_container_width=True):
                    st.session_state[widget_key] = default_hint
                    st.rerun()
            ans = st.text_input(
                f"Your answer for {q.question_id}",
                key=widget_key,
                placeholder="Type your decision or click 'Use default' above...",
                label_visibility="collapsed",
            )
            if ans.strip():
                answers_collected.append({"question_id": q.question_id, "answer": ans.strip()})
    else:
        st.caption("No pending questions remain for this turn.")

    col_delta, col_synth = st.columns(2)
    with col_delta:
        if st.button(
            "Submit Answers & Re-Check Delta",
            use_container_width=True,
            disabled=not answers_collected,
        ):
            with st.status("Running delta-only 5-critic re-check...", expanded=True) as box:
                progress_bar = st.progress(0.0, text="0% — Applying user answers...")
                on_progress = _make_live_progress_reporter(box, progress_bar)
                updated_state, turn_metrics = submit_workbench_answers(
                    state,
                    answers_collected,
                    mode=mode,
                    sessions_dir=SESSIONS_DIR,
                    local_model=status.local_model,
                    progress_callback=on_progress,
                )
                box.update(label=f"✅ Delta Turn {updated_state.turn_count} complete!", state="complete")
            st.session_state["v2_state"] = updated_state
            st.session_state["v2_metrics"] = _merge_metrics(metrics, turn_metrics)
            st.rerun()

    with col_synth:
        if st.button(
            "Finalize & Synthesize Verified Spec (Stages 3–5)",
            type="primary",
            use_container_width=True,
        ):
            try:
                with st.status(
                    "Running Stage 3 (Socio-Tech Triage), Stage 4 (Alloy 6.2 + Vacuity), & Stage 5 (Locked PBT)...",
                    expanded=True,
                ) as box:
                    progress_bar = st.progress(0.0, text="0% — Preparing synthesis...")
                    on_progress = _make_live_progress_reporter(box, progress_bar)
                    working_state = state
                    working_metrics = metrics
                    if answers_collected:
                        working_state, ans_metrics = submit_workbench_answers(
                            working_state,
                            answers_collected,
                            mode=mode,
                            sessions_dir=SESSIONS_DIR,
                            local_model=status.local_model,
                            progress_callback=on_progress,
                        )
                        working_metrics = _merge_metrics(working_metrics, ans_metrics)
                    synth = synthesize_workbench_bundle(
                        working_state,
                        mode=mode,
                        sessions_dir=SESSIONS_DIR,
                        accept_defaults=True,
                        use_live_alloy=use_live_alloy,
                        local_model=status.local_model,
                        progress_callback=on_progress,
                    )
                    box.update(label="✅ Verified handoff bundle sealed!", state="complete")
            except Exception as exc:
                st.error(f"Synthesis failed: {exc}")
                return

            st.session_state["v2_state"] = load_saved_session(state.session_id, SESSIONS_DIR)
            st.session_state["v2_synthesis"] = synth
            st.session_state["v2_metrics"] = _merge_metrics(working_metrics, synth.metrics)
            st.session_state["v2_stage"] = "bundle"
            st.rerun()

    st.divider()
    tab_reqs, tab_findings, tab_dis = st.tabs(
        [
            f"Atomic Requirements ({len(state.graph.nodes)})",
            f"5-Critic Findings ({len(state.findings)})",
            f"Critic Disagreements ({len(state.disagreements)})",
        ]
    )
    with tab_reqs:
        for node in state.graph.nodes:
            cat_badge = _badge(node.kind.value, "b-cloud")
            prio_badge = _badge(node.priority, "b-local")
            st_badge = _badge(node.status.value, "b-mock")
            st.markdown(
                f'<div class="card"><strong>{_esc(node.req_id)} — {_esc(node.title)}</strong> '
                f'{cat_badge} {prio_badge} {st_badge}'
                f'<br>{_esc(node.statement)}</div>',
                unsafe_allow_html=True,
            )
            if node.acceptance_criteria:
                for ac in node.acceptance_criteria:
                    st.caption(f"Acceptance: {ac}")

    with tab_findings:
        for finding in state.findings:
            sev = finding.severity.value
            status_lbl = "RESOLVED" if finding.resolved else sev.upper()
            status_cls = "b-ok" if finding.resolved else f"b-{sev}"
            critic_name = CRITIC_LABELS.get(finding.critic.value, finding.critic.value)
            st.markdown(
                f'<div class="card">{_badge(status_lbl, status_cls)} '
                f'{_badge(critic_name, "b-local")} {_badge(finding.req_id, "b-mock")}'
                f'<br><strong>{_esc(finding.title)}</strong><br>'
                f'{_esc(finding.description)}</div>',
                unsafe_allow_html=True,
            )

    with tab_dis:
        if not state.disagreements:
            st.caption("No inter-critic disagreements triggered in this session.")
        for d in state.disagreements:
            st.markdown(
                f'<div class="card"><strong>{_esc(d.req_id)}</strong> — '
                f'{_esc(d.summary)}<br>'
                f'<span class="small-muted">Resolution: {_esc(d.resolution or "Pending")} '
                f'| Cloud verified: {d.cloud_verified}</span></div>',
                unsafe_allow_html=True,
            )


def _render_bundle_screen() -> None:
    synth: SynthesisResult | None = st.session_state["v2_synthesis"]
    state = st.session_state["v2_state"]
    metrics: RouterCallMetrics = st.session_state["v2_metrics"]
    if synth is None or state is None:
        st.session_state["v2_stage"] = "input"
        st.rerun()
        return

    st.title(f"Stage 3–5 Verified Specification Bundle (`{synth.session_id}`)")

    alloy_mode_lbl = "Live Alloy 6.2" if synth.used_live_alloy else "Mock Alloy"
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Alloy 6.2 Gate", synth.alloy_status, delta=alloy_mode_lbl)
    k2.metric("Vacuity Gate", "PASSED" if synth.vacuity_checked else "SKIPPED")
    k3.metric("PBT SHA-256 Lock", "VERIFIED" if synth.lock_verified else "FAILED")
    k4.metric(
        "Local-First Share",
        f"{metrics.local_share_pct:.1f}%",
        delta=f"{metrics.local_calls} local / {metrics.cloud_calls} cloud",
    )

    # Triage track badges
    if synth.triage_counts:
        badges_html = " ".join(
            _badge(f"{track.upper()}: {cnt}", TRACK_BADGE.get(track, "b-mock"))
            for track, cnt in sorted(synth.triage_counts.items())
        )
        st.markdown(f"**Socio-Technical Triage:** {badges_html}", unsafe_allow_html=True)

    # Download bar
    zip_bytes = package_bundle_zip_bytes(synth.out_dir)
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button(
        "Download Full Bundle (.zip)",
        data=zip_bytes,
        file_name=f"reqhq_bundle_{synth.session_id}.zip",
        mime="application/zip",
        type="primary",
        use_container_width=True,
    )
    d2.download_button(
        "Download Spec.md",
        data=synth.spec_md.read_text(encoding="utf-8"),
        file_name=f"{synth.session_id}_Spec.md",
        mime="text/markdown",
        use_container_width=True,
    )
    d3.download_button(
        "Download PBT_Spec.yaml",
        data=synth.pbt_spec_yaml.read_text(encoding="utf-8"),
        file_name=f"{synth.session_id}_PBT_Spec.yaml",
        mime="text/yaml",
        use_container_width=True,
    )
    d4.download_button(
        "Download Traceability JSON",
        data=synth.traceability_matrix_json.read_text(encoding="utf-8"),
        file_name=f"{synth.session_id}_traceability_matrix.json",
        mime="application/json",
        use_container_width=True,
    )

    st.caption(f"Persisted bundle directory: `{synth.out_dir}`")

    tab_trace, tab_adrs, tab_alloy, tab_pbt, tab_handoff = st.tabs(
        [
            "Requirements & Traceability",
            f"ADRs & Process/Training ({len(synth.adr_files)} ADRs)",
            "Alloy 6.2 & Vacuity Gate (Spec.md)",
            "Locked Guardrails & PBT",
            "Handoff Instructions",
        ]
    )

    with tab_trace:
        trace_data = json.loads(synth.traceability_matrix_json.read_text(encoding="utf-8"))
        rows = trace_data.get("entries", []) if isinstance(trace_data, dict) else []
        if rows:
            st.dataframe(rows, use_container_width=True)
        else:
            st.json(trace_data)

    with tab_adrs:
        st.subheader("Design.md")
        st.markdown(synth.design_md.read_text(encoding="utf-8"))
        st.divider()
        st.subheader("Process_and_Training.md")
        st.markdown(synth.process_training_md.read_text(encoding="utf-8"))
        if synth.adr_files:
            st.divider()
            st.subheader("Generated Target-System ADRs (`ADRs/`)")
            for adr_path in synth.adr_files:
                with st.expander(adr_path.name):
                    st.markdown(adr_path.read_text(encoding="utf-8"))

    with tab_alloy:
        st.markdown(synth.spec_md.read_text(encoding="utf-8"))

    with tab_pbt:
        st.subheader("Tamper Lock (`pbt_lock.sha256`)")
        st.code(synth.lock_file.read_text(encoding="utf-8"), language="text")
        st.subheader("Contract Specification (`PBT_Spec.yaml`)")
        st.code(synth.pbt_spec_yaml.read_text(encoding="utf-8"), language="yaml")
        for g_path in synth.guardrail_files:
            with st.expander(f"Pydantic Runtime Guardrail: {g_path.name}"):
                st.code(g_path.read_text(encoding="utf-8"), language="python")
        for t_path in synth.pbt_test_files:
            with st.expander(f"Locked Hypothesis PBT Suite: {t_path.name}"):
                st.code(t_path.read_text(encoding="utf-8"), language="python")

    with tab_handoff:
        st.markdown(synth.instructions_md.read_text(encoding="utf-8"))

    if st.button("Back to Delta Q&A"):
        st.session_state["v2_stage"] = "elicit"
        st.rerun()


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    _init_session_state()
    status = _cached_runtime_status()
    mode, use_live_alloy = _render_sidebar(status)
    _render_steps(st.session_state["v2_stage"])

    stage = st.session_state["v2_stage"]
    if stage == "input":
        _render_input_screen(status, mode)
    elif stage == "elicit":
        _render_elicit_screen(status, mode, use_live_alloy)
    else:
        _render_bundle_screen()


if __name__ == "__main__":
    main()
