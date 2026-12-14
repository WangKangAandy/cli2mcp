# CLI2MCP Benchmark

## Current implemented research layer

`corpus.py` contains 12 offline tasks across Git, ripgrep, and Python's SQLite
CLI (`python -m sqlite3`, requires Python 3.12+). Install Git and ripgrep on PATH.
The adapter itself still supports Python 3.11+. SQLite is not claimed to be the
standalone sqlite3 executable, and these three interfaces are not evidence of
universal coverage of enterprise CLIs.

Each run has a fresh repository, database, and text fixture. Reference command
sequences are trusted test data, not Agent input. Verifiers read repository and
database state or compare recorded ripgrep JSON matches to fixture expectations.

```powershell
python -m benchmark.replay --output benchmark/results/my-run --repetitions 5
python -m benchmark.analyze benchmark/results/my-run
```

This runs three **capability-equivalence** arms: direct execution, unified MCP
Tool and per-CLI MCP Tools. MCP calls are in-process SDK calls; this is neither
network-performance measurement nor an LLM experiment. Token counts are null.
The immutable manifest records source hashes, environment, seed and planned run
order. The analyzer rejects missing/duplicate runs. It does not drop failures.

The Agent/Skill comparison matrix below has a runnable Codex driver; the complete
360-trial study has 357 strictly verified successes and retains all three failures.
The small CLI in `examples/` is a smoke fixture, not paper evidence.

## Codex Agent trials

```powershell
python -m benchmark.agent_run --output benchmark/results/my-agent-study --conditions per_cli_none per_cli_framework per_cli_product per_cli_both unified_both structured_product --repetitions 5 --clean-context --delivery injected
python -m benchmark.agent_analyze benchmark/results/my-agent-study
```

This is 360 real model trials, and can incur substantial model usage. The configured
Codex model/provider/reasoning settings are retained. No credentials are copied
to the public artifacts. Approval uses Codex's normal automatic-review mode.
Per-run local context overrides do not change the user's saved configuration.

Every trial uses a fresh workspace, 20 execution-call budget and 240 second limit.
Reference argv is never supplied to the model. Public records contain only the
selected synthetic CLI traces and measurements; raw Codex events remain under
`.local/agent-trials/`. A frozen source copy launches each MCP server.

Use `--delivery resources` to study passive discovery, or `--delivery injected`
to supply the chosen Skill texts explicitly as Host context. These answer
different questions and must not be merged as one experiment.

`structured_product` is a handwritten command-level baseline for the corpus
action subset, not a full schema for all Git/ripgrep/SQLite commands. Compare it
with `per_cli_product`, not with a different knowledge condition.

Completed early artifacts:

- `results/capability-20261212`: 180/180 reference replays verified.
- `results/agent-pilot-20261212`: 6/6 actual Agent tasks verified; Resource
  consumption was sparse. This is a harness pilot, not evidence of superiority.
- `results/agent-context-pilot-20261212`: 2/2 controlled-context trial tasks verified.
- `results/agent-controlled-20261212`: 360/360 planned records; strict audit
  357 successes, zero changed judgments; complete tables, content review,
  selected-state export and byte-identical public-input recomputation receipt.
- `results/transport-20261212`: 90/90 same-host direct/stdio/HTTP calls verified.
- `results/onboarding-20261212` and `results/maintenance-20261212`: measured
  configuration artifacts and controlled version-evolution fixture.

The full protocol and limitations are in [experiment-protocol.md](../docs/experiment-protocol.md).

The offline fixtures need no private CLI credentials or business services.
Actual Agent trials additionally require the configured external model service.


For the later lifecycle comparison and proposal cases, see [results and replication steps](../docs/paper/remote-cli-results.zh-CN.md).

- [Historical HTTP study and version isolation](../docs/paper/reproduce-revision.md)
- [Document/command compatibility diagnostic](results/lifecycle-20261214/document-compatibility.json)
