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

## Progress: 11 of 14 documents (77 records)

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
