# Team ReqHQ — 5-Minute Class Presentation Speaker Notes

**Course:** CS6.403 Autonomous Software Engineering, IIIT Hyderabad (Monsoon 2026)  
**Team ReqHQ:** Panem Chaitanya Pavan Kumar (`2025204023`), Anjali Yadav (`2025204015`), Anshul Agrawal (`2025901015`)  
**Deck:** [`ReqHQ_Final_Presentation.html`](./ReqHQ_Final_Presentation.html) (8 slides, 16:9 `1280x720`, 300s target at ~136 WPM)  
**Main Delivery Script Word Count:** `679` spoken words (verified strictly within `650–720` words)

---

## Main 5-Minute Delivery Script (Slides 1–8)

### Slide 1 — Title (`0:00–0:15` | 15s | 32 spoken words)

> Hello everyone. We are Team ReqHQ: Chaitanya, Anjali, and Anshul. Today we present `reqhq`, a local-first agentic requirements refinement pipeline that turns ambiguous product requirements into Alloy-verified specifications and tamper-locked property-based tests.

### Slide 2 — The Problem & Pivot (`0:15–0:50` | 35s | 81 spoken words)

> When you hand an ambiguous PRD to a single-pass LLM, it silently guesses missing constraints and assumes every gap is a software feature. Our version-one pilot exposed three real-world walls: cloud-only calls hit Gemini's 500 request-per-day quota at 43 of 61 PURE documents, 18 documents suffered silent 120K-character truncation, and zero-human critics dropped F1 from 0.567 to 0.171. Those failures drove our pivot to `reqhq` v2: local-first routing, deterministic semantic chunking, iterative human questioning, Alloy 6.2 verification, and locked test guardrails.

### Slide 3 — How `reqhq` v2 Works (`0:50–1:30` | 40s | 93 spoken words)

> Here is our five-stage pipeline. Stage 1 cleans noisy PDFs and semantically chunks them, cutting LLM input characters by 50 percent with zero normative loss and zero truncation. Stage 2 runs five specialist critics sequentially on local Ollama `qwen3:4b`, using targeted delta questions with zero cloud calls. Stage 3 routes gaps across Software, Process, Training, or Hybrid categories with Nygard ADRs. Stage 4 verifies state invariants in live Alloy 6.2 with vacuity witnesses. Stage 5 emits strict Pydantic contracts and SHA-256 tamper-locked Hypothesis tests. Escalation to Gemini or Groq happens only when audited.

### Slide 4 — Experimental Setup (`1:30–2:00` | 30s | 72 spoken words)

> Every reported number comes from live, strict dev-split runs—all 18 PURE and 4 PROMISE test projects remain completely untouched. We evaluated 14 dev projects for elicitation, 48 cross-domain scenarios across eight domains for formal verification, and 12 greenfield coding tasks totaling 72 trials across Conditions A, B, and C. All checks use deterministic oracles—live Alloy 6.2, locked Hypothesis tests, AST mutation, and fail-closed mock quarantine—running on a single 2-gigabyte VRAM Windows laptop.

### Slide 5 — Data Slide 1: Elicitation, Routing & Local-First Efficiency (`2:00–2:50` | 50s | 108 spoken words)

> Moving to our empirical results. In Layer 1 across 14 dev projects, iterative delta elicitation raised gap recall from 12.7 percent to 67.1 percent—a 54.4 percentage-point gain at p equals 0.0012—while cutting questions by 57.5 percent using zero cloud calls. Our live Proposal B3 ablation confirms why humans matter: removing questioning drops five-critic recall from 94.3 percent straight to zero. In Layer 2 across 48 cases, live Alloy 6.2 caught 48 of 48 contradictions versus 24 of 48 for LLM-only review, achieving 100 percent routing accuracy. Across all layers, local-first routing cut cloud requests by 93.2 percent and tokens by 83.0 percent within 75.6 megabytes of Python RAM.

### Slide 6 — Data Slide 2: Formal Alloy 6 & Downstream Coding (`2:50–3:40` | 50s | 115 spoken words)

> Now look at downstream code generation across 72 live trials comparing raw PRDs in Condition A, single-pass prose specs in Condition B, and full `reqhq` bundles in Condition C. Condition A failed every single hidden acceptance test—zero of 24—stalling on 83 percent of trials. With our improved prompts, Condition B reached 100 percent Pass@1 on these tasks, yet still stalled on 8 of 24 trials with zero formal proofs. Condition C matched 100 percent Pass@1 with zero stalls, 100 percent Alloy and SHA-256 lock verification, higher mutation score than B at 0.68 versus 0.63, and ranked number one on Pareto quality. In our canonical v2 pilot, Condition C beat B 100 percent to 25 percent.

### Slide 7 — Answering the Research Questions (`3:40–4:25` | 45s | 96 spoken words)

> Summarizing our hypothesis scoreboard honestly: three of four v2 hypotheses are statistically supported—H1 on iterative recall and question efficiency, H2 on local-first parity with over 80 percent cloud savings, and H3 on Alloy contradiction detection and socio-technical routing. H4 is formally marked refuted because our strict all-three-metric gate required beating both A and B everywhere: Condition B saturated at 100 percent Pass@1, while Condition A showed a self-test mutation illusion of 0.76 despite failing every hidden test. We also note three clear limits: strict dev-split scope, an extractive simulated oracle, and deterministic PromptCache replay across replicates.

