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

## Progress: cctns, gamma_j (14 records)

- cctns: full 0.625, B3 0.750, minus_process 0.500 (only drop). 0/20 fallbacks, about 46 min.
- gamma_j: full 0.500, B3 0.500, minus_training 0.250 (only drop). 0/20 fallbacks, about 23 min.
