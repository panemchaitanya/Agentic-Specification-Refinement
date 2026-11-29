# Ablations, local only (qwen3:4b), seed 42

Command (Windows 11, TIER_0 laptop: Iris Xe 2 GB, 32 GB RAM, CPU inference):

```
.venv/Scripts/python.exe -m reqhq.cli eval ablate --out eval/runs/v2_ablate_local_strict_s42 --mode live --strict-local --seed 42
```

- Model: Ollama `qwen3:4b`, no cloud calls (`--strict-local`).
- Code: branch `Anjali` at `cd337e1` (B3 autofill scoring, generic-keyword filter,
  fallback counts). Oracle still uses the 2-shared-word rule, see `docs/eval_validity_notes.md`.
- About 25-36 min per PURE document, about 40 min per PROMISE project. The run continues on the PROMISE projects;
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

## Update: + promise-nfr-proj-02 (4 docs, 28 records)

promise-nfr-proj-02 alone:

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.667 | 0.111 | 116.0 | 0/30 |
| b3_no_human | 0.917 | 0.128 | 0.0 | 0/30 |
| minus_functional | 0.667 | 0.152 | 93.0 | 0/24 |
| minus_nfr | 0.667 | 0.133 | 95.0 | 0/24 |
| minus_logical | 0.583 | 0.114 | 95.0 | 0/24 |
| minus_process | 0.667 | 0.141 | 89.0 | 0/24 |
| minus_training | 0.667 | 0.137 | 92.0 | 0/24 |

All 4 docs:

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.704 | 0.102 | 92.8 | 5/95 |
| b3_no_human | 0.829 | 0.126 | 0.0 | 5/95 |
| minus_functional | 0.704 | 0.148 | 72.2 | 4/76 |
| minus_nfr | 0.704 | 0.125 | 74.8 | 5/76 |
| minus_logical | 0.627 | 0.100 | 79.8 | 2/76 |
| minus_process | 0.679 | 0.122 | 72.8 | 4/76 |
| minus_training | 0.673 | 0.122 | 71.5 | 5/76 |

- No fallbacks on proj-02 (short PROMISE requirements fit the batch budget).
- Careful with the PROMISE numbers: the matcher null control on PROMISE docs is
  0.25-1.0, so part of the B3 jump there can be word overlap, not real coverage.
- Dropping the logical critic is the only leave-one-out that costs recall on every doc so far.

## Update: + promise-nfr-proj-05 (5 docs, 35 records), run paused

proj-05 is a large project (233 findings, about 79 min). Every arm reached recall 1.000
there, so it does not separate the arms. At most 1 batch per arm fell back.

All 5 docs:

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.763 | 0.100 | 120.8 | 6/150 |
| b3_no_human | 0.863 | 0.120 | 0.0 | 6/150 |
| minus_functional | 0.763 | 0.148 | 94.8 | 5/120 |
| minus_nfr | 0.763 | 0.122 | 96.8 | 6/120 |
| minus_logical | 0.702 | 0.101 | 103.4 | 2/120 |
| minus_process | 0.743 | 0.121 | 94.6 | 5/120 |
| minus_training | 0.738 | 0.121 | 93.6 | 6/120 |

- The run was paused at 35/98 records on 29 Nov 2026 to free the CPU for the test suite.
  Re-running the same command resumes from the next document.

## Update: + promise-nfr-proj-06 and proj-08 (7 docs, 49 records)

- proj-06 (about 13 min): full 0.909, B3 0.955, minus_nfr 0.864 (only drop).
- proj-08 (about 99 min, 261 findings): full 0.964, B3 1.000, minus_training 0.929 (only drop).
  6/65 batches fell back on the full arm, the highest so far.

All 7 docs:

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.813 | 0.100 | 155.6 | 13/270 |
| b3_no_human | 0.896 | 0.120 | 0.0 | 13/270 |
| minus_functional | 0.813 | 0.145 | 121.4 | 12/216 |
| minus_nfr | 0.806 | 0.122 | 124.3 | 13/216 |
| minus_logical | 0.769 | 0.106 | 132.6 | 6/216 |
| minus_process | 0.799 | 0.123 | 121.9 | 11/216 |
| minus_training | 0.790 | 0.121 | 122.1 | 10/216 |

- Run resumed on 29 Nov 2026 at 09:22; still running.

