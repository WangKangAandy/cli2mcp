# CLI2MCP

Expose a noninteractive command-line program to MCP clients without writing a handler for each subcommand. Register one tool per executable, pass native arguments as an array, and publish usage documents as MCP resources. In dynamic mode an owner can add, replace or withdraw a binding after clients connect.

**Repository:** <https://github.com/WangKangAandy/cli2mcp>

## Try it locally

From this checkout, using a Python 3.12 virtual environment:

    python -m pip install .
    python -m cli2mcp --config examples/config.yaml

Connect your MCP client to `http://127.0.0.1:8765/mcp`. List tools, then call `fakecli` with `{"args":["list"]}`. For a client that starts its own process, add `--transport stdio` to the same command.

| Goal | Start here |
|---|---|
| Register an existing CLI via YAML | [Example configurations](examples/) and [adapter design](docs/cli2mcp-architecture-design.md) |
| Start with an empty HTTP endpoint and bind a CLI later | [Owner page and agent proposal workflow](docs/dynamic-binding.md) |
| Run the offline tests | Install with `python -m pip install ".[dev]"`; install Git and ripgrep; run `python -m pytest -q` |

One instance uses the server account's CLI environment. An owner-approved download and a successful startup probe do not certify that a supplied document matches the executable's command grammar. Interactive login and tenant isolation are outside the adapter.

## Paper and reproducibility

**Publishing Remote CLI Capabilities to Connected Agents: Binding Executables and Usage Documents through MCP**  
Wang Kang, Independent Researcher, Hefei, China.

[Read the paper (PDF)](artifacts/submission-20261214/paper.pdf) · [Editable Word](artifacts/submission-20261214/paper.docx) · [Manuscript source](docs/paper/manuscript.md) · [Versioned snapshot](https://github.com/WangKangAandy/cli2mcp/tree/paper-review-2026-12-14)

- [Lifecycle results and replication instructions (Chinese)](docs/paper/remote-cli-results.zh-CN.md)
- [Historical agent studies and isolated 0.1.1 restoration](docs/paper/reproduce-revision.md)
- [Document/command compatibility diagnostic](benchmark/results/lifecycle-20261214/document-compatibility.json)
- [Study records and generated tables](benchmark/results/)

After dependencies are installed, run `python -m benchmark.verify_paper_package` from this directory to check the tracked artifact and recompute the reported summaries. No model calls or private data are needed for that step. The 0.2.0 lifecycle study, historical 360-session invocation study, and eight-session document-delivery study have different interventions and are not pooled. Raw model events and private enterprise records are not distributed.

Third-party material retains its accompanying notices. This repository does not specify a project-wide open-source license.
