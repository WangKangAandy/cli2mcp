# Reproducing the two studies and the scanner probe

The main invocation matrix was recorded on the old frozen execution snapshot. Use the archived `evaluation-source.zip`, `manifest.json`, `runs.jsonl` and `strict-audit.json` from `benchmark/results/agent-controlled-20261212/` to regenerate the primary tables with `python -m benchmark.paper_report <directory>`. These four inputs suffice with Python and the declared dependencies. Do not rerun this matrix to validate a renderer or silently replace original failures.

The separate December 13 case uses the 0.1.1 product and actual DuckDB CLI 1.5.3. The two Codex configuration labels differ. The following commands assume Python 3.12, Git, ripgrep and a virtual environment. On Windows specify the native Codex executable and actual DuckDB CLI executable, rather than a shell shim. For the historical HTTP case, the current checkout is **not** the execution directory: it contains 0.2.0 and shadows a previously installed 0.1.1 wheel. With the experiment dependencies installed (Python 3.12 on Windows, mcp 1.30.0 and duckdb-cli 1.5.3), restore the old adapter and pinned driver into a new, separate directory:

```text
python -m benchmark.restore_http011 ../cli2mcp-http011-reproduction
cd ../cli2mcp-http011-reproduction
python -E -c "import cli2mcp; print(cli2mcp.__version__, cli2mcp.__file__)"
python -E -m benchmark.http_discovery --codex <codex-exe> --duck <duckdb-exe> --output benchmark/results/new-http-case
python -E -m benchmark.http_audit benchmark/results/new-http-case
```

The restoration command verifies the archived wheel, the recorded production and driver bytes, the context helper and the upstream Skill, then starts a fresh interpreter to verify both import paths. Expect version 0.1.1 and paths under the **new directory**, also used by the driver's child server. Restoration and import verification do not invoke a model. The last two commands are for a new run only. For a no-cost table check, stay at the extracted author package root and run `python -m benchmark.verify_paper_package`. For the scanner instructions below, return to that package root first.

The HTTP study consumes eight model sessions, expects a working configured Codex service, uses fresh local directories, and must receive a new output name. Run the historical harness from the restored 0.1.1 directory; `benchmark/publication/duckdb-convert/` contains the exact upstream document and accompanying MIT notice. It does not install remote DuckDB extensions, use credentials or require the DWS deployment for these tasks. The registered application is the production FastMCP app with request observation around ASGI; this is not a WAN/network-load experiment. Each arm exposes identical resources. Inspect `plan.json` for the prerecord of order, hashes, prompt scope and limits; its hash set does not freeze the provider or all host settings. The supplemental audit records the context-helper hash and package versions at audit time, not retroactively as part of initialization.

The stored `states/<trial>/` are the actual synthetic input/output files; `runs.jsonl` records wire observations and `audit.json` records client receipt checks, output hashes and child exit codes. The public-state verifier can recheck them without Codex or private events. Repeating the receipt audit itself requires the original private client event logs and server request trace, or a new model study.

```text
git clone https://github.com/yaacov/cli2mcp.git <upstream-checkout>
git -C <upstream-checkout> checkout --detach 0a9ca106c99374e5adb129d1e8ee7d155a71496c
python -m benchmark.scanner_probe <upstream-checkout> <duckdb-exe> benchmark/results/new-scanner-case
```

Run the scanner probe as its own Python process so that the other implementation's same-named module is imported from the checked-out source. It reads the default help of the three installed binaries and registers the generated descriptors without modifying them. Only the DuckDB probe measures trusted conversion calls; it is not a head-to-head agent benchmark. Repository URLs, revisions and observed binary versions are linked in the manuscript and output summaries.

Recheck the public HTTP case with `python -m benchmark.http_public_report benchmark/results/http-production-20261213`. The release-specific Windows and Linux test receipts and side-by-side wheel probes are under `artifacts/revision-20261213/`.
