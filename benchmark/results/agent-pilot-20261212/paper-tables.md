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
| per_cli_both | 3 | 3 | 1.000 | [1.0, 1.0] | 178979 | 3.00 |
| per_cli_none | 3 | 3 | 1.000 | [1.0, 1.0] | 181819 | 3.67 |
