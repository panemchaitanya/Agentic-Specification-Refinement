# ReqHQ v2 Ground-Truth Evidence Summary

> **Single Source of Truth for `@report-writer` & `@deck-designer`.**
> All figures below are extracted programmatically from raw logs, SQLite ledgers, and SHA-256 release manifests in [`EVIDENCE_LEDGER.json`](./EVIDENCE_LEDGER.json) under the **STRICT DEV-SPLIT-ONLY** discipline (`data/frozen/*/test/` untouched).

---

## 1. Metadata, Hardware, Software & Governance Snapshot

| Dimension | Verified Ground-Truth Value |
| :--- | :--- |
| **Team / Course** | Team ReqHQ (`req-hq`) — CS6.403 Autonomous Software Engineering, IIIT Hyderabad, Monsoon 2026 |
| **Authors** | Panem Chaitanya Pavan Kumar (`2025204023`), Anjali Yadav (`2025204015`), Anshul Agrawal (`2025901015`) |
| **Repository / Branch** | `https://github.com/panemchaitanya/Agentic-Specification-Refinement` (`docs/final-report-and-presentation`, HEAD `b3dcec2`) |
| **Hardware (`TIER_0`)** | Windows 11, AMD Radeon(TM) 660M (`2.0 GB` VRAM via `directml-dxgi`), `13.35 GB` RAM, `12` CPU cores |
| **Software Stack** | Python `3.15.0`, Ollama (`qwen3:4b` `Q4_K_M` / `phi4-mini`), Gemini (`gemini-3.1-flash-lite`), Groq (`openai/gpt-oss-20b`), Eclipse Temurin JRE `21.0.13.1` + Alloy `6.2` |
| **Nygard ADR Ledger** | **`27` total ADRs** (`24` active, `3` archived: `ADR-0003`→`0023`, `ADR-0020` deprecated, `ADR-0021`→`0022`). `ADR-0001..0023` cover core v2; `ADR-0024..0027` cover large-scale eval, Cleaner v2, Semantic Chunker & runtime/ablation hardening. |
| **Verification Gate** | **`14,334` statements** across `99` `src/reqhq/` modules (exact reproduction); `100.00%` line coverage as measured on the team's Windows 11 machine (independent Linux re-measurement: `99.80%`, the `29` missed lines all Windows-only paths); **`605` passing, `2` skipped, `0` failed** (`607` collected on the merged submission branch, Linux + Java 21 + Alloy 6.2; the skips are the Windows-DPAPI vault test and the live-Ollama system test). |

> **Audit Correction (`AUDIT-NOTE-001`):** Raw `eval_live_v6_full/layer4_telemetry.jsonl` records **`peak_ram_mb = 75.645 MB` (`75.6 MB`)**, NOT `69.7 MB` (which came from quarantined `eval_live_v5_full` at `69.734 MB`). Canonical `eval_live_v2/layer4_telemetry.jsonl` records **`72.141 MB` (`72.1 MB`)**. Peak VRAM is **`1,331.2 MB` (`1.33 GB`)** in both runs.

---

## 2. Datasets & Suites (Strictly Dev-Split Only)

| Dataset / Benchmark | Total Size | Dev / Active Split Used | Held-Out / Untouched | Provenance SHA-256 (prefix) |
| :--- | :--- | :--- | :--- | :--- |
| **PURE** (`data/frozen/pure/FREEZE.json`) | `79` docs | `61` dev docs (`3` FROZEN gold: `cctns`, `gamma_j`, `dii`; `88` reqs) | `18` test docs **(UNTOUCHED)** | `44c8e018a73b...` |
| **PROMISE NFR** (`data/frozen/promise_nfr/FREEZE.json`) | `625` parsed (`622` unique, `15` projects) | `11` dev projects (`437` labeled rows) | `4` test projects / `185` rows **(UNTOUCHED)** | `0f774dc84528...` |
| **Cross-Domain Canonical** (`cases.json`) | `16` cases (`4` domains) | `8` one-liners + `8` multi-paragraph (`v2` pilot) | — | `2ffaecd92e80...` |
| **Cross-Domain Extended** (`cases_extended.json`) | `48` cases (`8` domains) | `24` one-liners + `24` multi-paragraph (`v6` primary) | — | `00b39f65c219...` |
| **Layer 3 Coding Suites** | `6` canonical / `12` extended tasks | `36` trials (`v2`) / `72` trials (`v6`), 3 conds × 2 reps | Unseen hidden acceptance tests | Verified zero-leakage PBT |

