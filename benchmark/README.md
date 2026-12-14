# Local transport benchmark

Compare direct invocation, stdio MCP and loopback Streamable HTTP using the same small CLI. Run from the repository root after installing CLI2MCP:

    python -m benchmark.transport_run --output .local/transport-test --samples 10
    python -m benchmark.transport_analyze .local/transport-test

Use a fresh output directory. The first command records each call and checks the emitted byte count; the second validates the trial set and summarizes per-call timing. These are same-host observations, not WAN measurements or an agent task-success study.

**论文复现 / Paper reproduction:** The full paper-era benchmark and its recorded inputs and outputs remain together in the [bilingual paper release](https://github.com/WangKangAandy/cli2mcp/releases/tag/bilingual-2026-12-14). For the complete verifier, use the release's **Source code (zip)** rather than this directory.