### Slide 8 — Key Takeaways & Reproducibility (`4:25–5:00` | 35s | 82 spoken words)

> Three takeaways for the class. First, local-first sequential routing scales on modest hardware—cutting cloud calls by 93.2 percent in 75.6 megabytes of RAM. Second, formal Alloy proofs and tamper-locked property tests eliminate coding agent stalls that prose specs leave behind. Third, engineering rigor matters: the codebase has 14,334 statements across 99 modules with full line coverage measured on our Windows machines (an independent Linux re-check measures 99.8 percent, the gap being Windows-only code paths), 605 passing tests with 2 platform skips, 28 Nygard ADRs, and zero errors across 137 live records, packaged in a 16-file SHA-256 verified release bundle on GitHub. Thank you—we welcome your questions.

---

## Backup Q&A (Post-Talk)

### Q1: Why is H4 formally marked `REFUTED` even though Condition C achieved 24/24 Pass@1, 0/24 stalls, and #1 Pareto quality?
- **Answer:** Our automated statistical evaluator enforces a strict pre-registered all-3-metric gate: Condition C had to strictly beat *both* Condition A and Condition B simultaneously on Pass@1, PBT pass rate, and AST mutation score. Two transparent phenomena prevented that strict gate:
  1. **Cond B Ceiling Saturation in `v6`:** After `ADR-0027` multi-line codegen prompting and Gemini/Groq failover, Cond B jumped from `25%` (`3/12` in canonical `v2` pilot, where C beat B at `p=0.0039`) to `100%` (`24/24`) on these 12 greenfield tasks, tying Cond C on Pass@1 (`p=1.0`). Even at ceiling, Cond C eliminated all repair stalls (`0/24` vs `8/24`), raised AST mutation (`0.6751` vs `0.6295`), verified `24/24` Alloy non-vacuity and `pbt_lock.sha256`, and ranked `#1` on Pareto composite quality (`0.8917` vs `0.8765`).
  2. **Cond A Self-Test Illusion:** Cond A failed `24/24` (`0%`) hidden acceptance tests yet scored `1.00` on its own self-written unit tests and `0.7572` self-mutation because `ASTMutantEngine` ran each condition against its own test suite. Evaluating all conditions against a shared cross-condition mutation oracle is our planned next step.

### Q2: Why did you run 5 critics sequentially on local `qwen3:4b` instead of parallel fine-tuned DistilBERT/SLM models from your mid-submission pilot?
- **Answer:** Our Stage 3 mid-submission pilot showed DistilBERT could reach `0.826` accuracy / `0.782` macro-F1 in an unpreserved GPU sweep (with unseeded retrain variance down to `0.6489`), but loading multiple fine-tuned models in parallel thrashed our `TIER_0` laptop's `2.0 GB` VRAM (AMD Radeon 660M). Running five specialist critic roles sequentially on a single quantized Ollama `qwen3:4b` (`Q4_K_M`, with `think=False` to stop reasoning tokens from exhausting `num_predict` under structured output) kept peak GPU VRAM at `1.33 GB` (`66.5%`), peak Python RSS at `75.6 MB`, executed `84.3%` (`451/535`) of steps locally, and cut cloud requests by `93.19%` (`81/1,190`, `49` live uncached HTTP calls, `0` cooldowns).

### Q3: Why were all evaluations restricted to dev splits, and how should we interpret `FrozenOracleSimulator` and `PromptCache` replay?
- **Answer:** We enforced a strict runtime `assert_dev_split_only()` guard so that all `18` PURE test documents and `4` PROMISE NFR test projects (`185` rows) remained completely unopened during architecture iteration, prompt hardening, and ablations—preventing test-set leakage before final external evaluation. We report two methodological caveats openly:
  1. `FrozenOracleSimulator` answers strictly from stripped gold clauses, representing a cooperative extractive upper bound rather than a noisy human stakeholder study (which was optional and not conducted).
  2. At `temperature=0.0`, `PromptCache` deterministically replayed `20` cached cloud completions (`18` Gemini, `2` Groq) from replicate `r1` onto identical `r2` prompts (`12/12` Cond C, `11/12` Cond B, `7/12` Cond A), so replicate pairs measure deterministic repeatability rather than independent stochastic sampling.

## Live demo notes (hosted app, added 30 Nov)

- Open https://reqhq.onrender.com a minute early: the free instance sleeps after about 15 minutes idle.
- The banner says "Model mode: Gemini" when the free-tier key is active, and "Demo mode" when it is not. Say which one is on screen.
- Click "Try it with an example", then Analyze (about 20 seconds with the real model). Answer or accept the critics' suggested wording, check the readiness banner, then download the HTML or CSV.
- Say plainly: the hosted app runs the earlier three-critic pipeline (`src/specpipe/`), not the v2 pipeline with Alloy and guardrails. The v2 numbers in this talk come from the evaluation runs, not from the app.
- If the model call fails, use "Continue in demo mode" and say so.
- The user journey behind the screens is in `docs/USER_JOURNEY.md`.