---

## 3. ReqHQ v1 Registered Report & Pilot Baseline (`src/specpipe/`, `eval/runs/`)

- **Pre-registered Proposal (`docs/Project_Proposal_ReqHQ.pdf`, SHA-256 `06c5df6a...`):**
  - **v1 H1:** Full pipeline (without human input) has higher NFR recall than a single LLM, precision drop `<= 0.03`.
  - **v1 H2:** SLM critics within `0.05` NFR F1 of LLM critics at much lower token cost and latency.
  - **v1 H3:** Targeted questioning reaches `>= 95%` completeness of ask-everything review with `>= 50%` fewer questions.
  - **Baselines:** `B1` single LLM, `B2` orchestrator + LLM critics, `B3` pipeline without human input, `B4` ask-everything review + leave-one-critic-out ablations. Pledge: *"Negative results will be reported as they are."*
- **v1 Bounded-Dev Pilot (`DEV-bounded-20261107T083218Z-scores.json`, `n=3` FROZEN docs / `58` excluded, `120K`-char prefix, `audited=false`):**
  - **`B1`:** Mean P=`0.6884`, R=`0.4886`, F1=`0.5666` (`cctns` 0.583, `gamma_j` 0.739, `dii` 0.377).
  - **`B2`:** Mean P=`0.1889`, R=`0.2257`, F1=`0.1988` (`cctns` 0.047, `gamma_j` 0.441, `dii` 0.109).
  - **`B3`:** Mean P=`0.1690`, R=`0.1857`, F1=`0.1709` (`cctns` 0.047, `gamma_j` 0.357, `dii` 0.109).
- **Documented v1 Bottlenecks Driving v2 Redesign:**
  1. **Free-tier 500 RPD quota exhaustion (`PREGEN-20261106-manifest.json`):** Halted cleanly (`status: "paused (budget)"`) after **`43/61`** PURE dev docs (`18/61` unwritten), blocking rubric scoring.
  2. **120K-char prefix truncation:** **`18/61`** PURE dev docs exceeded `120,000` chars (eliminated to `0%` truncation in v2).
  3. **Two-model cross-check (`crosscheck_shared8.json`):** Across `8` shared docs (`207` vs `261` suggestions), `99` greedy matches achieved `94.9%` kind agreement (`47.8%` coverage of Model A).
  4. **Stage 3 NFR training pilot (`ReqHQ_MidSubmissionReport.pdf`):** TF-IDF+LR `0.744` acc / `0.679` macro-F1; DistilBERT GPU sweep best `0.826` acc / `0.782` macro-F1 (unpreserved), unseeded variance (`0.782` / `0.7571` / `0.6489` preserved checkpoint).
  5. **Software-only blind spots:** No Process/Training/Hybrid triage, no formal Alloy checking, no locked PBT guardrails.

---

## 4. Master Hypothesis Verdict Matrix (v1 → v2 `VERIFIED_LIVE`)

