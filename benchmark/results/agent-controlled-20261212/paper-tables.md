# Strictly audited Agent results

- Success uses strict valid-completed-trial audit, with state success separately reported.
- All planned runs retained; missing token measurements stay null.
- Contrasts are treatment minus baseline, paired by task after averaging repeats.
- Task-cluster percentile bootstrap intervals are descriptive, not multiplicity-corrected.
- Nonzero CLI exit counts are diagnostic, not automatically task failures.
- CLI executions exclude schema-rejected calls; model-visible MCP calls also include Resource calls but not automatic SDK housekeeping.
- Input/cache/uncached counts are model-reported tokens, not monetary cost.

| Condition | Runs | Tasks | Success | Task CI95 | Mean input tokens | Mean CLI executions |
|---|---:|---:|---:|---|---:|---:|
| per_cli_both | 60 | 12 | 1.000 | [1.0, 1.0] | 112167.45 | 3.12 |
| per_cli_framework | 60 | 12 | 1.000 | [1.0, 1.0] | 114065.88333333333 | 3.08 |
| per_cli_none | 60 | 12 | 0.950 | [0.8833333333333333, 1.0] | 105158.06666666667 | 2.68 |
| per_cli_product | 60 | 12 | 1.000 | [1.0, 1.0] | 117244.06666666667 | 3.07 |
| structured_product | 60 | 12 | 1.000 | [1.0, 1.0] | 118761.5 | 2.98 |
| unified_both | 60 | 12 | 1.000 | [1.0, 1.0] | 113440.33333333333 | 3.10 |
