"""Unit and Hypothesis property-based tests for the local-first ReqHQ v2 Streamlit workbench."""

from __future__ import annotations

import ast
import io
from pathlib import Path
import tempfile
import zipfile

from hypothesis import example, given, settings
from hypothesis import strategies as st
import pytest

from reqhq.alloy import AlloyRunResult, AlloyRunStatus, HeadlessAlloyRunner, MockAlloyAnalyzer
from reqhq.config import ReqHQConfig
from reqhq.elicitation import CriticDomain, CriticFinding, FindingSeverity
from reqhq.llm import LLMRequest, LLMResponse, MockProvider, ProviderRouter
from reqhq.security import EncryptedCredentialVault, PBKDF2FernetProtector
from reqhq.ui import (
    SAMPLE_PRDS,
    RouterCallMetrics,
    TrackedProviderRouter,
    WorkbenchMode,
    build_workbench_router,
    count_open_findings,
    inspect_runtime_status,
    list_saved_sessions,
    load_saved_session,
    package_bundle_zip_bytes,
    resolve_alloy_jar_path,
    start_workbench_session,
    submit_workbench_answers,
    synthesize_workbench_bundle,
)


def _write_test_vault(vault_path: Path, secrets_map: dict[str, str]) -> None:
    vault = EncryptedCredentialVault(
        vault_path,
        protector=PBKDF2FernetProtector(passphrase="test-ui-seed", iterations=10_000),
    )
    vault.set_many(secrets_map)


def test_sample_prds_present_and_non_empty() -> None:
    assert len(SAMPLE_PRDS) >= 3
    for title, info in SAMPLE_PRDS.items():
        assert title.strip()
        assert info["tagline"].strip()
        assert len(info["text"].split()) >= 20


def test_tracked_provider_router_records_local_cloud_and_cache() -> None:
    inner = ProviderRouter(
        local_provider=MockProvider(default_response="ok"),
        strict_local=True,
        enable_cache=False,
    )
    tracked = TrackedProviderRouter(inner)
    assert tracked.strict_local is True
    assert tracked.local_provider is inner.local_provider
    assert tracked.cloud_providers == []

    resp = tracked.route(LLMRequest(prompt="ping"))
    assert resp.text == "ok"
    assert tracked.metrics.local_calls == 1
    assert tracked.metrics.cloud_calls == 0
    assert tracked.metrics.local_share_pct == 100.0

    # Record verified cloud & cached responses directly
    tracked.record(
        LLMResponse(
            text="cloud-ok",
            provider="gemini",
            model="gemini-3.1-flash-lite",
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            cloud_verified=True,
            cached=True,
            pii_redactions=2,
        )
    )
    tracked.record(
        LLMResponse(
            text="cloud-repeat",
            provider="gemini",
            model="gemini-3.1-flash-lite",
            prompt_tokens=5,
            completion_tokens=5,
            total_tokens=10,
            cloud_verified=True,
            cached=False,
        )
    )
    assert tracked.metrics.cloud_calls == 2
    assert tracked.metrics.cached_hits == 1
    assert tracked.metrics.cloud_tokens == 40
    assert tracked.metrics.pii_redactions == 2
    assert tracked.metrics.providers_seen.count("gemini") == 1


def test_resolve_alloy_jar_path_precedence(tmp_path: Path) -> None:
    explicit_jar = tmp_path / "explicit.jar"
    explicit_jar.write_bytes(b"jar")
    fallback_jar = tmp_path / "fallback.jar"
    fallback_jar.write_bytes(b"jar")

    cfg_with_jar = ReqHQConfig(alloy_jar_path=explicit_jar)
    assert resolve_alloy_jar_path(cfg_with_jar, default_candidate=fallback_jar) == explicit_jar

    cfg_none = ReqHQConfig(alloy_jar_path=None)
    assert resolve_alloy_jar_path(cfg_none, default_candidate=fallback_jar) == fallback_jar
    assert (
        resolve_alloy_jar_path(cfg_none, default_candidate=tmp_path / "missing.jar")
        is None
    )