| Hypothesis | `eval_live_v6_full` Primary (`VERIFIED_LIVE`, 137 records, 0 errors) | `eval_live_v2` Canonical Pilot (`VERIFIED_LIVE`, 58 records, 18 errors) | Key Stats & Transparent Caveats |
| :--- | :--- | :--- | :--- |
| **v2 H1** *(evolves v1 H1 + H3)*<br>Iterative Gap Elicitation & Question Efficiency | **`SUPPORTED`** (`n=14`): Iter recall **`0.6706`** vs single-pass `0.1268` (`+54.38 pp`); Qs **`15.93`** vs exhaustive `37.50` (**`-57.52%`**); **`0` cloud calls** | **`SUPPORTED`** (`n=3`): Iter recall **`0.7583`** vs `0.1167` (`+64.17 pp`); Qs **`9.00`** vs `29.33` (**`-69.32%`**) | v6 Wilcoxon: recall **`p=0.00122`** (95% CI `[0.351, 0.720]`), Qs **`p=0.00415`** (CI `[-35.71, -9.50]`). v2 had `p=0.25` small-`n` floor. *Caveat:* `FrozenOracleSimulator` is a cooperative upper bound; 2 PROMISE docs (`proj-05`, `proj-14`) had `0.00` converged recall vs `1.00`/`0.80` unranked ablation recall. |
| **v2 H2** *(strengthens v1 H2)*<br>Local-First Parity (`<=0.05` F1) & `>=80%` Cloud Reduction | **`SUPPORTED`**: F1 parity **`0.2196` vs `0.2196`** (`diff=0.0000`); Cloud reqs **`81/1,190` (`-93.19%`)**; Cloud tokens **`164,522/968,208` (`-83.01%`)**; `84.30%` local steps; **`75.6 MB`** peak RAM | **`REFUTED`**: F1 parity `0.2584` vs `0.2584`; Cloud reqs `65/410` (`-84.15%`, pass); Cloud tokens `111,046/479,368` (**`-76.83%`**, missed `>=80%` by `3.17 pp`); **`72.1 MB`** peak RAM | v6 passed **both** request (`93.19%`) and token (`83.01%`) gates (`p=1.0`, CI `[0, 0]`). *Caveat:* `.reqhq_sessions_v6/quota_ledger.db` logged **`49` live uncached HTTP calls** (`45` Gemini + `4` Groq, `100,551` tokens, `0` cooldowns); `20` of `69` attributed L3 cloud completions hit `PromptCache` on deterministic `r2`. |
| **v2 H3** *(new formal + socio-tech)*<br>Alloy 6.2 Verification & Socio-Technical Routing | **`SUPPORTED`** (`n=48`, 8 domains): Route acc **`100%`** (`kappa=1.00`); Alloy caught **`48/48`** vs LLM-only `24/48` (`0/24` one-liners, `24/24` multi-para); ADR rubric **`1.000`** vs `0.250`; **`0` Alloy errors** | **`SUPPORTED`** (`n=16`, 4 domains): Route acc **`100%`** (`kappa=1.00`); Alloy **`16/16`** vs LLM-only `8/16`; ADR rubric **`1.000`** vs `0.250` | v6 exact McNemar **`p=1.19e-7`** (`b=24, c=0`), rubric Wilcoxon **`p=4.44e-12`** (CI `[0.75, 0.75]`). v2 McNemar `p=0.00781`, rubric `p=7.17e-5`. |
| **v2 H4** *(new downstream codegen)*<br>Cond C > Cond A & Cond C > Cond B | **`REFUTED`** *(formal all-3-metric gate)* (`n=72` trials / `24` pairs): Pass@1 **C `1.000` (`24/24`)** vs **B `1.000` (`24/24`)** vs **A `0.000` (`0/24`)**; Stalls **C `0/24`** vs B `8/24` vs A `21` (`20/24`); Mut **C `0.6751`** vs B `0.6295` vs A `0.7572` *(self-tests)*; Pareto **C `0.8917` (#1)** | **`REFUTED`** *(formal gate due to Cond A self-tests)* (`n=36` / `12` pairs): Pass@1 **C `1.000` (`12/12`)** beat **BOTH A `0.000` (`0/12`, `p=0.00049`) AND B `0.250` (`3/12`, `p=0.00391`)**; PBT C `1.00` vs B `0.25` (`p=0.00391`); Mut C `0.7212` vs B `0.1618` (`p=0.00439`); Stalls C `6` vs B `27` | v6 C>A Pass@1 **`p=1.19e-7`**, C vs B `p=1.0` *(Cond B 100% ceiling saturation)*; Mut C vs B `+0.0456` (`p=0.1935`), C vs A `-0.0821` (`p=0.0761`). *Caveats:* (1) Cond A self-test mutation inflation on `0%`-passing code; (2) `PromptCache` replayed deterministic `r1`→`r2` on `12/12` Cond C, `11/12` Cond B, `7/12` Cond A tasks. |

---

## 5. Primary `eval_live_v6_full` Layer 3 & Layer 4 Quick Reference

### Layer 3 Conditions (`72` Live Trials = `12` Tasks × `3` Conditions × `2` Replicates)
- **Provider completions across `72` trial logs (`101` total):** `32` Ollama (`qwen3:4b`), `63` Gemini (`gemini-3.1-flash-lite`), `6` Groq (`openai/gpt-oss-20b`), `0` cooldowns, `0` errors.
  - Cond A (`raw_prd`): `22` Ollama, `22` Gemini, `1` Groq (`23` cloud reqs, `33,466` tokens)
  - Cond B (`single_pass_nl_spec`): `10` Ollama, `21` Gemini, `1` Groq (`22` cloud reqs, `31,332` tokens)
  - Cond C (`reqhq_full_bundle`): `0` Ollama, `20` Gemini, `4` Groq (`24` cloud reqs, `91,324` tokens)
- **Zero-error 7-category taxonomy across all `137` records (`14 + 48 + 72 + 3`):** `0` failures in every category (`SCHEMA_DRIFT`, `ALLOY_SYNTAX`, `ALLOY_VACUOUS`, `UNSAT_CONTRADICTION`, `ROUTING_AMBIGUITY`, `PBT_COUNTEREXAMPLE`, `QUOTA_FALLBACK`).

| Condition (`v6`, `n=24` each) | Hidden `Pass@1` | PBT Pass Rate | AST Mutation | Total Stalls (Stalled Trials) | Alloy & Lock Verified | Mean Wall Clock | Pareto Composite Quality |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Cond A (`raw_prd`)** | `0/24` (`0.0%`) | `1.000` *(self)* | `0.7572` *(self)* | `21` (`20/24`) | `0/24` | `90.96s` | `0.5857` *(off cost frontier)* |
| **Cond B (`single_pass_nl_spec`)** | `24/24` (`100.0%`) | `1.000` | `0.6295` | `8` (`8/24`) | `0/24` | `125.62s` | `0.8765` *(on frontier)* |
| **Cond C (`reqhq_full_bundle`)** | **`24/24` (`100.0%`)** | **`1.000` (locked)** | **`0.6751`** | **`0` (`0/24`)** | **`24/24`** | `126.58s` | **`0.8917` (#1, on frontier)** |

### Layer 4 Telemetry (`eval_live_v6_full/layer4_telemetry.jsonl`)
| Stage | Total Steps | Local-Only (%) | Cloud Reqs / Baseline (`% Red.`) | Cloud Tokens / Baseline (`% Red.`) | Wall Time | Peak RAM / VRAM |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `layer1_elicitation` (`n=14`) | `223` | `223` (`100.0%`) | `0 / 446` (`100.00%`) | `0 / 276,520` (`100.00%`) | `870.44s` | `75.6 MB` / `1.33 GB` |
| `layer2_cross_domain` (`n=48`) | `96` | `84` (`87.5%`) | `12 / 96` (`87.50%`) | `8,400 / 67,200` (`87.50%`) | `2,780.08s` | `75.6 MB` / `1.33 GB` |
| `layer3_coding_guardrails` (`n=72`) | `216` | `144` (`66.7%`) | `69 / 648` (`89.35%`) | `156,122 / 624,488` (`75.00%`) | `8,235.78s` | `75.6 MB` / `1.33 GB` |
| **Aggregate (Layers 1–4)** | **`535`** | **`451` (`84.30%`)** | **`81 / 1,190` (`93.19%`)** | **`164,522 / 968,208` (`83.01%`)** | **`11,886.30s`** | **`75.6 MB` / `1.33 GB`** |

---

## 6. Live Proposal `B3` & Leave-One-Critic-Out Ablations (`eval_live_v6_ablate`)

**Provenance:** `98/98` live records (`14` dev projects × `7` arms), **`100%` local Ollama (`0` cloud requests, `0` cloud tokens)**; `ablation_summary.json` SHA-256 `b4000f48...`, `ablation_records.jsonl` SHA-256 `c93b9099...`.

| Arm | Active Critics | Mean Findings (`Blocker/Major`) | Mean Qs Asked | Mean Gap Recall | $\Delta$ Recall vs. Full | Mean Raw F1 | Unique Recall Drops Observed |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`full_5_critics`** | 5 | `117.43` (`98.64`) | `117.43` | **`94.29%`** | `0.00%` | `0.0806` | `11/14` projects hit `100%` recall |
| **`b3_no_human` (Proposal B3)** | 5 | `117.43` (`98.64`) | **`0.00`** | **`0.00%`** | **`-94.29%`** | `0.0000` | Zero gap recovery on all `14/14` projects |
| `minus_logical` | 4 | `97.21` (`84.14`) | `97.21` | `91.55%` | **`-2.74%`** | `0.0908` | `proj-02` (`-0.0833`), `proj-14` (`-0.2000`), `dii` (`-0.1000`) |
| `minus_functional` | 4 | `93.43` (`82.29`) | `93.43` | `93.10%` | **`-1.19%`** | `0.1042` | `proj-13` (`-0.1667`) |
| `minus_process` | 4 | `92.43` (`73.93`) | `92.43` | `93.10%` | **`-1.19%`** | `0.0984` | `proj-13` (`-0.1667`) |
| `minus_nfr` | 4 | `94.36` (`80.14`) | `94.36` | `94.29%` | `0.00%` | `0.0993` | Trims `-23.07` findings/doc, raises raw F1 |
| `minus_training` | 4 | `92.29` (`74.07`) | `92.29` | `94.29%` | `0.00%` | `0.1009` | Trims `-25.14` findings/doc, raises raw F1 |

*Note on the `b3_no_human` row:* those numbers record the run as executed, but the arm was mis-scored by construction: it never posed its questions to the oracle, so gap recall was `0` regardless of requirement content (fixed in `6d7bd09`, `docs/eval_validity_notes.md` §5). The rescored live seed-42 run shows `b3_no_human` at **`90.75%`** mean gap recall vs. the full arm's **`83.62%`** (`eval/runs/v2_ablate_local_strict_s42/`).

---

## 7. Pre-LLM Deterministic Cleaner v2 & Semantic Chunking Trial (`eval_cleaner_trial/`)

**Provenance:** `15` size-stratified PURE `dev` SRS documents (`10.7 KB` to `456.9 KB`), `batch_summary.json` SHA-256 `d1e79b03...`, `15` `.audit.json` + `15` `.semantic.json` files.

| Metric (`n=15` PURE dev docs) | Raw Input | After Cleaner v2 | After Semantic Triage & Chunking | Net Impact |
| :--- | ---: | ---: | ---: | :--- |
| **Characters Sent to LLM** | `1,649,072` | `924,219` (`-43.96%`) | **`824,945`** | **`-49.98%` combined** (peak `2003_-_pnnl.pdf`: **`-64.41%`**) |
| **Skipped Zero-LLM Chunks / Chars** | `0` / `0` | `0` / `0` | **`89` chunks / `105,287` chars** | `11.31%` of `930,524` heading-promoted chars (`GLOSSARY_ONLY` + `BACKGROUND_REFERENCE`) |
| **Prompt-Fit Chunks** | `214` (`8K`, tail-clipped) | `124` (`8K`) | **`355` (`<=3,400` chars, `0%` clipped)** | `181,208` est. tokens saved by Cleaner v2 alone |
| **Normative Lines Removed** | — | **`0`** | **`0`** | **`100%` normative preservation** (`protect_normative_lines=True`) |

---

## 8. Phase 5 Debugging Before/After Provenance (NOT a Primary Claim)

Comparing pre-fix `eval_live_full/` vs. post-fix canonical `eval_live_v2/` (`DEF-P5-001..004`, `ADR-0022 v2`):
- Layer 2 runtime: `93.01s` → **`31.78s`** (`2.9×` faster, `DEF-P5-001`).
- Layer 3 runtime: `2,872.78s` (`47.9 min`) → **`1,645.35s`** (`27.4 min`, `-42.7%`, `DEF-P5-003`).
- Cond C locked `pbt_pass_rate`: `0.00` (exit code 4) → **`1.00` (`12/12`)**; Cond C Pareto quality: `0.5866` → **`0.9071`**; Cond C mean stalls: `2.92` → **`0.50`**; Total taxonomy errors: `72` → **`18`** (`0` in Cond C).
- Cloud request reduction: `49.88%` → **`84.15%`**; Cloud token reduction: `45.79%` → **`76.83%`** (`DEF-P5-004`).

---

## 9. Existing Visual Assets Available for Report & Slide Deck

- **Identical `v6` Empirical SVGs** (byte-for-byte identical in `docs/final_report/live_release/`, `eval_live_v6_full/analysis/`, and `eval_live_v6_full/report/`):
  - `cond_abc_comparison.svg` (`37cdf46b...`), `pareto_quality_vs_cloud_cost.svg` (`95746522...`), `pareto_quality_vs_latency.svg` (`46b0b302...`), `error_taxonomy_bar.svg` (`5dd76fa0...`).
- **Architecture Diagrams** (in `docs/final_report/live_release/`):
  - `fig_decomposition_flow.png`, `fig_5_critics_delta_loop.png`, `fig_cond_abc_experiment.png`.
- **Canonical `v2` Pilot SVGs** (in `eval_live_v2/analysis/`): same 4 SVG filenames reflecting the 6-task canonical pilot where Cond C beat Cond B `100%` vs `25%`.

---

## 10. Strict `DO NOT CLAIM` Guardrails

1. **`eval_live_full/`** — Pre-fix debugging baseline (`DEF-P5-001..004`); cite ONLY for before/after engineering lessons.
2. **`eval_live_v3_full/` & `eval_live_v4_full/`** — Superseded pre-`ADR-0027` runs (`104` and `222` errors; retired Groq model / single-line syntax collapse).
3. **`eval_live_v5_full/`** — Fail-closed quarantined as `DRY_RUN_UNSCORED` (`36/72` L3 trials); also the source of the stale `69.7 MB` RAM figure (**do NOT cite `69.7 MB` for `v6`—use `75.6 MB`**).
4. **`eval_live_v4_ablate/`** — Partial `1/98` pre-memoization run; use `eval_live_v6_ablate/` (`98/98`).
5. **`eval_live_corpus_pure61/` (`6/61` docs) & `eval_live_v4_corpus_pure61/` (`0/61`)** — Partial/empty; **do NOT claim a completed 61-doc PURE live corpus benchmark**.
6. **`eval_live_stageA_l1_promise/`** — Intermediate Layer 1+4 check (`57.6%` recall prior to `ADR-0027`); superseded by `eval_live_v6_full/` (`67.06%`).
7. **`--mock` / `MockCodingAgent` / `DRY_RUN_UNSCORED` runs** — CI plumbing only; strictly quarantined.
8. **`data/frozen/pure/test/` (`18` docs) & `data/frozen/promise_nfr/test/` (`4` projects / `185` rows)** — Strictly untouched held-out test split; **never claim test-split scores**.
9. **Classmate human user study** — Optional proposal item; **not conducted** (Layer 1 used `FrozenOracleSimulator`).
10. **Hosted Render demo (`reqhq.onrender.com`)** — Product front end over the v1 `src/specpipe/` pipeline, calling free-tier Gemini live since 30 Nov (see Section 8 of the final report). It is not a benchmark and not a measurement of the v2 pipeline. Earlier builds of this demo (before 30 Nov) ran in deterministic mock mode and were served at the legacy URL agentic-specification-refinement.onrender.com and showed the legacy v1 UI.
