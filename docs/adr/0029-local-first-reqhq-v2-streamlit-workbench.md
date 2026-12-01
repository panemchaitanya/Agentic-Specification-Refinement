# 0029. Local-First ReqHQ v2 Streamlit Workbench

- **Date:** 2026-12-01
- **Status:** Accepted
- **PR / Branch:** `feat/v2-streamlit-ui`
- **Supersedes:** None

## Context

The hosted and legacy Streamlit app (app.py) is wired strictly to v1 src/specpipe/ (Gemini/Mock) and frozen per ADR-0002. Team members and evaluators need an interactive browser UI that exercises the local-first reqhq v2 pipeline (Ollama qwen3:4b primary, encrypted DPAPI/Fernet vault failover, 5-critic delta Q&A, socio-technical triage, Alloy 6.2 + Vacuity Gate, and tamper-locked PBT export) without modifying app.py or src/specpipe/.

## Decision

Add a decoupled zero-Streamlit orchestration module src/reqhq/ui/v2_workbench.py (WorkbenchMode, TrackedProviderRouter, RuntimeStatus, inspect_runtime_status, build_workbench_router, start_workbench_session, submit_workbench_answers, synthesize_workbench_bundle, package_bundle_zip_bytes) paired with a thin Streamlit UI entry point reqhq_app.py at the repository root. Default to Local-First (Ollama primary + in-memory EncryptedCredentialVault cloud failover), provide Strict-Local (0 cloud calls) and Offline Demo (MockProvider + MockAlloyAnalyzer) toggles, auto-detect live Alloy 6.2 JAR with transparent mock fallback, and verify via 100% unit + Hypothesis PBT coverage and Streamlit AppTest 3-screen regression tests.

## Consequences

Legacy app.py and src/specpipe/ remain 100% untouched; live local-first v2 demos require zero plaintext secrets files on disk; src/reqhq/ui maintains 100.00% line coverage.
