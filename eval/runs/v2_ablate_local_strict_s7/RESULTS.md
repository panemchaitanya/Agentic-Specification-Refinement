# Ablations, local only (qwen3:4b), seed 7

Second seed of the local ablation study, to check how stable the seed-42 results in
`eval/runs/v2_ablate_local_strict_s42/RESULTS.md` are. Seed 7 strips a different 30% of
requirements from each document.

```
REQHQ_OLLAMA_TIMEOUT=300 .venv/Scripts/python.exe -m reqhq.cli eval ablate --out eval/runs/v2_ablate_local_strict_s7 --mode live --strict-local --seed 7
```

- Model: Ollama `qwen3:4b`, no cloud calls. Windows 11 laptop on mains power, CPU inference.
- Code: branch `Anjali` at `5dc07ab`, same scorer as the seed-42 run.
- Ollama timeout 300 s for the whole run (seed 42 used 120 s for its first 9 docs).

## Per document (14 documents, 98 records)

- cctns: full 0.625, B3 0.750, minus_process 0.500 (only drop). 0/20 fallbacks, about 46 min.
- gamma_j: full 0.500, B3 0.500, minus_training 0.250 (only drop). 0/20 fallbacks, about 23 min.
- dii: full 0.800, B3 0.800, minus_functional 0.700 (only drop). 0/25 fallbacks, about 40 min.
- proj-02: full 0.583, B3 0.500, minus_logical and minus_training 0.500. 0/30 fallbacks,
  about 44 min. First document where B3 is below full in either seed.
- proj-05: full 0.955, B3 1.000, every minus arm 0.955. 0/55 fallbacks, about 73 min.
- proj-06: every arm 1.000. 0/55 fallbacks, about 73 min.
- proj-08: every arm 1.000. 0/65 fallbacks, about 88 min.
- proj-09: every arm 1.000. 0/20 fallbacks, about 29 min.
- proj-10: full 0.875, B3 0.812, minus_functional 0.812. 0/40 fallbacks, about 63 min.
  The laptop was on battery for part of this document; the 300 s timeout absorbed it
  (in seed 42 the same document hit 28/40 fallbacks on battery with 120 s).
- proj-11: every arm 0.750. 0/10 fallbacks, about 17 min.
- proj-12: full 1.000, B3 1.000, minus_functional 0.714, minus_process and
  minus_training 0.857. 0/15 fallbacks, about 26 min.
- proj-13: full 0.833, B3 0.833, minus_logical 0.667 (only drop). 0/15 fallbacks, about 23 min.
- proj-14: full 0.800, B3 1.000, minus_process 0.600 (only drop). 0/15 fallbacks, about 21 min.
- proj-15: every arm 0.750. 1/10 fallbacks (one batch per arm), about 23 min.

## Final: all 14 documents

Run time 01:25 to 11:12 (about 9 h 50 min). 1 of 395 critic batches fell back, against
22/395 in seed 42.

| Arm | Recall | F1 | Questions | Fallback batches | PURE recall | PROMISE recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full_5_critics | 0.819 | 0.112 | 118.3 | 1/395 | 0.642 | 0.868 |
| b3_no_human | 0.835 | 0.108 | 0.0 | 1/395 | 0.683 | 0.877 |
| minus_functional | 0.787 | 0.128 | 93.9 | 1/316 | 0.608 | 0.836 |
| minus_nfr | 0.819 | 0.138 | 94.9 | 1/316 | 0.642 | 0.868 |
| minus_logical | 0.802 | 0.128 | 97.5 | 0/316 | 0.642 | 0.845 |
| minus_process | 0.786 | 0.134 | 93.0 | 1/316 | 0.600 | 0.837 |
| minus_training | 0.785 | 0.132 | 93.9 | 1/316 | 0.558 | 0.847 |

## Seed 7 vs seed 42

| Arm | Recall s42 | Recall s7 | Docs below full, s42 | Docs below full, s7 |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.836 | 0.819 | - | - |
| b3_no_human | 0.907 | 0.835 | 0 | 2 |
| minus_functional | 0.824 | 0.787 | 1 | 3 |
| minus_nfr | 0.833 | 0.819 | 1 | 0 |
| minus_logical | 0.800 | 0.802 | 4 | 2 |
| minus_process | 0.817 | 0.786 | 2 | 3 |
| minus_training | 0.807 | 0.785 | 3 | 3 |

What holds across both seeds:

- The full arm's recall is stable (0.836 vs 0.819).
- No leave-one-out arm beats the full arm on average. Removing the NFR critic costs the
  least in both seeds (0.833 and 0.819, equal to or just under full).
- Every leave-one-out arm asks about 20% fewer questions than full.

What does not hold:

- B3 (no questions) was higher than full on 7 of 14 docs in seed 42 and never lower. In
  seed 7 it is higher on 3, lower on 2 (proj-02, proj-10), and the gap shrinks from
  +0.071 to +0.016. "B3 beats full" depends on which requirements were stripped; it is not
  a stable result.
- The ranking of the critics changes. In seed 42 dropping the logical critic hurt most
  (0.800); in seed 7 the process, training and functional critics hurt more (0.785-0.787)
  and logical is close to full.

Caveats: 2 seeds, 14 dev documents; seed 42 had 22 fallback batches, mostly before the
timeout was raised to 300 s. The PROMISE numbers carry the matcher leakage described in
`docs/eval_validity_notes.md`.
