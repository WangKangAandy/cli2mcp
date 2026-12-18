# CLI2MCP

English | [简体中文](README.zh-CN.md)

Expose a noninteractive command-line program to MCP clients without writing a handler for each subcommand. Register one tool per executable, pass native arguments as an array, and publish usage documents as MCP resources. In dynamic mode an owner can add, replace or withdraw a binding after clients connect.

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

[English paper (PDF)](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.pdf) · [Editable Word](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.docx) · [English source](docs/paper/manuscript.md) · [中文论文 PDF](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.zh-CN.pdf) · [中文 Word](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.zh-CN.docx) · [中文全文](docs/paper/manuscript.zh-CN.md) · [Versioned snapshot](https://github.com/WangKangAandy/cli2mcp/tree/paper-review-2026-12-14)

The [paper release](https://github.com/WangKangAandy/cli2mcp/releases/tag/bilingual-2026-12-14) preserves the complete experiment drivers, records and instructions. Download **Source code (zip)** and run `python -m benchmark.verify_paper_package` from the extracted snapshot after installing its dependencies. The default branch keeps only the [local transport benchmark](benchmark/README.md); the verifier intentionally lives in the paper snapshot.

## License

CLI2MCP is available for non-commercial research and experimentation under the [PolyForm Noncommercial License 1.0.0](LICENSE). For commercial use, commercial distribution, or integration into commercial products or services outside the purposes permitted by that license, obtain a separate commercial license from the copyright holder, Wang Kang: <wangkang_andy@163.com>.

The license text governs the permitted purposes. Preserve the [required notice](NOTICE) when redistributing the software. Third-party materials retain their own licenses.
