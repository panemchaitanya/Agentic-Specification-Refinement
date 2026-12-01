# Agentic Specification Refinement (Team ReqHQ)

Autonomous Software Engineering (CS6.403, IIIT-H, Monsoon 2026) course project.

**Team:** Panem Chaitanya Pavan Kumar (2025204023), Anjali Yadav (2025204015), Anshul Agrawal (2025901015)

Turns a rough product description (PRD) into a complete, trace-linked
specification. An orchestrator drafts functional requirements; three
specialist critics (Security, Architecture, Performance) flag missing or
vague non-functional requirements; a gap-and-conflict check asks the user
only the questions it cannot settle; the final spec shows where every line
came from: a PRD sentence, a critic, or a human answer.

## ReqHQ v2 (current work)

v2 lives in the `src/reqhq/` package (CLI `python -m reqhq.cli`, local-first
Streamlit Workbench `reqhq_app.py`) next to the v1
mid-submission app (`src/specpipe/`, `app.py`). The v1 engine is unchanged; the v1 app
UI has since gained PRD file upload, answer-before-evidence flow, an open-items
panel for unanswered escalations, a requirement source filter, JSON / Markdown
/ traceability-CSV / self-contained HTML downloads named after the spec, and session resume: upload a
downloaded `.spec.json` to reopen its result screen without re-running the
pipeline. v2 adds
document ingestion, a five-critic elicitation loop with delta convergence, socio-technical
triage, Alloy 6 specs with a vacuity check, property-based-test export with a tamper
lock, a local-first Streamlit Workbench (`reqhq_app.py`, backed by `src/reqhq/ui/v2_workbench.py`),
and a four-layer evaluation harness. Design decisions are in `docs/adr/`.

### Quick start (verified on Linux, Python 3.12)

```bash
python -m venv .venv && . .venv/bin/activate      # Python >= 3.11 required
pip install -e . pytest hypothesis streamlit
python -m reqhq.cli doctor                       # hardware tier, Ollama, vault, Java, Alloy
python -m streamlit run reqhq_app.py             # launch the local-first v2 Streamlit Workbench (Ollama first)
python -m reqhq.cli app                          # launch the legacy v1 Streamlit app (app.py, Gemini/Mock)
python -m reqhq.cli --help                       # init, elicit, finalize, export, handoff, eval, ...
```

On Windows use `.venv\Scripts\python.exe` in place of `python`.

### Tests

```bash
pytest tests                                     # legacy v1 + v2 suites
```

Two tests skip by design: the live Ollama test (needs a local server with `qwen3:4b`)
and the Windows DPAPI round-trip (needs win32). The live Alloy test needs Java 21 and the
Alloy 6.2 jar; set `REQHQ_ALLOY_JAR_PATH` to the jar. With both in place, a Linux run
on 28 Nov 2026 gave 496 passed, 2 skipped. The merged `Chaitanya` branch (30 Nov 2026,
Linux, Java 21, Alloy 6.2) collects 607 tests: 605 passed, 2 skipped, 0 failed. On Windows 11 (Python 3.14, Java 21, Alloy 6.2
jar, Ollama with `qwen3:4b` running) the full suite gave 561 passed, 0 skipped on
29 Nov 2026 (11-18 min depending on load):

```bash
REQHQ_ALLOY_JAR_PATH="C:/tools/alloy/org.alloytools.alloy.dist.jar" \
  .venv/Scripts/python.exe -m pytest tests -q \
  -W error::hypothesis.errors.HypothesisWarning -W error::pytest.PytestUnknownMarkWarning
```

### Offline evaluation dry run (mock mode, no keys or network)

```bash
python -m reqhq.cli eval run --layers 1,2,3,4 --out artifacts/dry --mode mock --replicates 2 --seed 42
python -m reqhq.cli eval analyze --in artifacts/dry --out artifacts/dry/analysis
python -m reqhq.cli eval report --in artifacts/dry/analysis --out artifacts/dry/report --format both
python -m reqhq.cli eval package --in artifacts/dry --out artifacts/dry_bundle
python -m reqhq.cli eval verify-bundle artifacts/dry_bundle/artifacts_manifest.json
```

Mock runs are quarantined as `DRY_RUN_UNSCORED`. They check the plumbing only and are
not evidence for any hypothesis. Full live-run instructions are in `REPRODUCIBILITY.md`.

### Ablations: B3 (no human) and leave-one-critic-out

```bash
python -m reqhq.cli eval ablate --out artifacts/ablate --mode mock                  # offline check
python -m reqhq.cli eval ablate --out artifacts/ablate --mode live --strict-local   # Ollama only
python -m reqhq.cli eval ablate --out artifacts/ablate --mode live --cloud-only     # Gemini only, no Ollama
```

