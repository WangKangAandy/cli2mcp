# CLI2MCP

Register an existing noninteractive CLI as one MCP tool. Clients pass native argument arrays, receive structured process results, and can read registered usage documents. Version 0.2.0 adds owner-approved dynamic binding; existing static YAML deployments remain supported.

## Paper

**Publishing Remote CLI Capabilities to Connected Agents: Binding Executables and Usage Documents through MCP** -- Wang Kang, Independent Researcher, Hefei, China.

[Paper PDF](artifacts/submission-20261214/paper.pdf) | [Editable Word](artifacts/submission-20261214/paper.docx) | [Manuscript](docs/paper/manuscript.md) | [Author handoff](docs/paper/author-handoff.zh-CN.md) | [Reproduction guide](docs/paper/remote-cli-results.zh-CN.md).

Use the tag [paper-2026-12-14](https://github.com/WangKangAandy/cli2mcp/tree/paper-2026-12-14) for the paper snapshot. Historical software and evaluator versions are identified separately. The supplementary material contains selected synthetic records and state files, not private model events or enterprise data.

## Run the adapter

    python -m pip install .
    python -m cli2mcp --config examples/config.yaml --transport stdio

For remote HTTP and binding configuration see [dynamic bindings](docs/dynamic-binding.md).

## Check the evidence

In a Python 3.12 environment with the package dependencies installed, from this directory:

    python -m benchmark.verify_paper_package

This hashes the manifest members and recomputes recorded summaries; it does not call an external model. For the historical 0.1.1 experiment follow the [isolated restoration procedure](docs/paper/reproduce-revision.md), not the default checkout import path. The lifecycle experiment used scripted roles and cached releases. User time savings, independent human replication and journal acceptance are not claimed.
