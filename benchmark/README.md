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
`run_fakecli.py` remains a legacy smoke script;
its static output checks and zero Token fields must not appear as paper results.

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

## Comparison matrix

Each task is evaluated under these arms:

| Arm | Interface |
|---|---|
| `shell` | Agent invokes the local CLI through a shell |
| `unified_tool` | One generic `execute(command, args)` Tool |
| `per_cli` | One MCP Tool per CLI, no Skill |
| `framework_skill` | Per-CLI Tool plus Framework Skill |
| `product_skill` | Per-CLI Tool plus Product Skill |
| `two_level_skill` | Per-CLI Tool plus Framework and Product Skills |

The primary CLI2MCP arm is `two_level_skill`.

## Task format

Tasks must define an independently checkable verifier. An Agent's self-reported completion is never used as the sole success signal.

```yaml
id: fakecli-list
cli: fakecli
prompt: List the available items using the remote CLI.
args_hint: [list]
verifier:
  type: stdout_json_contains
  path: items[0].id
  equals: demo-1
```

## Result format

Every run should produce one JSON record:

```json
{
  "task_id": "fakecli-list",
  "arm": "two_level_skill",
  "model": "model-id",
  "agent": "agent-id",
  "replicate": 1,
  "success": true,
  "tool_calls": 1,
  "retries": 0,
  "input_tokens": 0,
  "output_tokens": 0,
  "wall_time_ms": 0,
  "cli_execution_ms": 0,
  "verification": {"passed": true}
}
```

## Required reporting

- Run every task at least five times per arm/model combination;
- Randomize task and arm order where possible;
- Report mean, median and 95% confidence intervals;
- Publish raw JSON records and verifier code;
- Separate network/transport time from CLI process time;
- Report failures and discarded runs with reasons.

## Run the deterministic infrastructure smoke benchmark

```powershell
python benchmark/run_fakecli.py > benchmark/results.fakecli.json
```

This command verifies the CLI execution and external-result checks without an LLM. Future Agent adapters should emit the same record shape and replace the direct runner arm with the comparison arms above.
