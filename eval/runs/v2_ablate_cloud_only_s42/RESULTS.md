# Ablations, cloud only (Gemini), seed 42

Same 14 dev documents, 7 arms and seed as `eval/runs/v2_ablate_local_strict_s42`, but every
critic call goes to Gemini instead of the local `qwen3:4b`.

```
REQHQ_VAULT_PATH=.reqhq_sessions/credentials.vault.enc .venv/Scripts/python.exe -m reqhq.cli eval ablate --out eval/runs/v2_ablate_cloud_only_s42 --mode live --cloud-only --seed 42
```

- Model: `gemini-3.1-flash-lite`, free tier, 4 s between calls. No local model, no heuristic
  fallback mixed in (a failed call stops the run instead).
- Code: branch `Anjali` at `056828a`, with the transient retry from `5dc07ab`.
- Run 30 Nov 2026, 11:13 to 12:14. 395 calls, 395 succeeded, 1 rate-limited, 14 retried
  after a timeout or 5xx (`cloud_only_run_meta.json`). The first attempt at 01:23, before
  the retry fix, stopped on a single read timeout and wrote no records.

## Results (14 documents, 98 records)

| Arm | Recall | F1 | Questions | Fallback batches | PURE recall | PROMISE recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full_5_critics | 0.836 | 0.164 | 79.6 | 0/395 | 0.633 | 0.892 |
| b3_no_human | 0.744 | 0.139 | 0.0 | 0/395 | 0.533 | 0.802 |
| minus_functional | 0.799 | 0.208 | 54.5 | 0/316 | 0.633 | 0.844 |
| minus_nfr | 0.798 | 0.200 | 58.5 | 0/316 | 0.517 | 0.875 |
| minus_logical | 0.780 | 0.167 | 73.4 | 0/316 | 0.592 | 0.831 |
| minus_process | 0.800 | 0.189 | 62.9 | 0/316 | 0.592 | 0.856 |
| minus_training | 0.788 | 0.172 | 68.9 | 0/316 | 0.592 | 0.842 |

## Compared with the local seed-42 run

| | Local (qwen3:4b) | Cloud (Gemini) |
| --- | ---: | ---: |
| full_5_critics recall | 0.836 | 0.836 |
| b3_no_human recall | 0.907 | 0.744 |
| Findings (questions) per document, full arm | 110.3 | 79.6 |
| F1, full arm | 0.106 | 0.164 |
| Fallback batches | 22/395 | 0/395 |
| Wall clock, full arm, 14 docs | about 8.4 h | about 1.0 h |

- The full arm reaches the same recall with about 28% fewer questions, so precision and F1
  are higher.
- B3 flips. Locally B3 beat full on 7 of 14 documents and was never lower. With Gemini it is
  lower on 7 (biggest: proj-15 1.0 -> 0.5, proj-14 0.6 -> 0.2, dii 0.9 -> 0.6) and higher
  on 2 (proj-06, proj-12). Gemini's `recommended_default` texts cover fewer stripped gaps
  than qwen3's, so the human answers matter more.
- Every leave-one-out arm is below full on average, by 0.036 to 0.056, more than in either
  local seed. Each critic is below full on 3 to 5 documents.

Caveats: one seed, 14 dev documents; this compares two models, not local-first routing (see
the note in `cloud_only_run_meta.json`). PROMISE numbers carry the matcher leakage described
in `docs/eval_validity_notes.md`.
