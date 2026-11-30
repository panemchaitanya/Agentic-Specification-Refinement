# Evaluation validity notes (oracle matching and Layer 1 baselines)

Anjali, 29 Nov 2026. Found while running the B3 / leave-one-critic-out ablations live.
Branch `Anjali`. Nothing here changes `docs/final_report/`; these are things we should
agree on before quoting H1 numbers again.

## 1. Gap keywords were generic words (fixed in `4fead78`)

`_extract_keywords` in `src/reqhq/evaluation/runner.py` took the first three words of 6+
letters from each gold requirement. Most requirements start with "The product shall" or
"The system shall", so across the 525 dev gold requirements `product` was a keyword for
194 and `system` for 120. A single keyword hit is enough for `FrozenOracleSimulator` to
reveal a clause, so any question that mentioned "product" revealed every such gap.

Fix: skip the oracle stopwords and a short list of generic requirement words
(`_GENERIC_KEYWORDS`). Regression tests in `tests/reqhq/test_gap_keywords.py`.

## 2. Two shared words still count as a match (open, needs a team decision)

`_clause_matches_question` in `src/reqhq/benchmark/oracle_sim.py` also matches when the
question shares any 2 content words (4+ letters) with the clause. Long LLM text shares 2
words with many clauses by chance.

Check: `reqhq.evaluation.matcher_control` asks each project's oracle the requirement text
of a *different* project. Unrelated text should recover close to 0% of gaps.

```powershell
.venv/Scripts/python.exe -c "from reqhq.evaluation.matcher_control import main; print(main())"
```

| Matcher | Targeted questions | Unrelated project's text |
| --- | ---: | ---: |
| Before `4fead78` | 1.000 | 0.734 |
| Now | 1.000 | 0.455 |
| Now, PURE docs only (cctns, gamma_j, dii) | 1.000 | 0.10-0.125 |
| Now, PROMISE NFR projects only | 1.000 | 0.25-1.00 |

So the original 3-doc PURE result is only mildly affected, but the n=14 run with PROMISE
(`--include-promise`, ADR-0024) is heavily inflated: PROMISE projects are short, similar
requirement lists and share many words.

I tried stricter rules on the same check:

| Rule | Targeted | Unrelated |
| --- | ---: | ---: |
| Need 2 keyword hits and half of the clause's content words | 1.000 | 0.005 |
| Ignore words that appear in many clauses of the same doc | 0.82-0.99 | 0.15-0.35 |

The first rule fixes the leak but breaks `test_oracle_simulator_matching_redundancy_and_metrics`,
which expects "How often are cryptographic vault keys rotated?" (2 of 8 words) to match.
That is a real paraphrase, so the trade-off is ours to choose. Options:

- adopt the stricter rule and update that test case,
- keep word matching but judge matches with an LLM (like the v1 judged matcher in
  `eval/match_rubric.py`), with a small human-checked sample,
- or keep the current rule and report the null-control number next to every recall.

## 3. Layer 1 single-pass baseline is fixed by construction

`run_layer1` in `src/reqhq/evaluation/runner.py` (around line 533) scores single-pass by
asking one hard-coded question that names the first hidden clause id:

```python
sp_oracle.answer_question(
    f"Summarize any missing {first_hidden.category.value} clause such as {first_hidden.clause_id}."
)
```

The clause id always matches, so single-pass recall is exactly 1 / number of stripped
gaps. For the three PURE docs: (1/8 + 1/8 + 1/10) / 3 = 0.1167, which is the 11.7% in the
final report. No model is called for this arm, so "+64.2 pp over single-pass" compares
the LLM arm against a constant. A fair B1 baseline would send the degraded PRD to the
same model once and score whatever it asks or adds.

## 4. Layer 1 iterative arm does not use the five critics

The iterative arm (around line 547) sends one prompt ("Return concise clarifying
questions, one per line") and scores those lines. The five specialist critics are not
called in Layer 1. The final report says H1 is "driven by 5 specialist critics". The
critics are only exercised in `eval ablate` (`src/reqhq/evaluation/ablations.py`).

## 5. Other small things

- `exhaustive_baseline_questions` is set to the total clause count, not measured.
- B3 used to be scored 0 by construction (fixed in `6d7bd09`, see `REPRODUCIBILITY.md` 3.5).
- `eval ablate --mode live` used to require Alloy even though ablations never call it
  (fixed in `f4161a1`).

## 6. Failed Layer 1 calls counted as recall 0 (fixed)

In a live run, if the elicitation call raised `ProviderError` (Ollama timeout, cloud
quota), Layer 1 still wrote a record with `iterative_recall = 0` and only a
`QUOTA_FALLBACK` error event. H1 averaged it in as if the system had asked and missed.
Records now carry `elicitation_failed = true` in that case, and `_evaluate_h1` leaves them
out and reports `n_excluded_elicitation_failures`. If every record failed, H1 is
quarantined. Old records without the field read as `false`. Note that `eval resume` still
does not retry these units; delete the record and rerun if you need the doc measured.

## Suggested order

1. Agree on the matcher rule (section 2), then rerun Layer 1 and ablations.
2. Replace the fixed single-pass baseline with a real one-call baseline.
3. Either route Layer 1 through the critics or change the report wording.
