"""Local-first ReqHQ v2 workbench backend (zero Streamlit dependency for 100% testability).

Orchestrates the full 5-stage ReqHQ v2 pipeline for interactive UI sessions:
  Stage 1: Smart ingestion (PDF/DOCX/MD/TXT snapshot, normalize, hierarchical chunking)
  Stage 2: 5 sequential local critics on Ollama + delta-convergence Q&A
  Stage 3: Socio-technical triage (Software / Process / Training / Hybrid) + ADRs
  Stage 4: Two-layer literate Alloy 6.2 formal verification + Vacuity Gate
  Stage 5: Dual-layer Pydantic v2 + Hypothesis PBT guardrails & pbt_lock.sha256 bundle
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from enum import Enum
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import time
import zipfile
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from reqhq.alloy import (
    AlloyAnalyzer,
    AlloyCompatMode,
    AlloySpecEmitter,
    AlloyVerificationController,
    HeadlessAlloyRunner,
    MockAlloyAnalyzer,
)
from reqhq.config import ReqHQConfig
from reqhq.elicitation import (
    CriticPanel,
    ElicitationEngine,
    ElicitationState,
    FindingSeverity,
)
from reqhq.harness import build_handoff_bundle
from reqhq.ingestion import (
    SUPPORTED_EXTENSIONS,
    HierarchicalChunker,
    SnapshotStore,
    normalize_file,
)
from reqhq.llm import (
    EscalationReason,
    GeminiFreeProvider,
    GroqFreeProvider,
    LLMRequest,
    LLMResponse,
    MockProvider,
    OllamaLocalProvider,
    OllamaRuntimeManager,
    ProviderRouter,
    QuotaLedger,
)
from reqhq.llm.hardware_profiler import HardwareProfiler
from reqhq.llm.model_registry import get_model_for_tier
from reqhq.llm.ollama_runtime import normalize_model_tag
from reqhq.pbt import PBTSpecEmitter, verify_contract_lock
from reqhq.security import (
    EncryptedCredentialVault,
    VaultDecryptionError,
    is_valid_credential_value,
)
from reqhq.store import EventKind, PromptCache, SessionEventLog
from reqhq.synthesis import (
    SocioTechnicalTriager,
    build_assumption_adrs,
    build_routing_adrs,
    emit_design_md,
)

DEFAULT_ALLOY_JAR_CANDIDATE = Path("C:/tools/alloy/org.alloytools.alloy.dist.jar")

ProgressCallback = Callable[[str, float], None]

_CRITIC_DISPLAY_NAMES: dict[str, str] = {
    "functional_completeness": "Functional Completeness Critic",
    "non_functional_quality": "NFR (Performance / Security / SLA) Critic",
    "logical_consistency": "Logical Consistency Critic",
    "process_operational": "Process & Human Ops Critic",
    "training_adoption": "Training & Adoption Critic",
}


def _emit_progress(
    callback: ProgressCallback | None,
    message: str,
    progress: float,
) -> None:
    if callback is not None:
        clamped = min(1.0, max(0.0, float(progress)))
        callback(message, clamped)


class _ProgressCriticAdapter:
    """Thin decorator around a BaseCritic that reports start/completion progress."""

    def __init__(
        self,
        inner: Any,
        *,
        index: int,
        total: int,
        start_pct: float,
        end_pct: float,
        callback: ProgressCallback | None,
    ) -> None:
        self._inner = inner
        self.domain = inner.domain
        self.rubric = inner.rubric
        self._index = index
        self._total = total
        self._start_pct = start_pct
        self._end_pct = end_pct
        self._callback = callback

    def evaluate(
        self,
        router: Any,
        nodes: Any,
        *,
        graph: Any,
        glossary_header: str = "",
    ) -> Any:
        label = _CRITIC_DISPLAY_NAMES.get(self.domain.value, self.domain.value)
        _emit_progress(
            self._callback,
            f"Stage 2 — Critic {self._index}/{self._total}: {label} analyzing {len(nodes)} requirement(s)...",
            self._start_pct,
        )
        t0 = time.perf_counter()
        findings, conflicts = self._inner.evaluate(
            router,
            nodes,
            graph=graph,
            glossary_header=glossary_header,
        )
        elapsed = time.perf_counter() - t0
        _emit_progress(
            self._callback,
            f"Stage 2 — Critic {self._index}/{self._total}: {label} complete "
            f"({len(findings)} finding(s), {elapsed:.1f}s).",
            self._end_pct,
        )
        return findings, conflicts


def _build_observable_critic_panel(
    router: Any,
    callback: ProgressCallback | None,
    *,
    start_pct: float,
    end_pct: float,
) -> CriticPanel:
    base_panel = CriticPanel(router)
    if callback is None:
        return base_panel
    total = len(base_panel.critics)
    span = max(0.01, end_pct - start_pct)
    step = span / total
    wrapped = [
        _ProgressCriticAdapter(
            critic,
            index=idx + 1,
            total=total,
            start_pct=start_pct + idx * step,
            end_pct=start_pct + (idx + 1) * step,
            callback=callback,
        )
        for idx, critic in enumerate(base_panel.critics)
    ]
    return CriticPanel(router, critics=wrapped)

SAMPLE_PRDS: dict[str, dict[str, str]] = {
    "Refund SLA Engine (Socio-Tech + Logic)": {
        "tagline": "Showcases 5 critics, Software/Process/Training triage, Alloy 6.2 & locked PBT",
        "text": (
            "Build an automated refund SLA engine for e-commerce orders. "
            "Refund requests under $100 must be auto-approved within 2 seconds. "
            "Refund requests above $500 require finance manager sign-off following a documented "
            "fraud-review SOP before payout. Support agents must complete quarterly refund-policy "
            "training before handling escalations. No duplicate refund may ever be issued for the "
            "same order, and the API must maintain 99.9% uptime with audit logging."
        ),
    },
    "Shopping Checkout App (v1 Parity)": {
        "tagline": "Classic PRD for side-by-side comparison with the legacy v1 Streamlit demo",
        "text": (
            "Build a secure shopping app. Users can sign up with an email and password, "
            "browse products, add items to a cart, and check out. The checkout must be fast "
            "and never double-charge a card. We store user profile data and order history. "
            "Admins can refund orders."
        ),
    },
    "Hospital Discharge Workflow (Hybrid Ops)": {
        "tagline": "Demonstrates non-software Process SOP & Nurse Training routing alongside APIs",
        "text": (
            "Design a hospital patient discharge coordination system. Physicians sign digital "
            "discharge orders in the EHR portal. Pharmacists must verify medication reconciliation "
            "through a two-person manual verification SOP for high-risk prescriptions. "
            "Ward nurses must complete a hands-on discharge checklist training module before "
            "releasing patients. No patient may be marked discharged while an active lab alert "
            "is unresolved."
        ),
    },
}


class WorkbenchMode(str, Enum):
    """Execution mode for the ReqHQ v2 interactive workbench."""

    LOCAL_FIRST = "local_first"
    STRICT_LOCAL = "strict_local"
    OFFLINE_MOCK = "offline_mock"


class RuntimeStatus(BaseModel):
    """Read-only diagnostic snapshot of local hardware, Ollama, vault, and Alloy 6.2."""

    model_config = ConfigDict(extra="forbid")

    hardware_tier: int = Field(..., ge=0, le=3)
    gpu_name: str
    vram_gb: float = Field(..., ge=0.0, allow_inf_nan=False)
    local_model: str
    local_quantization: str
    ollama_base_url: str
    ollama_running: bool
    ollama_has_model: bool
    installed_models: list[str] = Field(default_factory=list)
    vault_present: bool
    gemini_configured: bool
    groq_configured: bool
    alloy_available: bool
    alloy_jar_path: str | None = None


class RouterCallMetrics(BaseModel):
    """Single-source call telemetry distinguishing local SLM vs verified cloud calls."""

    model_config = ConfigDict(extra="forbid")

    local_calls: int = Field(default=0, ge=0)
    cloud_calls: int = Field(default=0, ge=0)
    cached_hits: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    cloud_tokens: int = Field(default=0, ge=0)
    pii_redactions: int = Field(default=0, ge=0)
    providers_seen: list[str] = Field(default_factory=list)

    @property
    def total_calls(self) -> int:
        return self.local_calls + self.cloud_calls

    @property
    def local_share_pct(self) -> float:
        total = self.total_calls
        if total == 0:
            return 100.0
        return round((self.local_calls / total) * 100.0, 1)


class IngestionSummary(BaseModel):
    """Summary of Stage 1 source ingestion for UI display."""

    model_config = ConfigDict(extra="forbid")

    source_kind: str
    source_name: str
    char_count: int = Field(..., ge=0)
    chunk_count: int = Field(..., ge=1)
    truncation_ratio: float = Field(..., ge=0.0, le=1.0, allow_inf_nan=False)
    glossary_terms: int = Field(default=0, ge=0)


class WorkbenchSessionResult(BaseModel):
    """Result returned after starting a session or submitting an interactive delta turn."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    mode: WorkbenchMode
    sessions_dir: Path
    ingestion: IngestionSummary
    state: ElicitationState
    metrics: RouterCallMetrics


