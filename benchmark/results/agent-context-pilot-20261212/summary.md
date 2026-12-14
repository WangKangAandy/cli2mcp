# Codex Agent study

Percentile bootstrap over task-level mean success, 2000 samples, seed=20261212; not independent replicate bootstrap

| Condition | Verified / Runs | Tasks | Resource-reading runs | Mean input tokens |
|---|---:|---:|---:|---:|
| per_cli_both | 1 / 1 | 1 | 0 | 147497 |
| per_cli_none | 1 / 1 | 1 | 0 | 147285 |

- Small task count limits generalization; intervals can be wide or degenerate.
- Tokens are Codex-reported totals including inherited context; not a price estimate.
- Resource exposure is not proof of consumption; inspect resources_read.
- All failures remain in the planned denominator.
