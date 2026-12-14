# Capability equivalence replay

- Reference argv supplied; no model or Skill effect measured.
- MCP arms use in-process SDK calls; no network latency inference.
- Times exclude fixture creation and server construction.

| CLI | Arm | Verified / Runs | Median ms |
|---|---|---:|---:|
| git | direct | 20 / 20 | 787.21 |
| git | per_cli_mcp | 20 / 20 | 720.79 |
| git | unified_mcp | 20 / 20 | 717.97 |
| rg | direct | 20 / 20 | 297.91 |
| rg | per_cli_mcp | 20 / 20 | 348.55 |
| rg | unified_mcp | 20 / 20 | 300.95 |
| sqlite | direct | 20 / 20 | 398.42 |
| sqlite | per_cli_mcp | 20 / 20 | 450.98 |
| sqlite | unified_mcp | 20 / 20 | 350.05 |
