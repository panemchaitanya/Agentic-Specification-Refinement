# Ablations, local only (qwen3:4b), seed 42

Command (Windows 11, TIER_0 laptop: Iris Xe 2 GB, 32 GB RAM, CPU inference):

```
.venv/Scripts/python.exe -m reqhq.cli eval ablate --out eval/runs/v2_ablate_local_strict_s42 --mode live --strict-local --seed 42
```

- Model: Ollama `qwen3:4b`, no cloud calls (`--strict-local`).
- Code: branch `Anjali` at `cd337e1` (B3 autofill scoring, generic-keyword filter,
  fallback counts). Oracle still uses the 2-shared-word rule, see `docs/eval_validity_notes.md`.
- About 25-36 min per PURE document. The run continues on the PROMISE projects;
  `ablation_records.jsonl` grows as each document finishes and the run can be resumed.

## Interim: 3 frozen PURE dev docs (cctns, gamma_j, dii), 21 records

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.717 | 0.099 | 85.0 | 5/65 |
| b3_no_human | 0.800 | 0.125 | 0.0 | 5/65 |
| minus_functional | 0.717 | 0.146 | 65.3 | 4/52 |
| minus_nfr | 0.717 | 0.122 | 68.0 | 5/52 |
| minus_logical | 0.642 | 0.095 | 74.7 | 2/52 |
| minus_process | 0.683 | 0.116 | 67.3 | 4/52 |
| minus_training | 0.675 | 0.118 | 64.7 | 5/52 |

Notes:

- 8% of critic batches fell back to the deterministic heuristic (Ollama timeout or
  unusable JSON). They are counted per record in `fallback_batches`.
- B3 (no questions) matches or beats the full arm on these docs. On the PURE docs the
  matcher null control is 0.10-0.125, so this is not mostly matcher leakage: the critics'
  `recommended_default` texts already cover most stripped gaps.
- n = 3 documents, one seed. Not a hypothesis verdict.