- Live ablations need Ollama (or `--cloud-only`) but not Java/Alloy.
- `--cloud-only` paces Gemini calls (`--min-interval`, default 4 s for the 15 RPM free
  tier) and stops on a daily-quota error instead of falling back to heuristics. The free
  tier allows 500 requests/day for `gemini-3.1-flash-lite`; a full run is about 400.
  Rerun the same command to resume. `cloud_only_run_meta.json` records the model and call
  counts.
- Every record has `critic_batches` and `fallback_batches`. A batch that fell back used
  the deterministic heuristic, not the model, so only records with `fallback_batches == 0`
  are model results.
- B3 is scored from the critics' `recommended_default` texts (no questions asked); see
  `REPRODUCIBILITY.md` section 3.5.

### Checking the oracle matcher

```bash
python -c "from reqhq.evaluation.matcher_control import main; print(main())"
```

Scores each project's hidden gaps against another project's requirements. Unrelated text
should recover close to 0% of gaps; it currently recovers about 46%. Details and options
in `docs/eval_validity_notes.md`.

### What is and is not verified here

- `docs/eval_validity_notes.md` (29 Nov 2026) lists issues that inflate the Layer 1 / H1
  recall numbers: the oracle matcher credits unrelated text, the single-pass baseline is
  fixed at 1 / number of gaps by construction, and Layer 1 does not call the five critics.
  Read it before quoting H1.
- The raw outputs of the reported live run (`eval_manifest.json`, `layer1-4.jsonl`,
  `analysis_summary.json`, `FINAL_REPORT.md`) were not found in the repository, its
  history or its release assets. The report's headline numbers cannot be re-derived
  from committed files yet.
- The elicitation study used a deterministic simulator, not human participants. Sample
  sizes are small (3 documents, 16 projects, 12 coding trials per condition).
- The two `FREEZE.json` hashes in the report are the CRLF-checkout form of the committed
  files; see `docs/final_report/FREEZE_HASH_NOTE.md`.

---

# v1 mid-submission snapshot

## Status (v1, 6 Nov 2026)

Mid-submission snapshot (6 Nov 2026). What exists and is measured today:

- **Pipeline (Stage 1):** the full PRD-to-spec loop works end to end.
  Critics are currently one LLM with narrow role prompts (baseline B2 in
  the proposal). Without a `GEMINI_API_KEY` the app runs in a
  deterministic demo mode used for development and tests; demo-mode
  output is not model-quality and is never used for evaluation.
- **UI:** guided web wizard (paste or upload a PRD -> answer the escalated
  questions -> traced spec with an open-items panel, a source filter, and
  JSON / Markdown / CSV downloads) served by the Streamlit app, plus the
  hosted demo below.
- **Datasets (Stage 2):** PROMISE NFR and PURE are frozen under
  `data/frozen/` with manifest, provenance and license documentation
  (`docs/datasets.md`). Dev/test discipline: test stays untouched until
  the Stage 4 evaluation.
