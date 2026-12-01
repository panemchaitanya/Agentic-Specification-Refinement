# Agentic Specification Refinement (`reqhq` v2): Local-First Multi-Critic Elicitation, Formal Alloy 6.2 Verification, and Tamper-Locked Guardrails

**Team ReqHQ (`req-hq`)** — CS6.403 Autonomous Software Engineering, IIIT Hyderabad (Monsoon 2026)  
**Authors:** Panem Chaitanya Pavan Kumar (`2025204023`), Anjali Yadav (`2025204015`), Anshul Agrawal (`2025901015`)  
**Repository:** [https://github.com/panemchaitanya/Agentic-Specification-Refinement](https://github.com/panemchaitanya/Agentic-Specification-Refinement) (`docs/final-report-and-presentation`, base commit `b3dcec2`)  
**Verified Live Study:** `eval_live_v6_full` (`137` live records, `0` failures) + `eval_live_v6_ablate` (`98` live ablation records) + `eval_cleaner_trial` (`15`-doc pre-LLM ingestion trial)  
**Verdict Status:** `VERIFIED_LIVE` (Fail-Closed Mock Quarantine Passed; Strictly Dev-Split Only — Held-Out Test Splits Untouched)

---

## 1. Executive Summary & Plain-English Guide

### 1.1 The Core Problem & What `reqhq` v2 Solves
When product managers or domain experts write a Product Requirement Document (PRD) in plain English, they naturally leave out engineering edge cases, skip numeric performance or security targets (writing *"must be fast and secure"* instead of *"p95 latency <= 500 ms with RBAC"*), hide subtle contradictions across pages, and treat human workflow problems (like finance sign-offs or staff training) as if code alone could solve them.

If you paste that raw PRD into a single Large Language Model (LLM) and ask it to *"write the specification"* or *"build the code,"* it fails in the opposite way: instead of pausing to ask clarifying questions, it confidently guesses the missing rules, writes code for its wrong guesses, and even writes unit tests that pass its own wrong code.

**ReqHQ v2 (`reqhq`)** fixes this upstream gap **before a single line of target code is written**, running primarily on an ordinary consumer laptop (Windows 11, integrated `2.0 GB` VRAM GPU, `13.35 GB` RAM) rather than expensive cloud servers. It combines:
1. **Deterministic Pre-LLM Document Cleaning & Semantic Chunking** (cutting document noise nearly in half before any AI model runs),
2. **Five Sequential Local Specialist Critics** running on a small on-device language model (`qwen3:4b`) that ask a human only a compact batch of high-value clarifying questions,
3. **Socio-Technical Triage** that separates requirements into **Software**, **Process** (human SOPs), **Training** (staff onboarding), or **Hybrid** tracks with formal Architecture Decision Records (ADRs),
4. **Formal Mathematical Checking in Alloy 6.2** backed by an anti-vacuity sanity check (**Vacuity Gate**), and
5. **Cryptographically Sealed Python Guardrails & Randomized Edge-Case Tests** that prevent downstream coding agents from weakening failing checks.

### 1.2 Plain-English Glossary of Technical Terms Used in This Report
To make this report accessible to both non-specialists and systems architects, every specialized term is defined plainly here:

| Technical Term | Plain-English Explanation |
| :--- | :--- |
| **Pydantic v2 (`extra="forbid"`)** | Think of Pydantic as a **strict digital form checker** for AI outputs and Python function inputs. Turning on `extra="forbid"` works like a bank form that rejects both missing required boxes *and* extra scribbled notes in the margins—so an AI model cannot silently drop a required field or hallucinate unexpected JSON keys. |
| **Vacuity Gate (`run __vacuity_witness_*`)** | A **sanity check against "empty-world" logic bugs**. In mathematical logic, if two rules contradict each other (e.g., *"refunds must be under \$100"* AND *"refunds must be over \$500"*), zero valid refunds can exist. Because no valid scenario exists, a solver checking *"can any bad refund happen?"* happily reports *"No counterexample found — PASS!"* Our Vacuity Gate stops that trap by forcing Alloy 6.2 to first prove at least one concrete valid scenario exists (`SAT`) before trusting any safety check (`UNSAT`). |
| **Constrained Decoding (`"think": False`, JSON Schema)** | Steering the local AI model token-by-token so it can only emit valid structured JSON matching our form, and disabling hidden internal scratchpad thoughts (`"think": False`) so small reasoning models (`qwen3:4b`) do not waste their entire output budget thinking silently and returning an empty string. |
| **Property-Based Testing (Hypothesis PBT)** | Instead of testing code on 2–3 hand-picked examples, **Hypothesis** automatically generates **200+ randomized, adversarial inputs** (zero, negative numbers, exact boundary limits, unusual strings) to try to break each business rule. |
| **Tamper Lock (`pbt_lock.sha256`)** | A cryptographic SHA-256 fingerprint file sealing our generated contract and Hypothesis test files. Before grading a coding agent, `reqhq` recomputes every file's fingerprint and immediately fails (`ContractTamperError`) if even **1 byte** of a test was weakened or altered. |
| **AST Mutation Testing (`ASTMutantEngine`)** | **"Testing the tests."** Our Windows-native engine automatically injects tiny single-site bugs into the Python code's syntax tree (e.g., flipping `<` to `<=`, `+` to `-`, or `and` to `or`) and measures what percentage of those injected bugs the test suite catches ("kills"). |
| **Local-First `TIER_0` Routing** | Running routine AI steps privately and for free on a consumer laptop (`TIER_0` = `<= 4 GB` VRAM, running Ollama `qwen3:4b`), and only escalating to free-tier cloud models (Google Gemini / Groq) after stripping personal data (PII) when local retries exhaust or two critics disagree. |
| **Mock Quarantine (`VERIFIED_LIVE` vs. `DRY_RUN_UNSCORED`)** | A strict scientific honesty lock: offline fake/mock dry-runs used for fast CI testing are automatically stamped `DRY_RUN_UNSCORED` and rejected fail-closed by `--strict-live` so synthetic numbers can never masquerade as live experimental evidence. |

### 1.3 Headline `VERIFIED_LIVE` Results (`eval_live_v6_full` + `eval_live_v6_ablate` + `eval_cleaner_trial`)

All numbers below come verbatim from our single audited large-scale live study (`docs/final_report/EVIDENCE_LEDGER.json`, strictly dev-split only, `seed=42`, `replicates=2`, `0` failure events across all `137` live records):

| Evaluation Pillar | Verified Live Result | Statistical Proof & Operational Footprint |
| :--- | :--- | :--- |
| **L1 Iterative Gap Elicitation (`n=14` dev projects)** | **`67.06%`** gap recall vs. `12.68%` single-pass (`+54.38 pp`); **`15.93`** questions vs. `37.50` exhaustive (**`-57.52%`**) | Exact Wilcoxon recall **`p = 0.00122`** (95% CI `[0.351, 0.720]`); questions **`p = 0.00415`** (CI `[-35.71, -9.50]`); **`0` cloud calls** (`100%` local Ollama) |
| **L2 Formal Alloy 6.2 & Socio-Tech Triage (`n=48` cases)** | **`100.0%`** routing accuracy (`κ = 1.00`); live Alloy 6.2 caught **`48/48`** contradictions vs. **`24/48`** LLM-only (`0/24` on concise one-liners) | Exact McNemar **`p = 1.19e-7`** (`b=24, c=0`); ADR rubric **`1.000`** vs. `0.250` software-only (Wilcoxon **`p = 4.44e-12`**); **`0` Alloy errors** |
| **L3 Downstream Coding (`n=72` trials / `12` tasks)** | **Cond C (`reqhq_full_bundle`):** **`24/24` (`100%`)** unseen Hidden Pass@1, **`0/24`** repair stalls, **`0.6751`** mutation score, **`24/24`** Alloy+lock verified, **#1 Pareto quality (`0.8917`)** | Cond C > Cond A Pass@1 (`24/24` vs. `0/24`, **`p = 1.19e-7`**); Cond B tied `24/24` Pass@1 with `8/24` stalled trials & `0.6295` mutation → **H4 formally `REFUTED`** (see Section 6.2) |
| **L4 Local-First Efficiency & Laptop Footprint** | **`0.0000`** F1 drop (`0.2196` vs. `0.2196`); **`-93.19%`** cloud requests (`81/1,190`); **`-83.01%`** cloud tokens (`164,522/968,208`) | `84.30%` local-only steps (`451/535`); **`75.6 MB`** (`75.645 MB`) peak Python RAM; **`1.33 GB`** (`1,331.2 MB`) peak VRAM |
| **Live Proposal B3 & Critic Ablations (`n=98` records)** | `full_5_critics` **`94.29%`** recall (`11/14` projects at `100%`); the `b3_no_human` arm was mis-scored **`0.00%`** by construction in this run (it never posed its questions to the oracle; fixed in `6d7bd09`, rescored live seed-42 run: **`90.75%`** vs. full arm `83.62%`) | `100%` local Ollama (`0` cloud calls); removing `LogicalConsistencyCritic` caused the largest unique drop (**`-2.74 pp`**) |
| **Pre-LLM Cleaner v2 & Semantic Chunking (`n=15` SRS)** | `1,649,072` raw → `924,219` cleaned (`-43.96%`) → **`824,945`** LLM-routed chars (**`-49.98%`** combined) | `89` zero-LLM skipped chunks (`105,287` chars); `355` chunks `<= 3,400` chars (`0%` clipped); **`0` normative lines removed** |
| **Software Engineering & Governance Gate** | **`14,334`** Python statements across `99` modules (both reproduce exactly); **`100.00%`** line coverage as measured on the team's Windows 11 machine (independent Linux re-measurement: `99.80%`, the `29` missed lines all Windows-only code paths); **`605`** passing tests, `2` skipped, `0` failed (`607` collected on the merged submission branch, Linux + Java 21 + Alloy 6.2) | **`28`** Nygard ADRs (`25` active, `3` archived); the `2` skips are the Windows-DPAPI-only vault test and the live-Ollama system test; `16/16` bundle SHA-256 hashes verified |

### 1.4 Master Hypothesis Verdict Table (Registered Report v1 H1–H3 & Final v2 H1–H4)

| Hypothesis | Plain-English Claim | Final `VERIFIED_LIVE` Verdict (`eval_live_v6_full` + `eval_live_v6_ablate`) | Key Quantitative Evidence & Honest Caveats |
| :--- | :--- | :---: | :--- |
| **v1 H1** *(Registered)* | Zero-human multi-critic pipeline (`B3`) beats a single LLM (`B1`) on NFR recall with precision drop `<= 0.03` | **REFUTED / NEGATIVE** | The v1 bounded-dev pilot (`B3` R=`0.1857` / P=`0.1690` vs. `B1` R=`0.4886` / P=`0.6884`) carries this verdict: human input is essential. The live v2 `b3_no_human` `0.00%` originally cited here was a scoring artifact (that arm never posed questions to the oracle; fixed in `6d7bd09`). Rescored live seed-42 ablations show `b3_no_human` at `90.75%` vs. the full 5-critic arm's `83.62%` (`eval/runs/v2_ablate_local_strict_s42/ablation_summary.json`), so the v2 B3 arm no longer evidences this verdict. |
| **v1 H2** *(Registered)* | Small local critic models match cloud LLM critics within `0.05` F1 at far lower cost & latency | **EVOLVED → v2 H2 (`SUPPORTED`)** | Fine-tuned v1 DistilBERT suffered high unseeded variance (`0.6489`–`0.782` macro-F1) and `2 GB` VRAM thrashing; replaced by sequential `qwen3:4b`, which now passes the stricter v2 H2 gate. |
| **v1 H3** *(Registered)* | Targeted Q&A achieves `>= 95%` completeness of ask-everything review with `>= 50%` fewer questions | **EVOLVED → v2 H1 (`SUPPORTED`)** | Unscored in v1 due to Gemini's 500 RPD quota halt (`43/61` docs). In v2, question reduction exceeded target (`-57.52%`, `p=0.00415`); unranked 5-critic ceiling reached `94.29%`, converged Layer 1 recall `67.06%`. |
| **v2 H1** *(Layer 1)* | Iterative delta Q&A catches far more missing requirements than single-pass prompting while asking fewer questions than exhaustive review | **`SUPPORTED`** | `n=14` dev projects: **`67.06%`** vs. `12.68%` recall (**`p = 0.00122`**, CI `[0.351, 0.720]`); **`15.93`** vs. `37.50` questions (**`-57.52%`**, **`p = 0.00415`**); **`0` cloud calls**. *Caveats:* cooperative simulated oracle whose 2-shared-word matching inflates the `n=14` recalls (null control: unrelated-project text recovers `0.25`-`1.00` of PROMISE project gaps, `0.10`-`0.125` on PURE docs, `docs/eval_validity_notes.md` §2); the `12.68%` single-pass figure is a deterministic `1/n` lower bound rather than a model (one hard-coded self-matching question per document, `runner.py`), so the `+54.38 pp` comparison and its p-value are measured against that arithmetic floor. |
| **v2 H2** *(Layer 4)* | Local-first routing stays within `0.05` F1 of all-cloud critics AND cuts **both** cloud requests and cloud tokens by `>= 80%` | **`SUPPORTED`** | F1 parity **`0.2196`** vs. `0.2196` (`diff = 0.0000`, `p = 1.0`); cloud requests **`-93.19%`** (`81/1,190`); cloud tokens **`-83.01%`** (`164,522/968,208`); **`75.6 MB`** RAM. *Caveat:* `20` of `69` L3 cloud turns replayed `PromptCache` on deterministic `r2`. |
| **v2 H3** *(Layer 2)* | Formal Alloy 6.2 catches more logical contradictions than LLM-only review, and socio-technical triage beats software-only ADRs | **`SUPPORTED`** | `n=48` cases (`8` domains): **`100%`** route accuracy (`κ=1.00`); Alloy **`48/48`** vs. LLM-only **`24/48`** (`0/24` one-liners, McNemar **`p = 1.19e-7`**); ADR rubric **`1.000`** vs. `0.250` (**`p = 4.44e-12`**). |
| **v2 H4** *(Layer 3)* | Full `reqhq` bundle (Cond C) strictly beats **both** Raw PRD (Cond A) and Single-Pass Spec (Cond B) on Pass@1, PBT pass rate, AND mutation score | **`REFUTED`** *(formal all-3-metric gate)* | `n=72` trials (`24` pairs): Cond C scored **`24/24` (`100%`)** Hidden Pass@1 (vs. Cond A `0/24`, **`p = 1.19e-7`**), **`0/24`** stalls (vs. `8/24` Cond B, `21` in Cond A), `0.6751` mut (vs. `0.6295` Cond B), **`24/24`** Alloy+lock, **#1 Pareto (`0.8917`)**. Formally `REFUTED` because Cond B hit the `100%` Pass@1 ceiling under `gemini-3.1-flash-lite` and Cond A inflated self-mutation (`0.7572`) on its own tests for `0%`-passing code. |

---

## 2. Problem & Evolution from the Registered Report

### 2.1 Registered Report Commitments (`docs/Project_Proposal_ReqHQ.pdf`)
Our original Registered Report (SHA-256 `06c5df6a...`) committed to evaluating four baselines—`B1` (single LLM), `B2` (orchestrator + cloud LLM critics), `B3` (pipeline without human input), and `B4` (ask-everything human review, plus leave-one-critic-out ablations)—on the public **PURE** requirements collection and **PROMISE NFR** corpus with project-level frozen test splits, anchored by a strict honesty pledge:

> *"Negative results will be reported as they are. If H1 fails, the ablations will show which critic or step is responsible."*

### 2.2 Five Concrete Bottlenecks Observed in Prototype v1 (`src/specpipe/`)
Running our initial v1 prototype (`src/specpipe/`, preserved untouched with all `87` legacy tests still passing) exposed five empirical failure modes documented in `eval/runs/` and `docs/ReqHQ_MidSubmissionReport.pdf`:

1. **Cloud Quota Wall (`eval/runs/PREGEN-20261106-manifest.json`, SHA-256 `c78aaefc...`):** Calling cloud Gemini for every stage exhausted the 500 requests-per-day free tier and halted (`status: "paused (budget)"`) after **`43/61`** PURE `dev` documents, leaving `18/61` documents unscored.
2. **Silent `120K`-Character Truncation (`eval/runs/DEV-bounded-20261107T083218Z-meta.json`, SHA-256 `b77c03fd...`):** **`18/61`** real industrial PURE `dev` documents exceeded `120,000` characters, causing v1 to silently chop off the end of long specifications.
3. **Zero-Human Critic Over-Emission (`eval/runs/DEV-bounded-20261107T083218Z-scores.json`, SHA-256 `25f89b79...`, `n=3` FROZEN PURE dev docs, `audited=false`):** Without human filtering, v1 critics over-generated noisy clauses (`58` predictions vs. `28` gold on `cctns`), causing `B2` and `B3` to lose badly to `B1`:

| v1 Pilot Baseline (`n=3` FROZEN PURE dev) | Mean Precision | Mean Recall | Mean F1 | `cctns` F1 (`n=28`) | `gamma_j` F1 (`n=25`) | `dii` F1 (`n=35`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`B1` (Single LLM)** | `0.6884` | `0.4886` | **`0.5666`** | `0.5833` (20 pred) | `0.7391` (21 pred) | `0.3774` (18 pred) |
| **`B2` (Orchestrator + Cloud Critics)** | `0.1889` | `0.2257` | `0.1988` | `0.0465` (58 pred) | `0.4407` (34 pred) | `0.1091` (20 pred) |
| **`B3` (Pipeline Without Human)** | `0.1690` | `0.1857` | `0.1709` | `0.0465` (58 pred) | `0.3571` (31 pred) | `0.1091` (20 pred) |

A two-model cross-check across `8` shared docs (`eval/runs/crosscheck_shared8.json`, SHA-256 `0e671be3...`: `207` vs. `261` suggestions, `99` greedy Token-Jaccard `>= 0.6` matches) showed `94.9%` kind agreement on overlap (`47.8%` coverage of Model A), proving that LLM-as-a-judge agreement is only an attention signal—humans must decide.
4. **Fine-Tuned SLM Variance & `2 GB` VRAM Thrashing:** In Stage 3 PROMISE `dev` training pilots, TF-IDF + Logistic Regression scored `0.744` accuracy / `0.679` macro-F1, while DistilBERT GPU sweeps peaked at `0.826` / `0.782` (unpreserved) but swung down to `0.523` / `0.235` (`0.6489` preserved checkpoint). Loading 3 separate fine-tuned models simultaneously also thrashed a `2 GB` laptop GPU.
5. **Software-Only Blind Spots & Unverified Specs:** v1 assumed every requirement should become software code—missing human SOPs and training prerequisites—and had no formal contradiction checker or tamper-proof downstream coding guardrails.

### 2.3 How Each Bottleneck Shaped `reqhq` v2

| Observed v1 Bottleneck | `reqhq` v2 Engineering Solution (`src/reqhq/`, isolated per `ADR-0002`) | Governing ADRs |
| :--- | :--- | :--- |
| 500 RPD cloud halt & `2 GB` VRAM thrashing | Local-first `TIER_0` router running **1 quantized SLM (`qwen3:4b`) sequentially**, backed by a 90% `QuotaLedger`, `PromptCache`, and Gemini/Groq failover | `ADR-0018`, `ADR-0019`, `ADR-0023` |
| `120K`-char silent tail truncation (`18/61` docs) | Deterministic **PDFTextCleaner v2** (`protect_normative_lines=True`), IEEE-830 heading promotion, `SectionRole` triage, and TF-IDF cosine-valley chunking (`<= 3,400` chars) | `ADR-0004`, `ADR-0025`, `ADR-0026`, `ADR-0027` |
| Noisy zero-human critics (`B3` F1 = `0.1709`) | 5-critic iterative **delta-convergence loop** with semantic batch clustering, targeted 3–5 question turns, and trace-preserving deduplication | `ADR-0007`, `ADR-0027` |
| Software-only bias & hidden contradictions | 4-track **Socio-Technical Triage** (`SOFTWARE`/`PROCESS`/`TRAINING`/`HYBRID`) + Nygard ADRs + headless **Alloy 6.2** solver with paired **Vacuity Gate** | `ADR-0008`, `ADR-0009`, `ADR-0010` |
| No downstream coding safety guarantee | Dual-layer **Pydantic v2 (`extra="forbid"`)** runtime guards + **Hypothesis PBT** suites sealed by **`pbt_lock.sha256`** + Windows-native **`ASTMutantEngine`** | `ADR-0011`, `ADR-0012`, `ADR-0022` |

---

## 3. System Architecture (`reqhq` v2): Deep-Dive Walkthrough of Every Stage

Every session in `reqhq` v2 is persisted in an append-only `SessionEventLog` (`SQLite + JSONL`, `ADR-0005`) so long runs survive crashes and resume with zero duplicates. Below is a concrete, stage-by-stage explanation—written in plain language and backed by **real prompts and generated artifacts** from our live `eval_live_v6_full` study.

![ReqHQ v2 Decomposition & Smart Ingestion Flow](./live_release/fig_decomposition_flow.png)

### 3.1 Stage 1 — Pre-LLM Smart Ingestion & Atomic Decomposition (`ADR-0004`, `ADR-0025`–`0027`)

**Plain-English Idea:** Before sending a messy 100-page PDF to a small laptop AI, clean out the junk deterministically using fast Python rules—without spending a single AI token—and slice the remaining text along natural topic boundaries so every piece fits cleanly inside the model's context window.

**How it works step-by-step:**
1. **Immutable Snapshotting (`snapshot.py`, `connectors.py`):** Inputs (a 1-liner brief, local `.md`/`.txt`/`.pdf`/`.docx`, or read-only Google Drive / SharePoint files) are hashed with SHA-256 so every downstream requirement links back to exact source bytes.
2. **Deterministic PDF Cleaning (`src/reqhq/ingestion/cleaner.py`):** Applies 11 rule categories—removing repeated page headers/footers, Tables of Contents (with duplicate-section body-start exit detection), revision histories, page numbers, copyright stamps, and broken PDF line wraps, while reconstructing multi-column PDF tables into clean Markdown pipe tables (`| Term | Definition |`) and hoisting vertically centered row numbers. A hard safety shield (`protect_normative_lines=True`) guarantees that any line containing normative modals (`shall`, `must`, `REQ-`, `FR-`, `NFR-`) is **never** dropped.
3. **Heading Promotion & Section-Role Triage (`src/reqhq/ingestion/semantic_chunker.py`):** Promotes numbered IEEE-830 titles to Markdown `#` headings, then classifies every section into one of four roles:
   - `GLOSSARY_ONLY` → extracted deterministically into the shared `GlobalGlossary` (**`0` LLM calls**).
   - `BACKGROUND_REFERENCE` (zero normative modals) → routed to background context (**`0` LLM calls**).
   - `CONSTRAINTS_ASSUMPTIONS` & `REQUIREMENT_DENSE` → routed to the AI decomposer.
4. **TF-IDF Cosine-Valley Chunking & Decomposition (`semantic_chunker.py`, `decomposer.py`):** Large sections are split at natural topic shifts (local valleys in TF-IDF + RE concept-synonym cosine similarity) into cohesive chunks of **`<= 3,400` characters** (fitting comfortably below `RequirementDecomposer`'s `3,600`-char excerpt limit for **`0%` silent tail clipping**). Each chunk is decomposed into typed `RequirementNode` objects (`req_id`, `title`, `statement`, `kind`, `priority`, `acceptance_criteria`, verbatim `TraceLink`) and `RequirementEdge` links (`DEPENDS_ON`, `REFINES`, `CONFLICTS_WITH`). Finally, `deduplicate_requirements()` merges near-duplicates (`cosine >= 0.85`) while preserving all `TraceLink` provenance.

---

### 3.2 Stage 2 — Local-First 5-Critic Delta Convergence (`ADR-0007`, `ADR-0027`)

![ReqHQ v2 Five-Critic Iterative Delta Convergence Loop](./live_release/fig_5_critics_delta_loop.png)

**Plain-English Idea:** Instead of asking one overwhelmed AI *"what's wrong with this 50-page spec?"*, `reqhq` hands small, topically grouped batches of up to 5 requirements (`cluster_requirements_into_batches`) to **five focused reviewers**, one after another, on the same loaded local laptop model (`qwen3:4b`). Rather than dumping 100 noisy complaints on the user, it prioritizes the top questions, asks the human, and then re-checks **only** the small neighborhood of requirements affected by the user's answer.

#### Exact System Prompts (Rubrics) Used by the Five Critics (`src/reqhq/elicitation/critics.py`)
Every critic sends a concise role rubric as its `system_prompt` alongside `temperature=0.0`, `max_tokens=1024`, `"think": False`, and a strict Pydantic v2 JSON schema (`_CriticResponsePayload`, `extra="forbid"`):

| # | Specialist Critic | Exact System Prompt (`rubric`) in `src/reqhq/elicitation/critics.py` | Deterministic Fallback (if LLM fails) |
| :-: | :--- | :--- | :--- |
| **1** | **Functional Completeness** | *"You are the Functional Completeness Critic. Flag missing inputs/outputs, boundary conditions, failure handling, and untestable requirements."* | Flags any node with empty `acceptance_criteria` and no user clarification (`BLOCKER` for `P0`, else `MAJOR`). |
| **2** | **Non-Functional Quality** | *"You are the Non-Functional Quality Critic. Flag missing quantitative SLA, latency, security, privacy, availability, and observability targets."* | Flags non-process nodes lacking measurable regex patterns (`ms`, `p95`, `SLA`, `RBAC`, `TLS`, `audit log`). |
| **3** | **Logical Consistency** | *"You are the Logical Consistency Critic. Flag contradictions, mutually exclusive constraints, cyclic assumptions, and conflicting state transitions."* | Scans `graph.edges` for unresolved `CONFLICTS_WITH` links (`BLOCKER`). |
| **4** | **Process & Operational** | *"You are the Process & Operational Critic. Flag missing human approval SOPs, incident escalation owners, operational runbooks, and governance boundaries."* | Flags `PROCESS` nodes or operational triggers (`approval`, `payment`, `incident`, `audit`, `compliance`, `escalat`). |
| **5** | **Training & Adoption** | *"You are the Training & Adoption Critic. Flag user-facing or role-gated workflows lacking training prerequisites, role certification, or rollout plans."* | Flags nodes mentioning human roles (`training`, `staff`, `operator`, `admin`, `onboarding`, `workflow`). |

#### Sample User Prompt Sent to a Critic (`_format_nodes_compact()`, `<= 5,500` chars)
```text
## Global Glossary
- Dual-Control Review: Manual sign-off by two authorized Finance Operations officers.
- Chargeback: Disputed card settlement reversed by issuing bank.

## Target Requirements
- REQ-01 [functional/P0] Auto-approve small refunds: The service shall auto-approve small refunds quickly and escalate large or chargeback refunds. | AC: none
- REQ-02 [functional/P0] Refund SLA tracking: The service shall track refund processing turnaround times. | AC: none

Return strict JSON: {"findings": [{"req_id", "severity", "title", "description", "suggested_question", "recommended_default"}]}. Return {"findings": []} if no gaps remain.
```

#### How Inter-Critic Disagreement Arbitration & Delta Convergence Work
- **Detecting Critic Disagreements (`_findings_conflict()`):** If two critics flag the same `REQ-ID` with opposing polarity (e.g., `sync` vs. `async`, `mandatory` vs. `optional`, `allow` vs. `deny`) or explicit `conflicts_with`, `CriticPanel` builds a compact arbitration prompt:
  ```text
  System: "You are a senior requirements arbitrator. Reconcile the conflicting critic assessments into a single clear resolution."
  User:   "Arbitrate critic disagreement on REQ-01:
           - non_functional_quality (major): Missing synchronous audit log | ...
           - functional_completeness (blocker): Async sub-50ms approval path | ...
           Return strict JSON: {"resolution": "...", "recommended_default": "..."}."
  ```
  Because disagreement arbitration carries an explicit audited `EscalationReason.CRITIC_DISAGREEMENT`, `ProviderRouter` short-circuits straight to PII-scrubbed cloud arbitration (Gemini / Groq) in ~1.5s without burning redundant local SLM cycles.
- **Delta-Only Re-Critiquing (`DeltaDependencyTracker` in `delta.py`):** When the user answers a question (or rewinds history with `reqhq revise`), `DeltaDependencyTracker` runs a breadth-first search (BFS) over `DEPENDS_ON` / `REFINES` / `CONFLICTS_WITH` edges from the edited `REQ-ID`s and re-critiques **only** that impacted subgraph. If a team chooses to ship early via `reqhq finalize --accept-defaults`, every unanswered finding is explicitly recorded as an Assumption ADR (`ADR-AXXX.md`, `user_confirmed: false`) rather than silently hidden.

---

### 3.3 Stage 3 — Socio-Technical Triage & Target ADR Synthesis (`ADR-0008`)

**Plain-English Idea:** Real-world software failures often happen because teams try to code their way out of an organizational problem (e.g., writing an automated override button instead of defining a human dual-approval SOP and staff certification). Stage 3 forces an explicit architectural decision on *who* or *what* owns every requirement.

- **Four Routing Tracks (`src/reqhq/synthesis/triage.py`):**
  - `SOFTWARE` — Implemented in code and formally verified in Stage 4 & Stage 5.
  - `PROCESS` — Owned by human Standard Operating Procedures (SOPs), SLAs, and escalation runbooks (`Process_and_Training.md`).
  - `TRAINING` — Owned by role onboarding, certification, and job aids (`Process_and_Training.md`).
  - `HYBRID` — Coordinated across software enforcement + human SOP/training (e.g., code routes high-value refunds to `dual_control_review`, while Finance Ops SOP defines the two-person sign-off).
- **Strict ADR Namespace Isolation:** Target-system Routing ADRs (`<export_dir>/ADRs/ADR-RXXX.md`) and Assumption ADRs (`ADR-AXXX.md`) are strictly isolated from our repository's own governance ADRs (`docs/adr/0001`–`0027`) via write-refusal guards on all export/eval CLI commands.

---

### 3.4 Stage 4 — Two-Layer Literate Alloy 6.2 & The Vacuity Gate (`ADR-0009`, `ADR-0010`)

**Plain-English Idea:** English prose hides logical contradictions effortlessly—especially in short one-liner briefs. Stage 4 translates software-routed requirements into **Alloy 6.2**, a lightweight mathematical model checker (think of it as an automated chess grandmaster that tries millions of combinations of system states to find a counterexample that breaks your safety rules).

#### Why Two Layers? (Verbatim Excerpt from `eval_live_v6_full/bundles/refund_sla_engine/Spec.md`)
`reqhq` emits **literate Alloy** directly inside `Spec.md` (human-readable Markdown prose interleaved with fenced `.als` code blocks carrying `// @trace REQ-XX` links), split cleanly into two layers:

1. **Layer 1 (`core_domain.als` — Static, Version-Agnostic Ontology):** Defines the timeless entities and rules that must *always* hold (and intentionally forbids temporal keywords so it remains compatible with Alloy 4, 5, and 6). Notice `sig HumanActor` and `sig TrainedRole`—software models explicitly reference human roles without trying to code human SOPs:
   ```alloy
   module core_domain
   // Layer 1: Version-agnostic relational domain ontology (Alloy 5 & Alloy 6 compatible).
   sig HumanActor {}
   sig TrainedRole { assignedTo: some HumanActor }
   sig SystemEntity {
     owner: one HumanActor,
     governingRole: lone TrainedRole
   }
   // @trace REQ-01
   fact Inv_REQ_01 { all e: SystemEntity | some e.owner }
   ```
2. **Layer 2 (`behavior.als` — Mutable State & Temporal Safety/Liveness Rules):** Imports `core_domain` and uses Alloy 6 mutable fields (`var`) and Linear Temporal Logic (`always`, `eventually`, prime `'`) to verify state transitions over time (or deterministically lowers to `util/ordering[Time]` under `--alloy-compat=legacy` for Alloy 5 environments):
   ```alloy
   module behavior
   open core_domain

   one sig SystemState {
     var activeEntities: set SystemEntity,
     var authorizedActors: set HumanActor
   }
   pred Init {
     some SystemState.authorizedActors
     SystemState.activeEntities.owner in SystemState.authorizedActors
   }
   pred ActivateEntity[e: SystemEntity] {
     e.owner in SystemState.authorizedActors
     SystemState.activeEntities' = SystemState.activeEntities + e
     SystemState.authorizedActors' = SystemState.authorizedActors
   }
   fact Traces { Init; always ((some e: SystemEntity | ActivateEntity[e]) or Stutter) }

   // @trace REQ-01, REQ-02, REQ-03, REQ-04
   assert SafetyAuthorizedOwnership {
     always (SystemState.activeEntities.owner in SystemState.authorizedActors)
   }
   check SafetyAuthorizedOwnership for 4 but 4 int
   ```

#### How the Vacuity Gate & Headless Alloy 6.2 Runner Work (`src/reqhq/alloy/vacuity.py`, `runner.py`)
Before executing `java -jar org.alloytools.alloy.dist.jar exec`, `inject_vacuity_witnesses()` scans every `assert`/`check` in `behavior.als` and automatically appends a paired satisfiability witness:
```alloy
// --- Auto-injected anti-vacuity witnesses ---
pred __vacuity_witness_SafetyAuthorizedOwnership {
  some univ
}
run __vacuity_witness_SafetyAuthorizedOwnership for 4 but 4 int
```
Real Alloy 6.2 `exec` prints its solver summary table to **`stderr`** (not `stdout`). Our runner parses every row and enforces a strict 3-way gate:

| `run __vacuity_witness_*` Result | `check <Assertion>` Result | `reqhq` Verdict & Next Action |
| :---: | :---: | :--- |
| **`SAT`** (a valid world exists!) | **`UNSAT`** (zero counterexamples found) | **`VERIFIED` (Non-Vacuous Pass)** — Safe to lower into Stage 5 PBT guardrails. |
| **`UNSAT`** (contradictory axioms — empty world!) | *(ignored — would be vacuous truth!)* | **`VACUOUS_UNSAT` (Fail Closed)** — Triggers UNSAT core mapping & bounded repair loop (2 local retries → audited cloud escalation `ALLOY_REPAIR_EXHAUSTED`). |
| **`SAT`** | **`SAT`** (concrete counterexample found!) | **`COUNTEREXAMPLE_FOUND`** — Extracts violating trace (`counterexample.py`) & feeds it back to repair the spec or escalate to the user. |

---

### 3.5 Stage 5 — Dual-Layer Pydantic/Hypothesis Guardrails, Tamper Lock & Handoff (`ADR-0011`, `ADR-0012`, `ADR-0022`)

**Plain-English Idea:** Even a mathematically verified specification is useless if the downstream coding AI ignores it—or worse, edits the test file to make broken code pass. Stage 5 turns verified requirements into **executable Python armor** in four concrete files (shown verbatim from `eval_live_v6_full/bundles/refund_sla_engine/`):

1. **Machine-Readable Contract (`PBT_Spec.yaml`):** Pure-Python YAML (zero `PyYAML` dependency) pairing every `REQ-ID` with exact preconditions, assertions, and Hypothesis input generators:
   ```yaml
   invariants:
     - invariant_id: PBT-001-REQ_01
       req_id: REQ-01
       precondition: "amount >= 0"
       assertion_expr: "result >= 0"
       strategies:
         - parameter_name: amount
           strategy_expr: "st.integers(min_value=0, max_value=100000)"
       max_examples: 200
   ```
2. **Layer A — Runtime Guardrails (`guardrails/task_refund_sla_engine_guards.py`):** Strict Pydantic v2 models (`extra="forbid"`) plus a fail-closed `@enforce_contract` decorator that raises `ContractViolationError` at runtime if invalid data enters or exits the target function:
   ```python
   class Req01Input(BaseModel):
       model_config = ConfigDict(extra="forbid")
       amount: int = Field(..., ge=0, le=100000)

   class Req03Input(BaseModel):
       model_config = ConfigDict(extra="forbid")
       entity_id: str = Field(..., pattern="^[a-z0-9_-]{1,32}$")
   ```
3. **Layer B — Test-Time Randomized Edge-Case Suite (`tests/properties/test_task_refund_sla_engine_pbt.py`):** Deterministic Hypothesis tests (`derandomize=True, max_examples=200`) carrying a `PROPERTY_TRACE_MAP` back to `REQ-ID`, `ADR-ID`, and `core_domain.als`:
   ```python
   @settings(derandomize=True, max_examples=200, deadline=None, database=None)
   @given(amount=st.integers(min_value=0, max_value=100000))
   def test_pbt_001_req_01(amount) -> None:
       assume(amount >= 0)
       _fn = _resolve_target("enforce_req_01")
       ...
       assert (result >= 0), "[PBT-001-REQ_01 | REQ-01] refund_sla_engine invariant 1"
   ```
4. **Cryptographic Tamper Lock (`pbt_lock.sha256`) & Mutation Harness:** All three files are sealed with SHA-256 digests:
   ```text
   99ffb8571c25a6d55d1805da9aeed73eab5cfc610d90356c5f3da45eedb154b7  PBT_Spec.yaml
   09dae0333b9f41240cd16eda84841b5d3f2a5037c03138988750f93d3b6f14e1  guardrails/task_refund_sla_engine_guards.py
   ed4f94fd39fb7ae575cf05ac308eb9edec60b9a358928a99934595310c0a8773  tests/properties/test_task_refund_sla_engine_pbt.py
   ```
   When a downstream coding agent (or our `LiveLLMCodingAgent`) receives the read-only handoff bundle (`Spec.md`, `Design.md`, `PBT_Spec.yaml`, `HANDOFF_INSTRUCTIONS.md`, `ADRs/`), `verify_contract_lock()` re-hashes every file before scoring—raising `ContractTamperError` on any 1-byte modification. Passing code is then scored post-generation against unseen `hidden_tests/test_acceptance.py` (never shown in any prompt) and our Windows-native `ASTMutantEngine` (`max_mutants=20`).

---

### 3.6 Architect's Deep-Dive Q&A: Design Decisions & Trade-Offs

Principal architects reviewing `reqhq` v2 typically probe six specific operational concerns:

1. **Why run 5 critics sequentially on 1 local model instead of in parallel?**  
   On a `TIER_0` laptop (`AMD Radeon 660M`, `2.0 GB` VRAM, `13.35 GB` RAM), loading multiple models or issuing concurrent requests causes immediate VRAM swapping and `3–5×` latency collapse. Running 5 compact prompts (`<= 5,500` chars) sequentially against a single quantized `qwen3:4b` (`Q4_K_M`) keeps peak VRAM at **`1.33 GB`** and Python RAM at **`75.6 MB`** with zero swapping.
2. **How do you handle local SLM hallucinations, empty thinking responses, or timeouts?**  
   Four layers of defense (`ADR-0023`, `ADR-0027`): (a) `"think": False` on both constrained JSON and plain-text elicitation calls (`DEF-P5-005`) so `qwen3:4b` never burns `num_predict` on hidden thoughts; (b) `OllamaLocalProvider` default `timeout=120.0s` (`REQHQ_OLLAMA_TIMEOUT`); (c) up to `max_local_retries=2` schema validation retries before audited cloud escalation (`Gemini` `gemini-3.1-flash-lite` using `v1beta` `responseJsonSchema` + thought-part filtering + 2 exponential HTTP 503 retries → `Groq` `openai/gpt-oss-20b` using `reasoning_effort="low"` + automatic `json_validate_failed` fallback); and (d) universal `ProviderError` catch blocks in every stage degrading cleanly to deterministic heuristics (`cloud_verified=False`).
3. **How do you prevent proprietary PRDs and API keys from leaking?**  
   Every outbound cloud prompt passes through reversible `PIIScrubber` (redacting emails, SSNs, IPs, credentials, API keys before egress and restoring locally), a SQLite `QuotaLedger` enforcing a hard 90% free-tier RPM/RPD/TPM cap, and `--strict-local` mode (zero network). API keys are stored exclusively inside a gitignored Windows DPAPI + Fernet encrypted vault (`REQHQ_VAULT_PATH=".reqhq_sessions/credentials.vault.enc"`, `ADR-0019`)—never in plaintext `.env` files.
4. **How does `reqhq` stay fast on multi-arm ablations and long documents?**  
   Pre-LLM Cleaner v2 + Section-Role triage cuts raw-to-LLM characters by **`-49.98%`** before the first LLM call; `DeltaDependencyTracker` re-critiques only touched graph neighborhoods; SQLite `PromptCache` deduplicates identical prompts by SHA-256; and `AblationRunner` (`ADR-0027`) evaluates each unique specialist critic **once per document** and skips unused disagreement-arbitration calls (`~7–10×` faster live ablations).
5. **How do you guarantee Windows 11 reliability without POSIX dependencies?**  
   Every subprocess and contract-lock entry point calls `Path.resolve()` (`DEF-P5-002/003`), temporary directories use `ignore_cleanup_errors=True` (`WinError 32` handle safety), `ASTMutantEngine` sits behind a `MutationRunner` Protocol (avoiding POSIX-only `mutmut`/`os.fork()`), and `.gitattributes` enforces LF-only line endings across ADRs, benchmarks, and reports.
6. **How is architectural governance enforced over time?**  
   All design changes are recorded in an append-only Nygard ADR ledger (`docs/adr/INDEX.md`, **`28` total ADRs**: `25` active, `3` archived — `ADR-0001`–`0023` for core v2 and `ADR-0024`–`0028` for scaling, smart ingestion, live runtime hardening, and fair ablation scoring). The repository maintains **`14,334` statements across `99` modules** (team-measured `100.00%` line coverage on Windows 11; independently re-measured `99.80%` on Linux, the `29` missed lines all Windows-only code paths) and, on the merged submission branch, **`605` passing tests with `2` platform skips and `0` failures** (`607` collected on Linux with Java 21 and Alloy 6.2; the skips are the Windows-DPAPI-only vault test and the live-Ollama system test).

---

## 4. Experimental Setup & Scientific Guardrails

### 4.1 Datasets & Strictly Dev-Split-Only Protocol

Runtime guard `assert_dev_split_only()` enforces that held-out test splits (`18` PURE test docs and `4` PROMISE NFR test projects / `185` rows) remain cryptographically frozen and **completely untouched** throughout development and this study.

| Dataset / Benchmark Suite | Total Size | Active Dev / Study Split (`eval_live_v6_full` + `ablate` + `cleaner`) | Held-Out Split | Provenance SHA-256 (prefix) |
| :--- | :--- | :--- | :--- | :--- |
| **PURE** (`data/frozen/pure/FREEZE.json`, CC-BY-4.0) | `79` docs | `61` dev docs (`3` FROZEN gold: `cctns`=28, `gamma_j`=25, `dii`=35 → `88` reqs; `15` stratified docs for Cleaner v2 trial) | `18` test docs (**UNTOUCHED**) | `44c8e018a73b...` |
| **PROMISE NFR** (`data/frozen/promise_nfr/FREEZE.json`, CC-BY-SA-3.0) | `625` parsed (`622` unique, `15` projects) | `11` dev projects (`437` human-labeled rows; project IDs `2, 5, 6, 8–15`) | `4` test projects / `185` rows (**UNTOUCHED**) | `0f774dc84528...` |
| **Layer 1 & Ablation Combined Dev Gold** | `14` projects | `3` FROZEN PURE + `11` PROMISE NFR dev projects (`seed=42`, `30%` gap injection) | Test splits untouched | Deterministic `GapInjector` |
| **Layer 2 Extended Cross-Domain Suite** | `48` cases (`8` domains) | `24` terse one-liners + `24` multi-paragraph PRDs (`6` cases per domain) | — | `00b39f65c219...` (`cases_extended.json`) |
| **Layer 3 Extended Greenfield Coding Suite** | `12` tasks | `72` live trials (`12` tasks × `3` conditions × `2` replicates, `seed=42`) | Unseen `hidden_tests/test_acceptance.py` | Zero-leakage locked PBT suites |

The `8` Layer 2 domains span `aviation_safety`, `cloud_iam_security`, `ecommerce_payments`, `enterprise_it_hr`, `fintech_settlements`, `healthcare_operations`, `inventory_logistics`, and `telecom_sla_ops`. The `12` Layer 3 coding tasks cover `refund_sla_engine`, `triage_escalation_queue`, `cold_chain_inventory`, `access_approval_workflow`, `loan_disbursement_gate`, `incident_shift_handover`, `breakglass_iam_elevation`, `clinical_dosage_guard`, `customs_export_hold_engine`, `payment_idempotency_ledger`, `runway_clearance_interlock`, and `telecom_qos_throttle_gate`.

### 4.2 Experimental Conditions, Oracles & Statistical Protocol

- **Layer 1 & Live Ablations:** Compares iterative delta elicitation (`reqhq` v2) against single-pass extraction (`B1`-style), exhaustive ask-everything review (`B4`), zero-human Proposal `B3` (`b3_no_human`), and five leave-one-critic-out arms (`minus_logical`, `minus_functional`, `minus_process`, `minus_nfr`, `minus_training`). `FrozenOracleSimulator` answers strictly from stripped gold clauses without leaking unasked facts. Scope note: the converged Layer 1 arm elicits with a single question-generation prompt; the five specialist critics run in the product pipeline and in the ablation arms, not inside the Layer 1 loop (`docs/eval_validity_notes.md` §4).
- **Layer 3 Controlled Coding Conditions (Zero Hidden-Test Leakage):**
  - **Cond A (`raw_prd`):** Coding agent receives only the raw prose PRD + entry symbol name and writes its own unit tests.
  - **Cond B (`single_pass_nl_spec`):** Coding agent receives a single-pass natural-language specification (no Alloy, no ADRs, no locked PBT).
  - **Cond C (`reqhq_full_bundle`):** Coding agent receives the full read-only `reqhq` v2 handoff bundle (`Spec.md` verified non-vacuous in Alloy 6.2, `Design.md`, Routing ADRs, `PBT_Spec.yaml`, and tamper-locked `tests/properties/`).
- **Hardware & Statistical Guardrails:** Executed live on Windows 11 (`TIER_0`: AMD Radeon(TM) 660M `2.0 GB` VRAM, `13.35 GB` RAM, `12` CPU cores, Python `3.15.0`, Ollama `qwen3:4b`, Gemini `gemini-3.1-flash-lite`, Groq `openai/gpt-oss-20b`, Temurin JRE `21.0.13.1`, Alloy `6.2`). All statistics use zero-dependency pure-Python exact **Wilcoxon signed-rank** tests, exact **McNemar** tests, and `2,000`-resample **95% paired bootstrap confidence intervals** (`alpha=0.05`) under fail-closed Mock Quarantine (`--strict-live`).

![Layer 3 Condition A / B / C Controlled Experiment Design](./live_release/fig_cond_abc_experiment.png)

---

## 5. Empirical Findings (`eval_live_v6_full`, `eval_live_v6_ablate` & `eval_cleaner_trial`)

### 5.1 Layer 1 — Iterative Gap Elicitation & Question Efficiency (v2 H1: `SUPPORTED`)

Across all **`14` dev projects** (`870.44s` wall clock, **`0` cloud requests**, **`0` cloud tokens** — `100%` local Ollama), iterative delta elicitation lifted mean gap recall from **`12.68%`** (`0.1268`) single-pass to **`67.06%`** (`0.6706`, **`+54.38 pp`**, Wilcoxon **`p = 0.00122`**, 95% CI `[0.351, 0.720]`) while cutting stakeholder questions from **`37.50`** exhaustive review to **`15.93`** (**`-57.52%`**, Wilcoxon **`p = 0.00415`**, 95% CI `[-35.71, -9.50]`). Mean iterative precision was `0.1510`, mean F1 `0.2196`, and mean redundant question rate `0.2433`.

| Dev Project (`n=14`) | Single-Pass Recall | Iterative Recall | Iterative Prec. | Iterative F1 | Qs Asked | Exhaustive Qs | Redundant Rate | Cloud Reqs | Wall Clock (s) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `pure-0000_-_cctns` | `0.1250` | `0.8750` | `0.0435` | `0.0828` | `23` | `28` | `0.1304` | `0` | `62.83` |
| `pure-0000_-_gamma_j` | `0.1250` | **`1.0000`** | `0.1111` | `0.2000` | `9` | `25` | `0.5556` | `0` | `65.07` |
| `pure-1999_-_dii` | `0.1000` | `0.5000` | `0.3333` | `0.4000` | `15` | `35` | `0.2000` | `0` | `64.69` |
| `promise-nfr-proj-02` | `0.0833` | `0.8333` | `0.2308` | `0.3614` | `13` | `40` | `0.3846` | `0` | `61.14` |
| `promise-nfr-proj-05` | `0.0455` | `0.0000`\* | `0.0000` | `0.0000` | `17` | `73` | `0.0000` | `0` | `61.07` |
| `promise-nfr-proj-06` | `0.0455` | `0.9091` | `0.1250` | `0.2198` | `16` | `74` | `0.1875` | `0` | `61.25` |
| `promise-nfr-proj-08` | `0.0357` | `0.5000` | `0.4118` | `0.4516` | `17` | `92` | `0.1765` | `0` | `60.17` |
| `promise-nfr-proj-09` | `0.1429` | **`1.0000`** | `0.4000` | `0.5714` | `10` | `24` | `0.2000` | `0` | `59.60` |
| `promise-nfr-proj-10` | `0.0625` | `0.9375` | `0.0526` | `0.0997` | `19` | `52` | `0.5789` | `0` | `62.34` |
| `promise-nfr-proj-11` | `0.2500` | `0.7500` | `0.1176` | `0.2034` | `17` | `13` | `0.4118` | `0` | `63.52` |
| `promise-nfr-proj-12` | `0.1429` | **`1.0000`** | `0.0476` | `0.0909` | `21` | `22` | `0.1905` | `0` | `65.18` |
| `promise-nfr-proj-13` | `0.1667` | `0.8333` | `0.1818` | `0.2985` | `11` | `19` | `0.2727` | `0` | `64.72` |
| `promise-nfr-proj-14` | `0.2000` | `0.0000`\* | `0.0000` | `0.0000` | `18` | `16` | `0.0000` | `0` | `58.25` |
| `promise-nfr-proj-15` | `0.2500` | `0.2500` | `0.0588` | `0.0952` | `17` | `12` | `0.1176` | `0` | `60.61` |
| **Mean / Total (`n=14`)** | **`0.1268`** | **`0.6706`** | **`0.1510`** | **`0.2196`** | **`15.93`** | **`37.50`** | **`0.2433`** | **`0`** | **`870.44`** |

\*Section 6.2 analyzes why `proj-05` and `proj-14` scored `0.0000` under the budgeted top-K convergence cap despite achieving `1.0000` and `0.8000` in the unranked 5-critic ablation.

### 5.2 Layer 2 — Formal Alloy 6.2 Verification & Socio-Technical Routing (v2 H3: `SUPPORTED`)

Across all **`48` cross-domain projects** (`8` domains × `6` cases = `24` concise one-liners + `24` multi-paragraph PRDs; `2,780.08s` wall clock; **`0` Alloy errors**), `reqhq` v2 achieved **`100.0%`** routing accuracy (`Cohen's κ = 1.00`), **`48/48`** formal contradiction detection via live **Alloy 6.2** versus **`24/48`** for LLM-only review (exact McNemar **`p = 1.19e-7`**, `b=24, c=0`), and **`1.000`** Routing ADR rubric quality versus **`0.250`** for software-only output (Wilcoxon **`p = 4.44e-12`**, 95% CI `[0.75, 0.75]`). Splitting by input style reveals the practical value of formal modeling: LLM-only review caught **`24/24`** contradictions in verbose multi-paragraph PRDs where conflicting sentences sat side-by-side, yet missed **`24/24` (`0%` caught)** in concise one-liner prompts—whereas live Alloy 6.2 caught **`48/48`** across every domain.

| Domain (`n=6` cases each: 3 one-liners + 3 multi-para) | Route Acc. | Cohen's `κ` | Alloy Caught | LLM-Only Caught | ADR Rubric | SW-Only Rubric | Wall Clock (s) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aviation_safety` (`AVN-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `314.98` |
| `cloud_iam_security` (`IAM-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `434.02` |
| `ecommerce_payments` (`ECO-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `327.84` |
| `enterprise_it_hr` (`ENT-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `310.56` |
| `fintech_settlements` (`FIN-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `360.09` |
| `healthcare_operations` (`HLT-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `343.01` |
| `inventory_logistics` (`INV-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `339.25` |
| `telecom_sla_ops` (`TEL-01..06`) | `100.0%` | `1.00` | `6/6` | `3/6` | `1.000` | `0.250` | `350.32` |
| **Total / Mean (`n=48`)** | **`100.0%`** | **`1.00`** | **`48/48`** | **`24/48`** | **`1.000`** | **`0.250`** | **`2,780.08`** |

### 5.3 Layer 3 — Downstream Coding Guardrails (v2 H4: Formally `REFUTED`)

Across **`12` extended greenfield tasks × `3` conditions × `2` replicates = `72` live trials** (`24` paired trials per comparison), our router executed `101` total completions (`32` Ollama `qwen3:4b`, `63` Gemini `gemini-3.1-flash-lite`, `6` Groq `openai/gpt-oss-20b`, **`0` cooldowns, `0` provider errors**): Cond A used `22` Ollama / `22` Gemini / `1` Groq (`23` cloud reqs, `33,466` tokens), Cond B used `10` Ollama / `21` Gemini / `1` Groq (`22` cloud reqs, `31,332` tokens), and Cond C used `0` Ollama / `20` Gemini / `4` Groq (`24` cloud reqs, `91,324` tokens).

| Condition (`n=24` trials each) | Hidden `Pass@1` | PBT Pass Rate | AST Mutation | Total Stalls (Stalled Trials) | Alloy & Lock Verified | Mean Wall Clock | Pareto Composite Quality |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Cond A (`raw_prd`)** | `0/24` (`0.0%`) | `1.000` *(self)* | `0.7572` *(self)* | `21` (`20/24`) | `0/24` | `90.96s` | `0.5857` *(dominated)* |
| **Cond B (`single_pass_nl_spec`)** | `24/24` (`100.0%`) | `1.000` | `0.6295` | `8` (`8/24`) | `0/24` | `125.62s` | `0.8765` *(frontier)* |
| **Cond C (`reqhq_full_bundle`)** | **`24/24` (`100.0%`)** | **`1.000` (locked)** | **`0.6751`** | **`0` (`0/24`)** | **`24/24`** | `126.58s` | **`0.8917` (#1, frontier)** |

**Statistical Breakdown of H4 (`n=24` pairs):**
- **Cond C vs. Cond A:** Cond C crushed Cond A on unseen hidden acceptance (`24/24` vs. `0/24`, exact McNemar **`p = 1.19e-7`**) and eliminated all `21` repair stalls. Yet Cond A achieved `1.000` on its own self-written tests and `0.7572` self-mutation (`C vs A` mutation diff `-0.0821`, `p = 0.0761`, 95% CI `[-0.1566, -0.0108]`).
- **Cond C vs. Cond B:** Cond C eliminated all repair stalls (**`0/24`** vs. `8/24` stalled trials in Cond B), raised AST mutation kill rate by `+4.56 pp` (`0.6751` vs. `0.6295`, Wilcoxon `p = 0.1935`, 95% CI `[-0.0009, 0.0999]`), uniquely delivered **`24/24`** formal Alloy 6.2 non-vacuity + `pbt_lock.sha256` verification, and ranked **#1 on Pareto composite quality (`0.8917` vs. `0.8765`)**. Because Cond B also reached the `24/24` (`100%`) Pass@1 ceiling (`p = 1.0`) under `gemini-3.1-flash-lite`, the strict automated all-3-metric conjunction recorded **`REFUTED`**.

![Condition A / B / C Coding Quality Comparison (eval_live_v6_full)](./live_release/cond_abc_comparison.svg)

### 5.4 Layer 4 — Local-First Parity, Cloud Reduction & Laptop Footprint (v2 H2: `SUPPORTED`)

Local-first orchestration preserved **`0.0000`** F1 drop versus the all-cloud baseline (`0.2196` vs. `0.2196`, Wilcoxon `p = 1.0`, 95% CI `[0.0, 0.0]`) while slashing cloud requests by **`93.19%`** (`81 / 1,190`) and cloud tokens by **`83.01%`** (`164,522 / 968,208`), executing **`84.30%`** of all steps (`451 / 535`) strictly locally within **`75.6 MB`** (`75.645 MB`) peak Python RAM and **`1.33 GB`** (`1,331.2 MB`) peak VRAM.

| Stage (`eval_live_v6_full`) | Total Steps | Local-Only (%) | Cloud Reqs / Base (`% Red.`) | Cloud Tokens / Base (`% Red.`) | Wall Clock | Peak RAM / VRAM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `layer1_elicitation` (`n=14`) | `223` | `223` (`100.0%`) | `0 / 446` (`100.00%`) | `0 / 276,520` (`100.00%`) | `870.44s` | `75.6 MB` / `1.33 GB` |
| `layer2_cross_domain` (`n=48`) | `96` | `84` (`87.5%`) | `12 / 96` (`87.50%`) | `8,400 / 67,200` (`87.50%`) | `2,780.08s` | `75.6 MB` / `1.33 GB` |
| `layer3_coding_guardrails` (`n=72`) | `216` | `144` (`66.7%`) | `69 / 648` (`89.35%`) | `156,122 / 624,488` (`75.00%`) | `8,235.78s` | `75.6 MB` / `1.33 GB` |
| **Aggregate (Layers 1–4)** | **`535`** | **`451` (`84.30%`)** | **`81 / 1,190` (`93.19%`)** | **`164,522 / 968,208` (`83.01%`)** | **`11,886.30s`** | **`75.6 MB` / `1.33 GB`** |

![Pareto Frontier: Quality vs. Cloud Cost (eval_live_v6_full)](./live_release/pareto_quality_vs_cloud_cost.svg)

![Pareto Frontier: Quality vs. Wall-Clock Latency (eval_live_v6_full)](./live_release/pareto_quality_vs_latency.svg)

On the **Quality vs. Cloud Cost** frontier, `Cond C (reqhq Full Bundle)` (`quality=0.8917`, `cost=1.00 req/trial`), `Cond B (Single-Pass NL)` (`0.8765`, `0.9167`), and `Layer1 Local-First` (`0.2196`, `0.00`) form the Pareto frontier, while `Cond A (Raw PRD)` (`0.5857`, `0.9583`) and `Layer1 All-Cloud` (`0.2196`, `31.86`) are strictly dominated.

### 5.5 Live Proposal `B3` & Leave-One-Critic-Out Ablations (`eval_live_v6_ablate`)

To fulfill our Registered Report ablation commitment (*"B3: our pipeline without human input; each critic is also removed in turn"*), we ran `eval_live_v6_ablate` across all **`14` dev projects × `7` arms = `98/98` live records** (`ablation_summary.json` SHA-256 `b4000f48...`, `ablation_records.jsonl` SHA-256 `c93b9099...`) using `100%` local Ollama (`0` cloud calls, `0` errors):

| Ablation Arm (`n=14` dev docs) | Active Critics | Mean Findings (`Blk/Maj`) | Mean Qs Asked | Mean Gap Recall | `Δ` Recall vs. Full | Mean Raw F1 | Unique Per-Document Recall Drops |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`full_5_critics`** | 5 | `117.43` (`98.64`) | `117.43` | **`94.29%`** | `0.00 pp` | `0.0806` | `11/14` projects hit `100%` recall (`dii` 90%, `proj-14` 80%, `proj-15` 50%) |
| **`b3_no_human` (Proposal B3)** | 5 | `117.43` (`98.64`) | **`0.00`** | **`0.00%`** | **`-94.29 pp`** | `0.0000` | Zero gap recovery across all `14/14` projects |
| `minus_logical` | 4 | `97.21` (`84.14`) | `97.21` | `91.55%` | **`-2.74 pp`** | `0.0908` | `proj-02` (`-8.33 pp`), `proj-14` (`-20.00 pp`), `dii` (`-10.00 pp`) |
| `minus_functional` | 4 | `93.43` (`82.29`) | `93.43` | `93.10%` | **`-1.19 pp`** | `0.1042` | `proj-13` (`-16.67 pp`) |
| `minus_process` | 4 | `92.43` (`73.93`) | `92.43` | `93.10%` | **`-1.19 pp`** | `0.0984` | `proj-13` (`-16.67 pp`) |
| `minus_nfr` | 4 | `94.36` (`80.14`) | `94.36` | `94.29%` | `0.00 pp` | `0.0993` | Trims `-23.07` findings/doc; raises raw F1 (`0.0806 → 0.0993`) |
| `minus_training` | 4 | `92.29` (`74.07`) | `92.29` | `94.29%` | `0.00 pp` | `0.1009` | Trims `-25.14` findings/doc; raises raw F1 (`0.0806 → 0.1009`) |

*Note on the `b3_no_human` row:* those numbers record the run as executed, but the arm was mis-scored by construction: it never posed its questions to the oracle, so gap recall was `0` regardless of requirement content (fixed in `6d7bd09`, `docs/eval_validity_notes.md` §5). The rescored live seed-42 run shows `b3_no_human` at **`90.75%`** mean gap recall vs. the full arm's **`83.62%`** (`eval/runs/v2_ablate_local_strict_s42/`).

Two sharp lessons stand out: (1) **human-in-the-loop resolution remains central**, and the originally reported `b3_no_human` collapse (`94.29%` → `0.00%`) is now known to be the scoring artifact described above rather than evidence about the arm; (2) **`LogicalConsistencyCritic` is the highest-leverage unique critic** (`-2.74 pp` across 3 projects), followed by `FunctionalCompletenessCritic` (`-1.19 pp`) and `ProcessOperationalCritic` (`-1.19 pp`), while `NonFunctionalQualityCritic` and `TrainingAdoptionCritic` overlap heavily with the remaining four on software-centric requirements, explaining why `ElicitationEngine`'s ranking/convergence filter (`15.93` Qs, F1=`0.2196`) is vital atop the raw panel (`117.43` Qs, F1=`0.0806`).

### 5.6 Pre-LLM Deterministic Cleaner v2 & Semantic Chunking Trial (`eval_cleaner_trial`)

Across **`15` size-stratified PURE `dev` SRS documents** (`10.7 KB` to `456.9 KB`; `batch_summary.json` SHA-256 `d1e79b03...`), deterministic pre-LLM ingestion cut prompt volume in half with **zero normative line loss**:

| Metric (`n=15` PURE dev SRS docs) | Raw Input | After Cleaner v2 | After Semantic Triage & Chunking | Net Engineering Impact |
| :--- | ---: | ---: | ---: | :--- |
| **Characters Sent to LLM** | `1,649,072` | `924,219` (`-43.96%`) | **`824,945`** | **`-49.98%` combined** (peak `2003_-_pnnl.pdf`: **`-64.41%`**) |
| **Skipped Zero-LLM Chunks / Chars** | `0` / `0` | `0` / `0` | **`89` chunks / `105,287` chars** | `11.31%` of `930,524` promoted chars (`GLOSSARY_ONLY` + `BACKGROUND_REFERENCE`) |
| **Prompt-Fit Chunks** | `214` (`8K`, clipped) | `124` (`8K`) | **`355` (`<= 3,400` chars, `0%` clipped)** | `181,208` est. tokens saved by Cleaner v2 alone |
| **Normative Lines Removed** | — | **`0`** | **`0`** | **`100.0%` normative preservation** (`protect_normative_lines=True`) |

---

## 6. Error Taxonomy & Honest Negative / Unexpected Findings

### 6.1 Seven-Category Error Taxonomy (`0` Failures Across `137` Live Records)

Every single one of the 7 standardized error categories (`SCHEMA_DRIFT`, `ALLOY_SYNTAX`, `ALLOY_VACUOUS`, `UNSAT_CONTRADICTION`, `ROUTING_AMBIGUITY`, `PBT_COUNTEREXAMPLE`, `QUOTA_FALLBACK`) logged **`0` failures (`0.0%`)** across all `137` live records in `eval_live_v6_full` (`14` L1 + `48` L2 + `72` L3 + `3` L4).

![7-Category Evaluation Error Taxonomy (eval_live_v6_full: 0 Failures)](./live_release/error_taxonomy_bar.svg)

### 6.2 Negative & Unexpected Findings Reported Transparently

Honoring our Registered Report commitment (*"Negative results will be reported as they are"*), we document four unexpected or negative findings openly:

1. **H4 Formally `REFUTED` Due to Cond B Ceiling Saturation:** On our 12 self-contained greenfield tasks, once multi-line Python codegen prompts and Groq failover were hardened (`ADR-0027`), `gemini-3.1-flash-lite` solved **`24/24` (`100%`)** of Cond B (`single_pass_nl_spec`) trials as well as **`24/24` (`100%`)** of Cond C (`reqhq_full_bundle`) trials—eliminating the Pass@1 gap (`p = 1.0`). Cond C's remaining measurable advantages over Cond B were **zero repair stalls** (`0/24` vs. `8/24` stalled trials), **`+4.56 pp` higher AST mutation score** (`0.6751` vs. `0.6295`, `p = 0.1935`), **cryptographically locked formal proofs** (`24/24` vs. `0/24`), and **#1 Pareto quality (`0.8917`)**. Separating Cond C from Cond B on Pass@1 with strong cloud coders requires harder multi-module or brownfield tasks.
2. **The Cond A "Self-Test Illusion of Correctness":** Cond A (`raw_prd`) failed **`24/24` (`0.0%`)** of the unseen hidden acceptance tests—yet achieved **`1.000`** on its own self-written unit tests and **`0.7572`** AST mutation score, actually *outscoring* Cond C's `0.6751` mutation score (`p = 0.0761`). Because each condition was mutated against its own test suite, an agent writing tautological tests for its own buggy assumptions inflates self-mutation while failing every real specification requirement. This proves why **tamper-locked, spec-derived oracles** (`pbt_lock.sha256`) and a shared cross-condition mutation oracle are essential.
3. **Deterministic `PromptCache` Replay Across `r1 → r2` Replicates (`AUDIT-NOTE-002`):** While Layer 4 attributed `81` cloud requests (`0` L1 + `12` L2 + `69` L3), `.reqhq_sessions_v6/quota_ledger.db` (SHA-256 `b8662b5c...`) recorded **`49` live uncached HTTP calls** (`45` Gemini `87,977` tokens + `4` Groq `12,574` tokens = `100,551` tokens, `0` cooldowns). Auditing `.reqhq_sessions_v6/prompt_cache.db` (SHA-256 `6e91a952...`, `36` hits / `443` misses: `18` Gemini, `2` Groq, `16` Ollama) confirms that at `temperature=0.0`, `20` of `69` Layer 3 cloud completions replayed cached `r1` outputs on identical `r2` prompts (`12/12` Cond C, `11/12` Cond B, and `7/12` Cond A tasks yielded identical `r1`/`r2` scores). Thus `r2` validates deterministic repeatability rather than independent stochastic draws.
4. **Converged Layer 1 Budget-Ranking Trade-Off on `promise-nfr-proj-05` & `proj-14`:** In converged Layer 1, `promise-nfr-proj-05` (`17` Qs) and `promise-nfr-proj-14` (`18` Qs) scored **`0.0000`** iterative recall, even though the unranked `full_5_critics` ablation recovered **`1.0000`** (`237` findings) on `proj-05` and **`0.8000`** (`54` findings) on `proj-14`. On dense NFR catalogs, top-K question ranking spent the question budget on lower-overlap boilerplate before reaching the stripped gold clauses—highlighting a concrete ranking improvement opportunity for future work.

---

## 7. Threats to Validity, Brownfield Readiness & Reproducibility

### 7.1 Threats to Validity
- **Construct Validity:** (1) `FrozenOracleSimulator` answers strictly from stripped gold clauses and is more cooperative than real stakeholders; the optional classmate human study was not conducted. (2) Layer 3 `ASTMutantEngine` evaluated each condition against its own test suite (exposing Cond A's self-test mutation inflation); a shared cross-condition mutation oracle is planned next. (3) Layer 1 all-cloud F1 parity compares structured local outputs against estimated all-cloud request/token baselines.
- **Internal Validity:** `PromptCache` replayed deterministic `r1` completions on `r2` (`20` cloud cache hits), so `r1`/`r2` pairs reflect deterministic repeatability across `12` unique tasks rather than `24` independent stochastic draws. Adding a `--no-cache-replicates` option with non-zero temperature is recommended for future stochastic variance testing.
- **External Validity:** Every reported experiment strictly obeyed the **dev-split-only** protocol (`18` PURE test docs and `4` PROMISE NFR test projects / `185` rows remain untouched). Layer 2 (`48` cases) and Layer 3 (`12` tasks) use fresh curated greenfield benchmarks to avoid LLM pretraining leakage; industrial brownfield repositories remain future validation.

### 7.2 Brownfield Readiness (`SystemContextBase`, `ADR-0006`)
Although Phases 1–5 target greenfield specification refinement, `reqhq` v2 embeds a zero-breakage brownfield seam from Day 1 in `src/reqhq/schemas/system_context.py` (`ADR-0006`). Its `SystemContext` Protocol, `SystemContextBase` ABC, and `BrownfieldArtifactRef` reserve structured slots for `ARCHITECTURE.md`, static AST public API graphs, legacy Alloy `.als` invariants, and archived ADRs (`docs/adr/archive/`). Currently sessions inject `GreenfieldEmptyContext` (`is_empty() == True`, `extra="forbid"`); plugging in a future `BrownfieldRepoContext` requires zero changes to core schemas, `SessionEventLog`, or CLI pipelines.

### 7.3 Explicit Non-Claims & Earlier Intermediate Runs (`do_not_claim`)
To keep this report focused cleanly on our single complete `VERIFIED_LIVE` study (`eval_live_v6_full` + `eval_live_v6_ablate` + `eval_cleaner_trial`), all earlier, partial, or quarantined runs are **explicitly excluded from primary claims**:

| Excluded / Earlier Artifact | Status | Plain-English Reason for Exclusion |
| :--- | :--- | :--- |
| `eval_live_v2/` | `EARLIER_SMALLER_PILOT` | Earlier Phase 5 canonical pilot (`n=3` L1, `16` L2, `6` L3 tasks / `36` trials, `72.1 MB` RAM); superseded in scale and statistical power by `eval_live_v6_full` (`14` L1, `48` L2, `12` L3 tasks / `72` trials). |
| `eval_live_full/` | `PRE_FIX_DEBUGGING_RUN` | Pre-`DEF-P5-001..004` relative-path & quota-telemetry debugging run (`72` false errors); used only to diagnose and verify fixes. |
| `eval_live_v3_full/` & `eval_live_v4_full/` | `SUPERSEDED_PRE_ADR0027` | Intermediate scaling runs prior to `ADR-0027` (retired Groq `HTTP 404` / single-line syntax collapse). |
| `eval_live_v5_full/` | `QUARANTINED_DRY_RUN_UNSCORED` | Incomplete `replicates=1` (`36/72` L3 trials) fail-closed quarantined; its RAM reading is excluded (`v6` audited peak RAM is **`75.6 MB`** [`75.645 MB`]). |
| `eval_live_v4_ablate/` | `PARTIAL_1_OF_98` | Interrupted `1/98` pre-memoization run; superseded by complete `98/98` `eval_live_v6_ablate/`. |
| `eval_live_corpus_pure61/` & `eval_live_v4_corpus_pure61/` | `PARTIAL_6_OF_61_AND_EMPTY` | Only `6/61` and `0/61` docs completed; **no completed 61-doc PURE live corpus benchmark is claimed**. |
| `eval_live_stageA_l1_promise/` | `INTERMEDIATE_STAGE_A_ONLY` | Intermediate Layer 1+4 check (`57.6%` recall); superseded by `eval_live_v6_full/` (`67.06%`). |
| `--mock` / `MockCodingAgent` runs | `MOCK_QUARANTINED` | Offline CI plumbing only; rejected fail-closed by `MockRunQuarantineError`. |
| `data/frozen/pure/test/` & `promise_nfr/test/` | `HELD_OUT_UNTOUCHED` | `18` PURE docs & `4` PROMISE projects (`185` rows) strictly untouched; **no test-split scores claimed**. |
| Classmate human user study | `NOT_CONDUCTED_FUTURE_WORK` | Optional proposal item not executed (`FrozenOracleSimulator` used instead). |
| Hosted Render demo (`reqhq.onrender.com`) | `HOSTED_APP_LIVE_GEMINI_NOT_A_BENCHMARK` | Product front end over the v1 `src/specpipe/` pipeline, now calling free-tier Gemini live (see Section 8). Not a measurement of the v2 pipeline. Builds before 30 Nov ran in deterministic mock mode only, and the earlier URL agentic-specification-refinement.onrender.com served the legacy UI. |

### 7.4 Reproducibility & Cryptographic SHA-256 Provenance

```powershell
# 1. Shared encrypted DPAPI vault & live Java 21 / Alloy 6.2 environment (PowerShell)
$jdk = Get-ChildItem "C:\Program Files\Eclipse Adoptium" -Directory | Select-Object -First 1 -ExpandProperty FullName
if ($jdk) { $env:PATH = "$jdk\bin;$env:PATH" }
$env:REQHQ_VAULT_PATH = ".reqhq_sessions/credentials.vault.enc"
$env:REQHQ_ALLOY_JAR_PATH = "C:/tools/alloy/org.alloytools.alloy.dist.jar"

# 2. Complete VERIFIED_LIVE Evaluation (137 records: 14 L1 + 48 L2 + 72 L3 + 3 L4)
.venv/Scripts/python.exe -m reqhq.cli eval run `
  --mode live --layers 1,2,3,4 --split dev --include-promise `
  --cross-domain-suite extended --coding-suite extended `
  --replicates 2 --seed 42 `
  --sessions-dir .reqhq_sessions_v6 --out eval_live_v6_full

# 3. Fail-Closed Analysis, Report Generation, Packaging & Cryptographic Verification
.venv/Scripts/python.exe -m reqhq.cli eval analyze --in eval_live_v6_full --out eval_live_v6_full/analysis --strict-live
.venv/Scripts/python.exe -m reqhq.cli eval report --in eval_live_v6_full/analysis --out eval_live_v6_full/report --format both
.venv/Scripts/python.exe -m reqhq.cli eval package --in eval_live_v6_full --out release_bundle_live_v6_full
.venv/Scripts/python.exe -m reqhq.cli eval verify-bundle release_bundle_live_v6_full/artifacts_manifest.json

# 4. Live Proposal B3 & Leave-One-Critic-Out Ablations (98 records, 100% local Ollama)
.venv/Scripts/python.exe -m reqhq.cli eval ablate `
  --out eval_live_v6_ablate --mode live --split dev --include-promise --seed 42 `
  --sessions-dir .reqhq_sessions_v6

# 5. Full Regression + Coverage + Live Alloy 6.2 Gate (605 passed, 2 platform skips on the merged submission branch, Linux; 100% line coverage as measured on the team's Windows 11 machine)
.venv/Scripts/python.exe -m pytest tests/test_app.py tests/test_llm_retry.py tests/test_match_rubric.py tests/test_merge_verdicts.py tests/test_metrics.py tests/test_pipeline.py -q
if ($LASTEXITCODE -eq 0) {
  .venv/Scripts/python.exe -m pytest tests/reqhq --ignore=tests/reqhq/system -W error::hypothesis.errors.HypothesisWarning -W error::pytest.PytestUnknownMarkWarning --cov=src/reqhq --cov-report=term-missing -q
}
if ($LASTEXITCODE -eq 0) {
  .venv/Scripts/python.exe -m pytest tests/reqhq/system -m "alloy_live" -W error::hypothesis.errors.HypothesisWarning -W error::pytest.PytestUnknownMarkWarning -q
}
```

| Release Bundle / Provenance Artifact | Scope | SHA-256 Digest |
| :--- | :--- | :--- |
| `release_bundle_live_v6_full/artifacts_manifest.json` | `16/16` verified (`eval_live_v6_full`, `137` rec) | `3b1c74128b1f3043eb6cb628be80e5a61a3b9f531ddcb6fa3d87e4b782c8d125` |
| `eval_live_v6_full/analysis/analysis_summary.json` | Primary statistical summary (`VERIFIED_LIVE`) | `81f857d8f7a0fdfba9ae4f7233e9c845bde9ca296eba0ee89d2626c94687b040` |
| `eval_live_v6_full/layer3_harness/results.csv` | `72` Layer 3 live trials (`12` tasks × 3 × 2) | `e381f96b06a912d6b3743fa37b62e20e53366c4885bf0f71b2174b749a9e4192` |
| `eval_live_v6_ablate/ablation_summary.json` | `98/98` live Proposal B3 + critic ablations | `b4000f4874f8d34881ad19fcaa786b93a23e7a77eb8a9a4bcf64309517ce3232` |
| `eval_cleaner_trial/batch_summary.json` | `15` PURE dev Cleaner v2 + semantic chunking | `d1e79b03512eb736d1e206dbe68c4053fec04837f9f642198d76a6eafdfc6365` |
| `data/frozen/pure/FREEZE.json` | Frozen PURE split manifest (`61` dev / `18` test) | `44c8e018a73b3fe93be5c77f8dfbd936d73edb5c8540fa02e0b8d220b4001a43` |
| `data/frozen/promise_nfr/FREEZE.json` | Frozen PROMISE NFR manifest (`11` dev / `4` test) | `0f774dc8452817f2e73226afa0bb589930e55cc258238d29d685f8f564f2bff4` |
| `data/benchmarks/cross_domain/cases_extended.json` | `48` extended cross-domain cases (`8` domains) | `00b39f65c2190e8f0d1a242d4d7b6881c78b2e6da9243f99a1cd764ae8c87456` |

## 8. Hosted Product Layer (30 Nov 2026 Update): Live Model, User Journey, Mobile Layout

This section describes the web app I turned into a product on 30 Nov 2026. It is a product and usability update, not an experiment. None of the numbers in Sections 1 to 7 come from it, and I did not run a usability study.

**What the hosted app runs.** `app.py` is a Streamlit front end over the earlier `src/specpipe/` pipeline (draft, three critics for security, architecture and performance, then questions for the user). It does not run the `reqhq` v2 pipeline (Alloy verification, tamper-locked guardrails) that Sections 3 to 5 evaluate. The two are separate code paths, and the v2 results should not be read as measurements of the hosted app.

**Live model.** The hosted service at https://reqhq.onrender.com now calls a real model: Gemini (`gemini-3.1-flash-lite`) on a free-tier AI Studio key stored as a Render environment variable, never in the repository. The app banner reads "Model mode: Gemini". In one live check on 30 Nov the full pipeline finished in about 18 seconds and the model wrote the questions. This is a single observation, not a latency benchmark. I could not verify the billing status of the key, so I treat it as free tier. A per-session cap of 10 real-model runs protects the quota. Without a key the app runs a labelled deterministic demo mode, and after a model error the user can retry or continue in demo mode.

**User journey.** `docs/USER_JOURNEY.md` maps seven stages (arrive, describe, wait, review and answer, check the spec, export, come back) to the screen element that serves each one, and lists the failure paths. Changes made from it:
- a first-run "Try it with an example" button on the empty input screen;
- a product name taken from the PRD heading or a short first line when the user leaves the default;
- a readiness banner ("Complete: every line is traced and confirmed", or the number of open items), source filter and text search on the result;
- a button to accept the critics' suggested wording for one question or all of them, with no repeated wording when a suggestion is kept;
- downloads as HTML, Markdown, JSON (which can be loaded again later) and a traceability CSV;
- recent specs for the session in the sidebar. History is kept per session only: saving it on the server would mix users' descriptions on a public free instance.

**Mobile layout.** I checked the live app in a 390 px wide frame: the input, questions, result and the four download buttons are reachable, and buttons now span the content width (the Analyze button measured 71 px before the fix and 348 to 356 px after). These are DOM measurements and screenshots from my own checks, not a device test across phones.

**Tests.** `tests/test_app.py` has 30 tests covering the app logic added above. The full suite on the submission branch is 605 passed, 2 skipped, 607 collected on Linux. These counts were re-measured on 30 Nov and are separate from the team's Windows-only coverage claim.

### 8.1 Local-First v2 Streamlit Workbench (`reqhq_app.py`, 1 Dec 2026 Update, `ADR-0029`)

To enable live interactive demos and local testing of the **full `reqhq` v2 pipeline** without modifying legacy `app.py` or `src/specpipe/` (`ADR-0002`), we added a decoupled local-first browser workbench consisting of [`reqhq_app.py`](../../reqhq_app.py) and its zero-Streamlit orchestration backend [`src/reqhq/ui/v2_workbench.py`](../../src/reqhq/ui/v2_workbench.py):

- **Local-First by Default:** Runs local Ollama (`qwen3:4b`) first on `TIER_0` hardware, reads optional Gemini/Groq failover keys in memory from the encrypted `.reqhq_sessions/credentials.vault.enc` vault (zero plaintext `.streamlit/secrets.toml` required), and exposes explicit **Local-First**, **Strict Local (0 Cloud)**, and **Offline Demo (Instant Mock)** modes alongside live `TrackedProviderRouter` local-vs-cloud call telemetry.
- **Full 5-Stage Wizard:** Guides users through PRD paste or `.txt`/`.md`/`.pdf`/`.docx` upload → 5 sequential local critics & delta-only Q&A → Socio-Technical Triage (`SOFTWARE`/`PROCESS`/`TRAINING`/`HYBRID`) + target ADRs → live **Alloy 6.2 + Vacuity Gate** (with transparent mock fallback when Java/JAR is absent) → SHA-256 tamper-locked (`pbt_lock.sha256`) Pydantic + Hypothesis bundle explorer and one-click `.zip` download.
- **Verification:** Covered by `tests/reqhq/test_ui_v2_workbench.py` (`100.00%` line coverage across `src/reqhq/ui/`, deterministic Hypothesis PBTs, and an automated 3-screen Streamlit `AppTest` walkthrough). Like Section 8 above, this is a usability/demo interface and not part of the empirical benchmarks in Sections 1–7.

---

*Overleaf LaTeX Tables:* See companion [`tables_latex.tex`](./tables_latex.tex) (`\usepackage{booktabs}`).  
*Standalone Print-to-PDF HTML Edition:* See companion [`FINAL_REPORT.html`](./FINAL_REPORT.html) with all four `eval_live_v6_full/analysis/*.svg` charts inlined verbatim.