class SynthesisResult(BaseModel):
    """Result returned after running Stages 3-5 (Triage, Alloy 6.2 + Vacuity, Locked PBT)."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    out_dir: Path
    used_live_alloy: bool
    alloy_status: str
    vacuity_checked: bool
    alloy_repair_attempts: int = Field(..., ge=0)
    lock_verified: bool
    triage_counts: dict[str, int] = Field(default_factory=dict)
    adr_files: list[Path] = Field(default_factory=list)
    guardrail_files: list[Path] = Field(default_factory=list)
    pbt_test_files: list[Path] = Field(default_factory=list)
    spec_md: Path
    design_md: Path
    process_training_md: Path
    pbt_spec_yaml: Path
    traceability_matrix_json: Path
    lock_file: Path
    instructions_md: Path
    metrics: RouterCallMetrics


class TrackedProviderRouter:
    """Lightweight ProviderRouter proxy that records local vs verified-cloud call counts."""

    def __init__(self, inner: ProviderRouter) -> None:
        self.inner = inner
        self.metrics = RouterCallMetrics()

    @property
    def strict_local(self) -> bool:
        return self.inner.strict_local

    @property
    def local_provider(self) -> Any:
        return self.inner.local_provider

    @property
    def cloud_providers(self) -> list[Any]:
        return self.inner.cloud_providers

    def route(
        self,
        request: LLMRequest,
        *,
        escalation_reason: EscalationReason | None = None,
        bypass_cache: bool = False,
    ) -> LLMResponse:
        resp = self.inner.route(
            request,
            escalation_reason=escalation_reason,
            bypass_cache=bypass_cache,
        )
        self.record(resp)
        return resp

    def record(self, resp: LLMResponse) -> None:
        """Attribute a response strictly using resp.cloud_verified (ADR-0022)."""
        tokens = int(resp.total_tokens)
        if resp.cloud_verified:
            self.metrics.cloud_calls += 1
            self.metrics.cloud_tokens += tokens
        else:
            self.metrics.local_calls += 1
        if resp.cached:
            self.metrics.cached_hits += 1
        self.metrics.total_tokens += tokens
        self.metrics.pii_redactions += int(resp.pii_redactions)
        if resp.provider and resp.provider not in self.metrics.providers_seen:
            self.metrics.providers_seen.append(resp.provider)


def resolve_alloy_jar_path(
    cfg: ReqHQConfig | None = None,
    *,
    default_candidate: Path = DEFAULT_ALLOY_JAR_CANDIDATE,
) -> Path | None:
    """Resolve Alloy 6.2 JAR from config/env, falling back to standard local install path."""
    effective = cfg if cfg is not None else ReqHQConfig.from_env()
    if effective.alloy_jar_path is not None and effective.alloy_jar_path.is_file():
        return effective.alloy_jar_path
    if default_candidate.is_file():
        return default_candidate
    return None


def _load_vault_secrets(vault_path: Path) -> tuple[bool, dict[str, str]]:
    """Read encrypted vault without exposing plaintext on errors."""
    vault = EncryptedCredentialVault(vault_path)
    if not vault.exists():
        return False, {}
    try:
        return True, vault.load_all()
    except VaultDecryptionError:
        return True, {}


def _resolve_cloud_keys(
    *,
    vault_path: Path,
    env: Mapping[str, str] | None = None,
) -> tuple[bool, str, str]:
    """Resolve valid Gemini & Groq API keys from env first, then encrypted vault."""
    source = os.environ if env is None else env
    vault_present, vault_secrets = _load_vault_secrets(vault_path)

    def pick(key_name: str) -> str:
        raw_env = str(source.get(key_name, "")).strip()
        if raw_env and is_valid_credential_value(key_name, raw_env)[0]:
            return raw_env
        raw_vault = str(vault_secrets.get(key_name, "")).strip()
        if raw_vault and is_valid_credential_value(key_name, raw_vault)[0]:
            return raw_vault
        return ""

    return vault_present, pick("GEMINI_API_KEY"), pick("GROQ_API_KEY")


def inspect_runtime_status(
    sessions_dir: Path = Path(".reqhq_sessions"),
    *,
    check_ollama: bool = True,
    vault_path: Path | None = None,
    env: Mapping[str, str] | None = None,
    default_alloy_candidate: Path = DEFAULT_ALLOY_JAR_CANDIDATE,
) -> RuntimeStatus:
    """Inspect local hardware tier, Ollama daemon, encrypted vault, and Alloy 6.2 availability."""
    cfg = ReqHQConfig.from_env(env)
    effective_cfg = ReqHQConfig(
        sessions_dir=sessions_dir,
        vault_path=vault_path if vault_path is not None else cfg.vault_path,
        ollama_base_url=cfg.ollama_base_url,
        hardware_tier_override=cfg.hardware_tier_override,
        alloy_jar_path=cfg.alloy_jar_path,
    )
    profile = HardwareProfiler.detect(tier_override=effective_cfg.hardware_tier_override)
    model_spec = get_model_for_tier(profile.tier)

    ollama_running = False
    installed_models: list[str] = []
    if check_ollama:
        manager = OllamaRuntimeManager(
            base_url=effective_cfg.ollama_base_url,
            request_timeout_seconds=1.5,
        )
        installed_models = manager.list_installed_models()
        ollama_running = bool(installed_models) or manager.is_daemon_running()

    expected_tag = normalize_model_tag(model_spec.model_name)
    ollama_has_model = any(
        normalize_model_tag(name) == expected_tag for name in installed_models
    )

    vault_present, gemini_key, groq_key = _resolve_cloud_keys(
        vault_path=effective_cfg.resolved_vault_path(),
        env=env,
    )

    alloy_jar = resolve_alloy_jar_path(
        effective_cfg,
        default_candidate=default_alloy_candidate,
    )
    alloy_available = bool(
        alloy_jar is not None and shutil.which("java") is not None
    )

    return RuntimeStatus(
        hardware_tier=int(profile.tier),
        gpu_name=profile.gpu_name,
        vram_gb=profile.vram_gb,
        local_model=model_spec.model_name,
        local_quantization=model_spec.quantization,
        ollama_base_url=effective_cfg.ollama_base_url,
        ollama_running=ollama_running,
        ollama_has_model=ollama_has_model,
        installed_models=installed_models,
        vault_present=vault_present,
        gemini_configured=bool(gemini_key),
        groq_configured=bool(groq_key),
        alloy_available=alloy_available,
        alloy_jar_path=str(alloy_jar) if alloy_jar is not None else None,
    )


def build_workbench_router(
    mode: WorkbenchMode,
    sessions_dir: Path = Path(".reqhq_sessions"),
    *,
    local_model: str = "qwen3:4b",
    vault_path: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> TrackedProviderRouter:
    """Build a local-first TrackedProviderRouter for the chosen workbench mode."""
    resolved_sessions = Path(sessions_dir).resolve()
    resolved_sessions.mkdir(parents=True, exist_ok=True)

    if mode == WorkbenchMode.OFFLINE_MOCK:
        inner = ProviderRouter(
            local_provider=MockProvider(default_response=""),
            strict_local=True,
            enable_cache=False,
        )
        return TrackedProviderRouter(inner)

    cfg = ReqHQConfig.from_env(env)
    strict_local = mode == WorkbenchMode.STRICT_LOCAL or cfg.strict_local
    effective_cfg = ReqHQConfig(
        sessions_dir=resolved_sessions,
        strict_local=strict_local,
        ollama_base_url=cfg.ollama_base_url,
        ollama_timeout_seconds=cfg.ollama_timeout_seconds,
        quota_ceiling_ratio=cfg.quota_ceiling_ratio,
        quota_db_path=cfg.quota_db_path,
        cache_db_path=cfg.cache_db_path,
        vault_path=vault_path if vault_path is not None else cfg.vault_path,
        gemini_model=cfg.gemini_model,
        groq_model=cfg.groq_model,
    )

    cloud_providers: list[Any] = []
    if not effective_cfg.strict_local:
        _, gemini_key, groq_key = _resolve_cloud_keys(
            vault_path=effective_cfg.resolved_vault_path(),
            env=env,
        )
        if gemini_key:
            cloud_providers.append(
                GeminiFreeProvider(
                    api_key=gemini_key,
                    default_model=effective_cfg.gemini_model,
                )
            )
        if groq_key:
            cloud_providers.append(
                GroqFreeProvider(
                    api_key=groq_key,
                    default_model=effective_cfg.groq_model,
                )
            )

    inner = ProviderRouter(
        local_provider=OllamaLocalProvider(
            base_url=effective_cfg.ollama_base_url,
            default_model=local_model,
            timeout=effective_cfg.ollama_timeout_seconds,
        ),
        cloud_providers=cloud_providers,
        quota_ledger=QuotaLedger(
            effective_cfg.resolved_quota_db_path(),
            ceiling_ratio=effective_cfg.quota_ceiling_ratio,
        ),
        prompt_cache=PromptCache(effective_cfg.resolved_cache_db_path()),
        strict_local=effective_cfg.strict_local,
    )
    return TrackedProviderRouter(inner)


def start_workbench_session(
    *,
    prompt_text: str | None = None,
    upload_name: str | None = None,
    upload_bytes: bytes | None = None,
    mode: WorkbenchMode = WorkbenchMode.LOCAL_FIRST,
    sessions_dir: Path = Path(".reqhq_sessions"),
    session_id: str | None = None,
    local_model: str = "qwen3:4b",
    router: TrackedProviderRouter | None = None,
    progress_callback: ProgressCallback | None = None,
) -> WorkbenchSessionResult:
    """Ingest pasted PRD text or an uploaded file, initialize session, and run Turn 1 critics."""
    resolved_sessions = Path(sessions_dir).resolve()
    resolved_sessions.mkdir(parents=True, exist_ok=True)

    has_upload = upload_name is not None and upload_bytes is not None
    cleaned_prompt = (prompt_text or "").strip()
    if not has_upload and not cleaned_prompt:
        raise ValueError("Provide either PRD text or an uploaded source file.")

    if has_upload:
        suffix = Path(upload_name).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise ValueError(
                f"Unsupported file type '{suffix}'. Supported formats: {supported}"
            )

    _emit_progress(
        progress_callback,
        f"Initializing session & local-first router ({mode.value}, model `{local_model}`)...",
        0.05,
    )
    tracked = router if router is not None else build_workbench_router(
        mode,
        resolved_sessions,
        local_model=local_model,
    )
    profile = HardwareProfiler.detect()
    event_log = SessionEventLog(resolved_sessions)
    metadata: dict[str, Any] = {
        "strict_local": mode != WorkbenchMode.LOCAL_FIRST,
        "workbench_mode": mode.value,
        "hardware_tier": int(profile.tier),
        "local_model": local_model,
    }
    if cleaned_prompt:
        metadata["prompt"] = cleaned_prompt

    created_id = event_log.create_session(session_id=session_id, metadata=metadata)
    critic_panel = _build_observable_critic_panel(
        tracked,
        progress_callback,
        start_pct=0.40,
        end_pct=0.92,
    )
    engine = ElicitationEngine(tracked, event_log, critic_panel=critic_panel)

    if has_upload:
        assert upload_name is not None and upload_bytes is not None
        _emit_progress(
            progress_callback,
            f"Stage 1 — Ingesting, normalizing, and chunking uploaded file `{upload_name}`...",
            0.12,
        )
        snapshot_store = SnapshotStore(resolved_sessions)
        snap = snapshot_store.save_snapshot(
            session_id=created_id,
            filename=upload_name,
            content=upload_bytes,
            source_uri=f"upload://{upload_name}",
            source_type="local",
        )
        doc = normalize_file(snap.snapshot_path, source_sha256=snap.sha256)
        chunk_result = HierarchicalChunker().chunk(doc)
        chunks_file = resolved_sessions / created_id / "chunking_results.json"
        chunks_file.write_text(
            json.dumps([chunk_result.model_dump(mode="json")], indent=2),
            encoding="utf-8",
        )
        event_log.append_event(
            created_id,
            EventKind.SOURCE_INGESTED,
            payload={
                "filename": upload_name,
                "source_uri": f"upload://{upload_name}",
                "sha256": doc.source_sha256,
                "parser_name": doc.parser_name,
                "char_count": doc.char_count,
                "chunk_count": chunk_result.chunk_count,
                "truncation_ratio": chunk_result.truncation_ratio,
            },
        )
        ingestion = IngestionSummary(
            source_kind="file",
            source_name=upload_name,
            char_count=doc.char_count,
            chunk_count=max(1, chunk_result.chunk_count),
            truncation_ratio=chunk_result.truncation_ratio,
            glossary_terms=len(chunk_result.glossary.entries),
        )
        _emit_progress(
            progress_callback,
            f"Stage 1 — Ingestion complete ({doc.char_count:,} chars, "
            f"{ingestion.chunk_count} chunk(s), 0% tail truncation). "
            "Decomposing into atomic requirements...",
            0.22,
        )
        seeded = engine.start_from_chunks(
            created_id,
            chunk_result,
            source_uri=f"upload://{upload_name}",
        )
    else:
        _emit_progress(
            progress_callback,
            f"Stage 1 — Ingesting pasted PRD ({len(cleaned_prompt):,} chars)...",
            0.12,
        )
        prompt_sha = hashlib.sha256(cleaned_prompt.encode("utf-8")).hexdigest()
        event_log.append_event(
            created_id,
            EventKind.SOURCE_INGESTED,
            payload={
                "filename": "workbench_prd.txt",
                "source_uri": "ui://prompt",
                "sha256": prompt_sha,
                "parser_name": "ui_prompt",
                "char_count": len(cleaned_prompt),
                "chunk_count": 1,
                "truncation_ratio": 0.0,
                "prompt": cleaned_prompt,
            },
        )
        ingestion = IngestionSummary(
            source_kind="prompt",
            source_name="Pasted PRD",
            char_count=len(cleaned_prompt),
            chunk_count=1,
            truncation_ratio=0.0,
            glossary_terms=0,
        )
        _emit_progress(
            progress_callback,
            f"Stage 1 — Ingestion complete ({len(cleaned_prompt):,} chars). "
            "Decomposing into atomic requirements...",
            0.22,
        )
        seeded = engine.start_from_prompt(
            created_id,
            cleaned_prompt,
            source_uri="ui://prompt",
        )

    _emit_progress(
        progress_callback,
        f"Stage 1 — Decomposition complete ({len(seeded.graph.nodes)} atomic requirement(s)). "
        "Running 5 sequential local critics...",
        0.36,
    )
    turn1_state = engine.run_turn(seeded)
    _emit_progress(
        progress_callback,
        f"Stage 2 — Turn 1 complete ({len(turn1_state.findings)} finding(s), "
        f"{len(turn1_state.pending_questions)} targeted question(s), "
        f"{tracked.metrics.local_calls} local / {tracked.metrics.cloud_calls} cloud calls).",
        1.0,
    )
    return WorkbenchSessionResult(
        session_id=created_id,
        mode=mode,
        sessions_dir=resolved_sessions,
        ingestion=ingestion,
        state=turn1_state,
        metrics=tracked.metrics.model_copy(deep=True),
    )


def submit_workbench_answers(
    state: ElicitationState,
    answers: Sequence[Mapping[str, str]],
    *,
    mode: WorkbenchMode = WorkbenchMode.LOCAL_FIRST,
    sessions_dir: Path = Path(".reqhq_sessions"),
    local_model: str = "qwen3:4b",
    router: TrackedProviderRouter | None = None,
    progress_callback: ProgressCallback | None = None,
) -> tuple[ElicitationState, RouterCallMetrics]:
    """Apply user answers to pending questions and run a delta-only critic turn."""
    resolved_sessions = Path(sessions_dir).resolve()
    tracked = router if router is not None else build_workbench_router(
        mode,
        resolved_sessions,
        local_model=local_model,
    )
    event_log = SessionEventLog(resolved_sessions)
    critic_panel = _build_observable_critic_panel(
        tracked,
        progress_callback,
        start_pct=0.20,
        end_pct=0.90,
    )
    engine = ElicitationEngine(tracked, event_log, critic_panel=critic_panel)

    cleaned: list[dict[str, str]] = []
    for item in answers:
        qid = str(item.get("question_id", "")).strip()
        ans = str(item.get("answer", "")).strip()
        if qid and ans:
            cleaned.append({"question_id": qid, "answer": ans})

    _emit_progress(
        progress_callback,
        f"Applying {len(cleaned)} user answer(s) and running delta-only critic re-check...",
        0.10,
    )
    updated = engine.run_turn(state, answers=cleaned or None)
    _emit_progress(
        progress_callback,
        f"Delta Turn {updated.turn_count} complete ({len(updated.pending_questions)} pending question(s)).",
        1.0,
    )
    return updated, tracked.metrics.model_copy(deep=True)


def synthesize_workbench_bundle(
    state: ElicitationState,
    *,
    mode: WorkbenchMode = WorkbenchMode.LOCAL_FIRST,
    sessions_dir: Path = Path(".reqhq_sessions"),
    out_dir: Path | None = None,
    accept_defaults: bool = True,
    use_live_alloy: bool = True,
    local_model: str = "qwen3:4b",
    router: TrackedProviderRouter | None = None,
    analyzer: AlloyAnalyzer | None = None,
    default_alloy_candidate: Path = DEFAULT_ALLOY_JAR_CANDIDATE,
    progress_callback: ProgressCallback | None = None,
) -> SynthesisResult:
    """Finalize elicitation and run Stages 3-5 (Triage, Alloy 6.2 + Vacuity, Locked PBT)."""
    resolved_sessions = Path(sessions_dir).resolve()
    target_out = (
        Path(out_dir).resolve()
        if out_dir is not None
        else (resolved_sessions / state.session_id / "handoff_bundle").resolve()
    )
    tracked = router if router is not None else build_workbench_router(
        mode,
        resolved_sessions,
        local_model=local_model,
    )
    event_log = SessionEventLog(resolved_sessions)
    engine = ElicitationEngine(tracked, event_log)

    _emit_progress(
        progress_callback,
        "Finalizing elicitation & recording any unconfirmed defaults as ADR-AXXX assumptions...",
        0.10,
    )
    final_state = (
        state
        if state.finalized
        else engine.finalize(state, accept_defaults=accept_defaults)
    )

    _emit_progress(
        progress_callback,
        f"Stage 3 — Running Socio-Technical Triage across {len(final_state.graph.nodes)} requirement(s) & emitting Target ADRs...",
        0.25,
    )
    plan = SocioTechnicalTriager(tracked).triage(
        final_state.graph,
        session_id=final_state.session_id,
    )
    preview_adrs = [
        *build_routing_adrs(final_state.graph, plan),
        *build_assumption_adrs(final_state.assumptions),
    ]
    design_md = emit_design_md(final_state.graph, plan, preview_adrs)

    _emit_progress(
        progress_callback,
        f"Stage 3 complete ({len(preview_adrs)} Target ADR(s)). Stage 4 — Emitting two-layer literate Alloy 6.2 Spec.md...",
        0.45,
    )
    compat_enum = AlloyCompatMode.ALLOY6
    raw_spec_md = AlloySpecEmitter().emit_spec_md(
        final_state.graph,
        triage_plan=plan,
        adrs=preview_adrs,
        compat=compat_enum,
        max_scope=4,
    )

    used_live_alloy = False
    chosen_analyzer: AlloyAnalyzer
    if analyzer is not None:
        chosen_analyzer = analyzer
        used_live_alloy = isinstance(analyzer, HeadlessAlloyRunner)
    elif mode != WorkbenchMode.OFFLINE_MOCK and use_live_alloy:
        alloy_jar = resolve_alloy_jar_path(default_candidate=default_alloy_candidate)
        runner = HeadlessAlloyRunner(jar_path=alloy_jar)
        if runner.is_available():
            chosen_analyzer = runner
            used_live_alloy = True
        else:
            chosen_analyzer = MockAlloyAnalyzer()
    else:
        chosen_analyzer = MockAlloyAnalyzer()

    solver_label = "Live Alloy 6.2 JAR" if used_live_alloy else "MockAlloyAnalyzer"
    _emit_progress(
        progress_callback,
        f"Stage 4 — Running {solver_label} + Vacuity Gate (`run __vacuity_witness_*`)...",
        0.58,
    )
    outcome = AlloyVerificationController(
        tracked,
        chosen_analyzer,
        max_scope=4,
    ).verify_spec(
        raw_spec_md,
        final_state.graph,
        compat=compat_enum,
        event_log=event_log,
        session_id=final_state.session_id,
    )

    _emit_progress(
        progress_callback,
        f"Stage 4 complete (`{outcome.status.value}`, vacuity_checked={outcome.vacuity_checked}). "
        "Stage 5 — Generating Pydantic v2 guards & Hypothesis PBT contracts...",
        0.76,
    )
    pbt_router = None if mode == WorkbenchMode.OFFLINE_MOCK else tracked
    pbt_doc = PBTSpecEmitter(router=pbt_router).emit_contract(
        final_state.graph,
        session_id=final_state.session_id,
        spec_markdown=outcome.spec_markdown,
        adrs=preview_adrs,
        design_markdown=design_md,
    )

    _emit_progress(
        progress_callback,
        "Stage 5 — Writing Handoff Bundle & verifying `pbt_lock.sha256` cryptographic lock...",
        0.92,
    )
    manifest = build_handoff_bundle(
        target_out,
        session_id=final_state.session_id,
        graph=final_state.graph,
        plan=plan,
        spec_markdown=outcome.spec_markdown,
        pbt_doc=pbt_doc,
        assumptions=final_state.assumptions,
        alloy_refs=outcome.req_to_alloy_refs,
    )
    verify_contract_lock(manifest.out_dir, lock_filename=manifest.lock_file.name)
    _emit_progress(
        progress_callback,
        f"Stages 3–5 complete! Verified bundle sealed at `{manifest.out_dir.name}`.",
        1.0,
    )

    triage_counts: dict[str, int] = {}
    for item in plan.items:
        key = item.track.value
        triage_counts[key] = triage_counts.get(key, 0) + 1

    return SynthesisResult(
        session_id=final_state.session_id,
        out_dir=manifest.out_dir,
        used_live_alloy=used_live_alloy,
        alloy_status=outcome.status.value,
        vacuity_checked=outcome.vacuity_checked,
        alloy_repair_attempts=outcome.repair_attempts,
        lock_verified=True,
        triage_counts=triage_counts,
        adr_files=list(manifest.adr_files),
        guardrail_files=list(manifest.guardrail_files),
        pbt_test_files=list(manifest.pbt_test_files),
        spec_md=manifest.spec_md,
        design_md=manifest.design_md,
        process_training_md=manifest.process_training_md,
        pbt_spec_yaml=manifest.pbt_spec_yaml,
        traceability_matrix_json=manifest.traceability_matrix_json,
        lock_file=manifest.lock_file,
        instructions_md=manifest.instructions_md,
        metrics=tracked.metrics.model_copy(deep=True),
    )


def package_bundle_zip_bytes(bundle_dir: Path) -> bytes:
    """Package all files in a handoff bundle directory into an in-memory ZIP archive."""
    resolved = Path(bundle_dir).resolve()
    if not resolved.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {resolved}")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(p for p in resolved.rglob("*") if p.is_file()):
            arcname = file_path.relative_to(resolved).as_posix()
            zf.write(file_path, arcname=arcname)
    return buffer.getvalue()


def list_saved_sessions(sessions_dir: Path = Path(".reqhq_sessions")) -> list[str]:
    """Return sorted session IDs that have a persisted elicitation_state.json."""
    resolved = Path(sessions_dir).resolve()
    if not resolved.is_dir():
        return []
    found = [
        child.name
        for child in resolved.iterdir()
        if child.is_dir() and (child / "elicitation_state.json").is_file()
    ]
    return sorted(found, reverse=True)


def load_saved_session(
    session_id: str,
    sessions_dir: Path = Path(".reqhq_sessions"),
) -> ElicitationState:
    """Load and strictly validate a saved ElicitationState for resuming in the UI."""
    resolved = Path(sessions_dir).resolve()
    state_path = resolved / session_id / "elicitation_state.json"
    if not state_path.is_file():
        raise FileNotFoundError(f"Saved session '{session_id}' not found at {state_path}")
    return ElicitationState.model_validate_json(state_path.read_text(encoding="utf-8"))


def count_open_findings(state: ElicitationState) -> dict[str, int]:
    """Return counts of unresolved findings grouped by severity for UI badges."""
    counts = {
        FindingSeverity.BLOCKER.value: 0,
        FindingSeverity.MAJOR.value: 0,
        FindingSeverity.MINOR.value: 0,
    }
    for finding in state.findings:
        if not finding.resolved:
            counts[finding.severity.value] += 1
    return counts