- **Ground truth (in progress):** 61 dev documents carry LLM-suggested
  requirement labels (free-tier model, status "LLM-SUGGESTED -
  unverified, not gold"; the evaluation loader rejects them fail-closed).
  A human verification pass is underway with fixed guidelines
  (`training/ANNOTATION_GUIDELINES.md`, `training/verify_suggestions.py`,
  `docs/verification_assignment.md`); verified documents are promoted to
  FROZEN gold by `training/merge_verdicts.py` (fail-closed: unresolved skips, ties
  or contested edits make a document ineligible for scoring, never a
  partial-gold PRF), with anchored accept/reject agreement (Cohen's kappa)
  on a shared subsample. Until then, no gold
  claims are made.
- **Training pilot (Stage 3, feasibility only):** NFR classification
  subtask on the frozen PROMISE dev split, dev-internal stratified holdout
  (`training/train_nfr_classifier.py`, `training/pilot_results.json`).
  Measured so far: TF-IDF + logistic regression accuracy 0.744 / macro-F1
  0.679; DistilBERT CPU pilot accuracy 0.779 / macro-F1 0.504; DistilBERT
  GPU sweep (Colab T4, 3 configs): best config 6 epochs / batch 16 /
  lr 5e-5 -> accuracy 0.826 / macro-F1 0.782 in 21 s of training,
  peak CUDA 1.5 GB (weakest config 0.523 / 0.235 - lr/batch sensitive,
  recorded honestly). These are pilot-label numbers: they measure
  feasibility and the honest floor a trained model must beat, not
  hypothesis evidence for H1-H3.

  **Preserved checkpoint:** an unseeded retrain feasibility checkpoint
  of the best config (model + tokenizer + label order, 247 MB zip in six
  parts) is kept outside git on Drive (`ASE-weights/`), byte-verified;
  see `training/WEIGHTS_CHECKPOINT.md` for links, assembly, hashes and
  run identity. The original preservation run (accuracy 0.8605 /
  macro-F1 0.7571, recorded as run 8 in `training/pilot_results.json`)
  lost its checkpoint when the Colab VM was recycled; the preserved
  bytes are a retrain of the same config whose own observed macro-F1 was
  0.6489 - training is unseeded, so quality varies run to run and the
  recorded sweep/preservation numbers are NOT achieved-by-claim for the
  preserved checkpoint.
- **Evaluation harness:** frozen-split runner with pre-registered H1-H3
  (`docs/evaluation.md`, decisions D1-D4), gold fail-closed loading
  (`eval/gold.py`), and run logs under `eval/runs/`. Status 2026-11-06:
  the first verdicts from both annotators arrived on 2026-11-06 and 3
  documents are now FROZEN (anchored, single annotator each: pure-0000
  cctns, pure-0000 gamma_j, pure-1999 dii), so `run_dev_eval.py
  --dry-run` reports 3 eligible / 58 excluded (fail-closed) pending
  the remaining verdicts and adjudication; no frozen evaluation
  result is claimed yet.
  Pre-freeze generation ran on 2026-11-06 against the free-tier Gemini
  model: 43 of 61 dev documents have complete B1+B2+B3 triplets
  (per-document logs `eval/runs/*-pure-dev-pregen-20261106-*.jsonl`,
  manifest `eval/runs/PREGEN-20261106-manifest.json`, driver
  `eval/pregen_driver.py`). The run stopped on the free-tier daily
  request quota (500 requests/day, retry-after ~15h) with 18 documents
  not generated. These logs are generation-only and UNSCORED until gold
  is FROZEN; the comparable subset is the 43 complete triplets, and if
  the verdict pass does not land before the mid-submission the honest
  state is generation-only, unscored.

**Final report (ACM format):** [docs/ReqHQ_Final_Report.pdf](docs/ReqHQ_Final_Report.pdf)

**Hosted demo:** https://reqhq.onrender.com
runs the app with a free-tier Gemini key set as a Render environment variable (no key in the repository). Without a key the app falls back to the labelled demo mode, and a model error offers a retry or demo mode.
It is a free instance: it sleeps after ~15 minutes idle and takes about a
minute to wake. Demo output shows the flow, not refinement quality.

## Known quality gaps (carried, not solved)

These are evaluation targets for Stages 2-4, not claims of quality:

- Classifier training is unseeded: the same config measured macro-F1
  0.782 / 0.7571 / 0.6489 on three runs of the same frozen dev holdout.
  Deterministic seeded training and a reproducibility check are open
  work (`training/WEIGHTS_CHECKPOINT.md` records the runs and the
  preserved checkpoint's identity honestly).

- Gold coverage is scope-bounded: the LLM pre-labeler saw at most the
  first 120,000 chars per document (18 of 61 dev documents are longer),
  and human review pages that same range. Dev-split scoring runs
  therefore bound pipeline input to the same prefix ("bounded dev
  evaluation", docs/evaluation.md section 6). Documents over 120k chars
  carry prefix-only gold; no full-document recall is claimed anywhere.

- FR/NFR typing of PRD statements is a keyword heuristic
  (`orchestrator.classify_statement`): explicit quality wording ("fast",
  "secure", ...) becomes an NFR category, everything else stays FR. The
  heuristic is unvalidated - the Stage 2 extraction guidelines and
  matching rubric own the real FR/NFR boundary.
- A `vague` critic finding still turns the critic's suggested fix into a
  final NFR without asking the user (the proposal's escalation rule).
  These lines are now marked in output: `user_confirmed: false` in the
  downloaded spec and counted as `user_unconfirmed` in the trace report.
  Marking is visibility, not approval; H1/H3 measurement must count
  these separately from user-answered lines.
- "0 untraced lines" means trace coverage only (every line names a
  source). It says nothing about whether the lines are correct,
  complete, or well-typed - that is what the frozen-split evaluation
  (H1-H3) is for.

## Post-mid-submission backlog

Explicit, owned follow-ups after the mid-submission checkpoint:

1. **H2 treatment arm (SLM critic).** Fine-tune `google/flan-t5-base` on the frozen TRAIN split to paraphrase suggestions (LoRA/QLoRA if memory demands), then integrate as a third critic (`critics.slm_flan`) behind the `ASE_SLM_MODEL` flag. Defaults stay on B2 critics. This is the H2 treatment arm; it is not yet in the critic comparison.
2. **DistilBERT tagger integration.** The trained kind-classifier (best config 6ep/b16/lr5e-5, dev-holdout accuracy 0.826 / macro-F1 0.782; weights preserved outside git via the train script's `--save-dir`) is currently tag-only (`--tag` in `training/llm_prelabel.py`). Integration: surface `kind` labels in the UI and use them to route statements to kind-specific critics. Pipeline code was pinned for mid-submission reproducibility, so this lands after the checkpoint.
3. **Full H1-H3 comparison on TEST.** With frozen gold complete and both arms validated, run the locked TEST split once under `docs/evaluation.md` and fill the verdict table.
4. **Gold adjudication completion.** Merge annotator verdicts into FROZEN gold
   (`training/merge_verdicts.py`, fail-closed R5), then run the bounded
   dev evaluation (`eval/run_dev_eval.py` - eligible documents only,
   120k-char prefix scope, exclusions reported) and the rubric matching
   step before any PRF numbers are quoted.

## Run

```bash
pip install -r requirements.txt
export GEMINI_API_KEY=...        # optional; omit for demo mode
export GEMINI_MODEL=gemini-3.1-flash-lite   # optional override
streamlit run app.py        # or: python -m reqhq.cli app
```

### Using the app

The app is a three-step wizard:

1. **Describe** - paste a PRD (or load a bundled sample) and analyse it.
2. **Review & answer** - inspect the draft FRs with their PRD traces and
   the critic findings (each finding shows the PRD sentence that caused
   it and why it matters). Only unresolved gaps become questions;
   unanswered questions enter the spec as open items.
3. **Specification** - the final trace-linked spec, grouped into FRs and
   NFR categories, downloadable as JSON or Markdown.

Without a GEMINI_API_KEY the app runs the labelled demo mode used for
development and tests.

## Test

```bash
python -m pytest tests/
```

## Architecture

```
app.py                  Legacy v1 Streamlit UI: Input -> Questions -> Result (src/specpipe/)
reqhq_app.py            Local-first v2 Streamlit Workbench: Ingestion -> 5 Critics -> Alloy 6.2 + Locked PBT
src/reqhq/ui/
  v2_workbench.py       Zero-Streamlit v2 UI backend (Ollama first, encrypted vault, Alloy 6.2, ZIP export)
src/specpipe/
  schemas.py            FR/NFR, Finding, Question, Spec contracts + trace kinds
  llm.py                Gemini REST client + deterministic MockLLM
  orchestrator.py       drafts FRs, each traced to a verbatim PRD sentence
  critics.py            security / architecture / performance reviewers
  gapcheck.py           dedupe, escalation rule, targeted questions (cap 5)
  pipeline.py           analyze() + finalize(): deterministic trace-linked composition
data/sample_prds/       demo inputs
eval/                   evaluation harness: baselines B1-B4, oracle, scoring, run logs
docs/evaluation.md      fixed evaluation protocol (readouts, rubric, data discipline)
docs/datasets.md        dataset qualification: licenses, label gap, open checks
docs/compute.md         training feasibility: verified free compute options
tests/                  offline unit tests (MockLLM)
```

Escalation rule (from the submitted proposal): the human is asked only
when a critic reports missing business context (`missing_context`) or two
critics disagree (`conflict`). Vague wording the critic can fix itself
(`vague`) becomes an NFR directly, traced to that critic.

## Pre-registered hypotheses (verbatim from the submitted proposal)

- H1. The full pipeline (without human input) has higher NFR recall than
  a single LLM given the same PRD, with precision dropping by no more
  than 0.03.
- H2. SLM critics come within 0.05 NFR F1 of LLM critics in the same
  roles, at much lower token cost and latency.
- H3. Targeted questioning reaches at least 95% of the completeness of
  asking the human to review everything, using at least 50% fewer
  questions.

No evaluation results are claimed yet. The evaluation harness exists
and is smoke-tested on synthetic inputs only (plumbing, not evidence);
frozen splits, gold extraction and real runs are pending.

## Deploy

Any host that can run `streamlit run app.py` works. The app reads `GEMINI_API_KEY` from the environment or from `.streamlit/secrets.toml`; without it, it runs in the labelled demo mode.

- Generic container/VM (e.g. Render): build `pip install -r requirements.txt`, start `streamlit run app.py --server.port=$PORT --server.address=0.0.0.0`.
- Hosted instance notes: the service deploys MANUALLY (auto-deploy is off)
  so the demo stays stable during testing windows. Every deploy restarts
  the service and resets all active sessions (in-progress analyses are
  lost); the free instance also sleeps after ~15 minutes idle and takes
  about a minute to wake. Both are known hosting limitations, not app
  bugs.
- Streamlit Community Cloud: main file path `app.py`, set `GEMINI_API_KEY` in the app's Secrets.
