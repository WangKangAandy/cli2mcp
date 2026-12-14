# Codex Agent study

Percentile bootstrap over task-level mean success, 2000 samples, seed=20261212; not independent replicate bootstrap

| Condition | Verified / Runs | Tasks | Resource-reading runs | Mean input tokens |
|---|---:|---:|---:|---:|
| per_cli_both | 60 / 60 | 12 | 5 | 112167.45 |
| per_cli_framework | 60 / 60 | 12 | 3 | 114065.88333333333 |
| per_cli_none | 57 / 60 | 12 | 0 | 105158.06666666667 |
| per_cli_product | 60 / 60 | 12 | 8 | 117244.06666666667 |
| structured_product | 60 / 60 | 12 | 4 | 118761.5 |
| unified_both | 60 / 60 | 12 | 8 | 113440.33333333333 |

- Small task count limits generalization; intervals can be wide or degenerate.
- Tokens are Codex-reported totals including inherited context; not a price estimate.
- Resource exposure is not proof of consumption; inspect resources_read.
- All failures remain in the planned denominator.