def test_build_workbench_router_all_modes_and_vault_handling(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sessions_dir = tmp_path / "sessions"
    vault_path = tmp_path / "credentials.vault.enc"

    # 1. Offline mock mode
    mock_router = build_workbench_router(WorkbenchMode.OFFLINE_MOCK, sessions_dir)
    assert mock_router.strict_local is True
    assert mock_router.cloud_providers == []

    # 2. Strict local mode (never attaches cloud providers even if keys exist)
    strict_router = build_workbench_router(
        WorkbenchMode.STRICT_LOCAL,
        sessions_dir,
        env={"GEMINI_API_KEY": "AIzaSyValidKey1234567890", "GROQ_API_KEY": "gsk_validKey1234567890"},
    )
    assert strict_router.strict_local is True
    assert strict_router.cloud_providers == []

    # 3. Local-first reading valid keys from env
    env_router = build_workbench_router(
        WorkbenchMode.LOCAL_FIRST,
        sessions_dir,
        vault_path=vault_path,
        env={"GEMINI_API_KEY": "AIzaSyValidKey1234567890", "GROQ_API_KEY": "gsk_validKey1234567890"},
    )
    assert env_router.strict_local is False
    assert len(env_router.cloud_providers) == 2

    # 4. Local-first reading from encrypted vault (with deterministic test protector)
    test_protector = PBKDF2FernetProtector(passphrase="test-ui-seed", iterations=10_000)
    monkeypatch.setattr("reqhq.security.credential_vault.default_secret_protector", lambda: test_protector)
    _write_test_vault(
        vault_path,
        {"GEMINI_API_KEY": "AIzaSyVaultKey1234567890", "GROQ_API_KEY": "gsk_vaultKey1234567890"},
    )
    vault_router = build_workbench_router(
        WorkbenchMode.LOCAL_FIRST,
        sessions_dir,
        vault_path=vault_path,
        env={},
    )
    assert len(vault_router.cloud_providers) == 2

    # 5. Corrupted vault fails safely to 0 cloud providers instead of crashing UI
    vault_path.write_text("{corrupt-json", encoding="utf-8")
    corrupt_router = build_workbench_router(
        WorkbenchMode.LOCAL_FIRST,
        sessions_dir,
        vault_path=vault_path,
        env={},
    )
    assert corrupt_router.cloud_providers == []


def test_inspect_runtime_status_with_and_without_ollama(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jar_file = tmp_path / "alloy.jar"
    jar_file.write_bytes(b"jar")
    monkeypatch.setattr("reqhq.ui.v2_workbench.shutil.which", lambda _cmd: "C:/java/bin/java.exe")

    status_no_probe = inspect_runtime_status(
        tmp_path / "sessions",
        check_ollama=False,
        env={"REQHQ_HARDWARE_TIER": "0"},
        default_alloy_candidate=jar_file,
    )
    assert status_no_probe.hardware_tier == 0
    assert status_no_probe.ollama_running is False
    assert status_no_probe.alloy_available is True
    assert status_no_probe.alloy_jar_path == str(jar_file)

    monkeypatch.setattr(
        "reqhq.ui.v2_workbench.OllamaRuntimeManager.list_installed_models",
        lambda self: ["qwen3:4b", "phi4-mini:latest"],
    )
    monkeypatch.setattr(
        "reqhq.ui.v2_workbench.OllamaRuntimeManager.is_daemon_running",
        lambda self: True,
    )
    status_probed = inspect_runtime_status(
        tmp_path / "sessions",
        check_ollama=True,
        env={"REQHQ_HARDWARE_TIER": "0"},
        default_alloy_candidate=tmp_path / "missing.jar",
    )
    assert status_probed.ollama_running is True
    assert status_probed.ollama_has_model is True
    assert status_probed.alloy_available is False
    assert status_probed.alloy_jar_path is None


def test_workbench_end_to_end_prompt_answers_synthesis_and_resume(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    rel_sessions = Path("rel_sessions")

    # Input validation guards
    with pytest.raises(ValueError, match="Provide either PRD text"):
        start_workbench_session(prompt_text="   ", mode=WorkbenchMode.OFFLINE_MOCK, sessions_dir=rel_sessions)
    with pytest.raises(ValueError, match="Unsupported file type"):
        start_workbench_session(
            upload_name="bad.exe",
            upload_bytes=b"bin",
            mode=WorkbenchMode.OFFLINE_MOCK,
            sessions_dir=rel_sessions,
        )

    assert list_saved_sessions(tmp_path / "never_created") == []
    assert list_saved_sessions(rel_sessions) == []
    with pytest.raises(FileNotFoundError):
        load_saved_session("does-not-exist", rel_sessions)

    # Start from pasted PRD with live progress callback
    start_events: list[tuple[str, float]] = []
    started = start_workbench_session(
        prompt_text=(
            "Build a refund SLA engine. Auto-approve refunds under $100 within 2 seconds. "
            "Require manager sign-off SOP above $500 and quarterly staff training."
        ),
        mode=WorkbenchMode.OFFLINE_MOCK,
        sessions_dir=rel_sessions,
        session_id="wb-prompt-01",
        progress_callback=lambda msg, pct: start_events.append((msg, pct)),
    )
    assert any("Ingestion complete" in msg for msg, _ in start_events)
    assert any("Critic 1/5" in msg for msg, _ in start_events)
    assert any("Critic 5/5" in msg for msg, _ in start_events)
    assert start_events[-1][1] == 1.0
    assert all(0.0 <= pct <= 1.0 for _, pct in start_events)
    assert started.session_id == "wb-prompt-01"
    assert started.ingestion.source_kind == "prompt"
    assert len(started.state.graph.nodes) >= 1
    assert "wb-prompt-01" in list_saved_sessions(rel_sessions)
    resumed = load_saved_session("wb-prompt-01", rel_sessions)
    assert resumed.session_id == "wb-prompt-01"

    # Count open findings helper
    counts = count_open_findings(started.state)
    assert set(counts.keys()) == {"blocker", "major", "minor"}
    # Mark one finding resolved to exercise resolved skip branch
    state_copy = started.state.model_copy(deep=True)
    state_copy.findings.append(
        CriticFinding(
            finding_id="F-RES-1",
            req_id=state_copy.graph.nodes[0].req_id,
            critic=CriticDomain.NON_FUNCTIONAL_QUALITY,
            severity=FindingSeverity.MINOR,
            title="Resolved note",
            description="Already handled",
            suggested_question="Confirm?",
            resolved=True,
        )
    )
    assert count_open_findings(state_copy)["minor"] == counts["minor"]

    # Submit answers (including one blank entry that should be filtered out)
    answers = []
    if started.state.pending_questions:
        answers.append(
            {
                "question_id": started.state.pending_questions[0].question_id,
                "answer": "Auto-approve under $100 in 2s; manager SOP above $500.",
            }
        )
    answers.append({"question_id": "ignored", "answer": "   "})
    delta_events: list[tuple[str, float]] = []
    updated_state, turn_metrics = submit_workbench_answers(
        started.state,
        answers,
        mode=WorkbenchMode.OFFLINE_MOCK,
        sessions_dir=rel_sessions,
        progress_callback=lambda msg, pct: delta_events.append((msg, pct)),
    )
    assert delta_events and delta_events[-1][1] == 1.0
    assert updated_state.turn_count == started.state.turn_count + 1
    assert turn_metrics.total_calls >= 0

    # Synthesize full bundle (Stages 3-5) with live progress callback
    synth_events: list[tuple[str, float]] = []
    synth = synthesize_workbench_bundle(
        updated_state,
        mode=WorkbenchMode.OFFLINE_MOCK,
        sessions_dir=rel_sessions,
        accept_defaults=True,
        progress_callback=lambda msg, pct: synth_events.append((msg, pct)),
    )
    assert any("Socio-Technical Triage" in msg for msg, _ in synth_events)
    assert any("Vacuity Gate" in msg for msg, _ in synth_events)
    assert synth_events[-1][1] == 1.0
    assert synth.used_live_alloy is False
    assert synth.lock_verified is True
    assert synth.spec_md.is_file()
    assert synth.design_md.is_file()
    assert synth.process_training_md.is_file()
    assert synth.pbt_spec_yaml.is_file()
    assert synth.lock_file.is_file()
    assert synth.traceability_matrix_json.is_file()
    assert synth.instructions_md.is_file()
    assert sum(synth.triage_counts.values()) == len(updated_state.graph.nodes)

    # Zip packaging
    zip_bytes = package_bundle_zip_bytes(synth.out_dir)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = set(zf.namelist())
        assert "Spec.md" in names
        assert "PBT_Spec.yaml" in names
        assert "pbt_lock.sha256" in names
        assert "HANDOFF_INSTRUCTIONS.md" in names

    with pytest.raises(FileNotFoundError):
        package_bundle_zip_bytes(tmp_path / "missing_bundle")


def test_workbench_file_upload_and_alloy_branch_selection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sessions_dir = tmp_path / "sessions"
    md_bytes = (
        "# Checkout PRD\n\n"
        "Users shall check out within 500ms.\n"
        "Finance analysts shall review chargebacks via manual SOP.\n"
    ).encode("utf-8")

    started = start_workbench_session(
        upload_name="checkout.md",
        upload_bytes=md_bytes,
        mode=WorkbenchMode.OFFLINE_MOCK,
        sessions_dir=sessions_dir,
        session_id="wb-file-01",
    )
    assert started.ingestion.source_kind == "file"
    assert started.ingestion.source_name == "checkout.md"

    # Exercise explicit analyzer branch (already finalized state)
    mock_router = build_workbench_router(WorkbenchMode.OFFLINE_MOCK, sessions_dir)
    synth_explicit = synthesize_workbench_bundle(
        started.state,
        mode=WorkbenchMode.OFFLINE_MOCK,
        sessions_dir=sessions_dir,
        out_dir=tmp_path / "bundle_explicit",
        router=mock_router,
        analyzer=MockAlloyAnalyzer(),
    )
    assert synth_explicit.used_live_alloy is False

    # Re-synthesize an already-finalized state under LOCAL_FIRST with fallback to MockAlloyAnalyzer
    finalized_state = load_saved_session("wb-file-01", sessions_dir)
    assert finalized_state.finalized is True
    synth_fallback = synthesize_workbench_bundle(
        finalized_state,
        mode=WorkbenchMode.LOCAL_FIRST,
        sessions_dir=sessions_dir,
        out_dir=tmp_path / "bundle_fallback",
        router=mock_router,
        use_live_alloy=True,
        default_alloy_candidate=tmp_path / "no_alloy.jar",
    )
    assert synth_fallback.used_live_alloy is False

    # Exercise live HeadlessAlloyRunner selection branch without calling real Java
    fake_jar = tmp_path / "fake_alloy.jar"
    fake_jar.write_bytes(b"jar")
    monkeypatch.setattr(HeadlessAlloyRunner, "is_available", lambda self: True)
    monkeypatch.setattr(
        HeadlessAlloyRunner,
        "run_check",
        lambda self, core_als, behavior_als, *, work_dir, max_scope=4, check_vacuity=True: AlloyRunResult(
            status=AlloyRunStatus.VERIFIED,
            command="java -jar fake_alloy.jar",
            exit_code=0,
            vacuity_passed=check_vacuity,
        ),
    )
    synth_live = synthesize_workbench_bundle(
        finalized_state,
        mode=WorkbenchMode.LOCAL_FIRST,
        sessions_dir=sessions_dir,
        out_dir=tmp_path / "bundle_live",
        router=mock_router,
        use_live_alloy=True,
        default_alloy_candidate=fake_jar,
    )
    assert synth_live.used_live_alloy is True
    assert synth_live.alloy_status == AlloyRunStatus.VERIFIED.value


def test_reqhq_app_entry_point_parses_cleanly() -> None:
    app_path = Path(__file__).resolve().parents[2] / "reqhq_app.py"
    assert app_path.is_file()
    tree = ast.parse(app_path.read_text(encoding="utf-8"))
    func_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert {"main", "_render_sidebar", "_render_input_screen", "_render_elicit_screen", "_render_bundle_screen"} <= func_names


def test_reqhq_app_streamlit_three_screen_walkthrough(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[2] / "reqhq_app.py"
    monkeypatch.chdir(tmp_path)
    at = AppTest.from_file(str(app_path), default_timeout=30).run()
    assert not at.exception
    assert "Local-First" in at.title[0].value

    at.sidebar.radio[0].set_value(WorkbenchMode.OFFLINE_MOCK).run()
    at.button[0].click().run()
    assert not at.exception

    run_btn = [b for b in at.button if "Demo" in b.label or "Analyze" in b.label][0]
    run_btn.click().run()
    assert not at.exception
    assert "5-Critic Delta Q&A" in at.title[0].value

    synth_btn = [b for b in at.button if "Synthesize" in b.label][0]
    synth_btn.click().run()
    assert not at.exception
    assert "Verified Specification Bundle" in at.title[0].value


def test_adr_0029_recorded_accepted_and_names_live_ui_symbols() -> None:
    from reqhq.adr import ADRManager

    adr_dir = Path(__file__).resolve().parents[2] / "docs" / "adr"
    manager = ADRManager(adr_dir)
    by_num = {rec.number: rec for rec in manager.list_adrs(include_archived=True)}
    record = by_num["0029"]
    assert record.status in ("Accepted", "Superseded")
    actions = [e.action for e in manager.audit.read_entries() if e.adr_number == "0029"]
    assert actions[:2] == ["created", "accepted"]
    assert b"\r\n" not in record.path.read_bytes()
    content = record.path.read_text(encoding="utf-8")
    for token in (
        "reqhq_app.py",
        "src/reqhq/ui/v2_workbench.py",
        "WorkbenchMode",
        "TrackedProviderRouter",
        "ADR-0002",
    ):
        assert token in content, f"ADR-0029 missing expected token: {token}"


@given(
    local_calls=st.integers(min_value=0, max_value=500),
    cloud_calls=st.integers(min_value=0, max_value=500),
)
@example(local_calls=0, cloud_calls=0)
@example(local_calls=1, cloud_calls=0)
@example(local_calls=0, cloud_calls=1)
@settings(derandomize=True, max_examples=50)
def test_pbt_router_call_metrics_local_share_bounds(
    local_calls: int,
    cloud_calls: int,
) -> None:
    metrics = RouterCallMetrics(local_calls=local_calls, cloud_calls=cloud_calls)
    assert metrics.total_calls == local_calls + cloud_calls
    assert 0.0 <= metrics.local_share_pct <= 100.0
    if cloud_calls == 0:
        assert metrics.local_share_pct == 100.0
    elif local_calls == 0:
        assert metrics.local_share_pct == 0.0


@given(
    files=st.dictionaries(
        keys=st.from_regex(r"[a-z][a-z0-9_]{0,8}(/[a-z][a-z0-9_]{0,8})?\.txt", fullmatch=True),
        values=st.text(
            alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs")),
            min_size=0,
            max_size=80,
        ),
        min_size=1,
        max_size=6,
    )
)
@settings(derandomize=True, max_examples=30, deadline=None)
def test_pbt_package_bundle_zip_roundtrip(files: dict[str, str]) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        for rel, content in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")

        raw_zip = package_bundle_zip_bytes(root)
        with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
            names = set(zf.namelist())
            assert names == set(files.keys())
            for rel, expected in files.items():
                assert "\\" not in rel
                assert zf.read(rel).decode("utf-8") == expected
