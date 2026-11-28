# 0028. Fair B3 Scoring, Fail-Closed Cloud-Only Ablations, Fallback Accounting and Generic-Keyword Filtering

- **Date:** 2026-11-29
- **Status:** Proposed
- **PR / Branch:** `Anjali`
- **Supersedes:** None

## Context

Running the Proposal B3 and leave-one-critic-out ablations (ADR-0024) live on 29 Nov 2026 showed five problems: (1) `b3_no_human` was scored only from oracle answers, so with zero questions its recall was 0 by construction; (2) `eval ablate --mode live` required Java/Alloy although ablations never call Alloy, and there was no way to run them without Ollama; (3) when a model call failed, `BaseCritic.evaluate()` silently used its deterministic fallback, so live records could contain heuristic findings with no trace (this happened when the Gemini free tier hit its 500 requests/day limit); (4) `_extract_keywords()` picked generic words (`product` for 194 and `system` for 120 of 525 dev gold requirements), so one generic word in a question revealed a gap; (5) a null-control check (`reqhq.evaluation.matcher_control`) showed that another project's requirement text recovered 73% of hidden gaps.

## Decision

1. Score B3 with `score_no_human_autofill()` (`src/reqhq/evaluation/ablations.py`): every non-empty `recommended_default` is auto-added and matched against the stripped gaps with the oracle's own rule; `questions_asked` stays 0.
2. `eval ablate --mode live` runs only the Ollama/credential preflight (no Alloy). New `--cloud-only` uses a `PacedProvider` (`src/reqhq/llm/paced.py`) around Gemini as the only model, with `--min-interval` pacing; with `abort_on_failure=True` it raises `CloudRunAbortedError` (not a `ProviderError`) on daily quota or exhausted retries, so the run stops instead of falling back, and `cloud_only_run_meta.json` records model, call counts and abort reason.
3. `BaseCritic.evaluate()` sets `last_batches` / `last_fallback_batches`; `AblationItemRecord` stores `critic_batches` / `fallback_batches` and `AblationArmSummary` `total_fallback_batches`. Only records with `fallback_batches == 0` are model results.
4. `_extract_keywords()` skips oracle stopwords and `_GENERIC_KEYWORDS`.
5. Keep `matcher_control` as a regression check (unrelated recall must stay below 0.5). The 2-shared-word rule in `_clause_matches_question()` is left unchanged pending a team decision (see `docs/eval_validity_notes.md`).

## Consequences

- Positive: B3 now measures what the critics recover on their own; ablate runs no longer need Java; cloud-only runs cannot mix heuristic output into live results; every ablation record shows its fallback share.
- Positive: unrelated-text recall in the null control dropped from 0.734 to 0.455.
- Negative: recall numbers from earlier runs that used the old keywords (Layer 1 `eval_live_v2`, ADR-0024 Stage A/B) are not comparable with new runs and are likely inflated, most for PROMISE projects.
- Open: the oracle still credits unrelated text (0.455); the Layer 1 single-pass baseline is fixed at 1 / number of gaps by construction and Layer 1 does not call the five critics. These need a team decision before H1 is quoted again.
- Obligation: rerun Layer 1 and the ablations after the matcher decision; keep 100% coverage on the changed modules.