## Update: + promise-nfr-proj-09 (8 docs, 56 records), run paused

- proj-09: every arm reached recall 1.000, so it does not separate the arms.
- proj-10 finished but was taken out: the laptop was running on battery, the CPU
  slowed down and Ollama hit its 120 s timeout on most calls (28/40 batches fell back to
  the heuristic). Those numbers measure the fallback, not qwen3:4b. The records were
  removed so a resumed run redoes proj-10 on mains power.

All 8 docs:

| Arm | Recall | F1 | Questions | Fallback batches |
| --- | ---: | ---: | ---: | ---: |
| full_5_critics | 0.836 | 0.097 | 143.0 | 17/290 |
| b3_no_human | 0.909 | 0.130 | 0.0 | 17/290 |
| minus_functional | 0.836 | 0.143 | 111.6 | 16/232 |
| minus_nfr | 0.831 | 0.119 | 113.6 | 17/232 |
| minus_logical | 0.798 | 0.102 | 122.5 | 8/232 |
| minus_process | 0.824 | 0.120 | 111.5 | 15/232 |
| minus_training | 0.816 | 0.116 | 112.8 | 12/232 |

## Update: + promise-nfr-proj-10 redo (9 docs, 63 records)

- proj-10 rerun on mains power: every arm at recall 1.000, 5/40 batches fell back on the
  full arm (was 28/40 on battery). 135 findings on the full arm.
- proj-11 also finished but 7/10 batches fell back: by afternoon the CPU was held at its
  1.6 GHz base clock and RAM was short (other apps open), so most Ollama calls hit the
  120 s timeout. Its records were set aside. The rest of the run (proj-11 to proj-15) uses
  `REQHQ_OLLAMA_TIMEOUT=300` so slow answers still count instead of falling back.

## Update: + proj-11 redo and proj-12 (11 docs, 77 records)

- proj-11 redo with the 300 s timeout: 0/10 batches fell back (was 7/10), 41 findings
  (was 24), every arm at recall 1.000. The earlier B3 0.500 came from the fallback.
- proj-12: 0/15 fallbacks, every arm at recall 1.000 (about 29 min).

## Final: all 14 dev docs, 98 records (run complete 29 Nov 2026, 15:49)

proj-13, proj-14 and proj-15 finished with 0 fallbacks. `ablation_summary.json` is the
runner's own summary of the same records.

| Arm | Recall | F1 | Questions/doc | Fallback batches | Docs below full | Docs above full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full_5_critics | 0.836 | 0.106 | 110.3 | 22/395 | - | - |
| b3_no_human | 0.907 | 0.129 | 0.0 | 22/395 | 0 | 7 |
| minus_functional | 0.824 | 0.141 | 86.4 | 21/316 | 1 | 0 |
| minus_nfr | 0.833 | 0.131 | 87.2 | 22/316 | 1 | 0 |
| minus_logical | 0.800 | 0.116 | 94.4 | 9/316 | 4 | 0 |
| minus_process | 0.817 | 0.129 | 86.1 | 20/316 | 2 | 0 |
| minus_training | 0.807 | 0.125 | 87.1 | 16/316 | 3 | 0 |

By corpus (recall): PURE (3 docs) full 0.717, B3 0.800; PROMISE (11 docs) full 0.869, B3 0.937.

What this says:

- B3 (no questions, critics' defaults filled in) never scores below the full arm and is
  higher on 7/14 docs. With this scorer, asking questions does not add recall over the
  critics' own defaults. The final report's "B3 = 0%" came from B3 having no scoring path.
- Every leave-one-out arm loses some recall; the logical critic matters most
  (-3.6 pp, lower on 4 docs), then training (-2.9 pp) and process (-1.9 pp).
- Dropping a critic raises F1 (fewer findings, same hits), so precision is the weak side.
- 22/395 critic batches (5.6%) fell back to the heuristic on the full arm, mostly on the
  PURE docs and proj-08/proj-09. proj-10 and proj-11 were rerun after timeouts.

Limits: one seed, simulated oracle, the 2-shared-word matcher (PROMISE null control is
0.25-1.0, so part of the PROMISE recall can be word overlap), and the Ollama timeout was
raised from 120 s to 300 s for proj-11 to proj-15. Not a hypothesis verdict.
