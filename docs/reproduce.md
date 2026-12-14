# Reproduction guide

## Prerequisites

- Adapter: Python 3.11+; corpus and full tests: Python 3.12+.
- Git and ripgrep on PATH. SQLite tasks use `python -m sqlite3`, not a separate sqlite3 binary.
- Codex CLI plus a working configured model for Agent trials. The harness retains the configured model/provider; record this environment before running.
- Windows uses pywin32 Job Objects; Linux uses process groups. No private CLI credentials are needed for offline tasks.

## Clean install and tests

```text
python -m venv .venv
# Activate .venv using the normal command for your shell.
python -m pip install ".[dev]"
python -m pytest -q
python -m pip wheel . --no-deps -w dist
```

The GitHub Actions workflow runs offline unit, corpus and real stdio/HTTP tests
on Windows and Ubuntu. The workflow file is provided; a hosted CI run is not
claimed until it is actually executed on a repository host.

## Existing evidence

`benchmark/results/capability-20261212` contains 180 deterministic reference
replays. Recompute with `python -m benchmark.analyze <directory>`.

`benchmark/results/agent-pilot-20261212` contains 6 genuine Codex trials and
`agent-context-pilot-20261212` contains 2. Recompute summaries with
`python -m benchmark.agent_analyze <directory>`. These are pilot results, not a
claim of Skill superiority. Strict audits preserve their 8/8 state success.

Each source snapshot archive is tied to the manifest hashes. Extract into a
separate directory to reproduce that version rather than running changed
worktree sources. External dependencies/model service defaults can still drift.

`benchmark/results/agent-controlled-20261212` contains the complete 360-trial
study, its 357/360 strict audit, failure and client-warning reviews, final tables,
and selected synthetic-state archive. No failed trial was replaced. Restore the
files in `evaluation-source.zip` at a fresh project root, then put
`manifest.json`, `runs.jsonl`, `strict-audit.json` and `evaluation-source.zip` in
a results directory. With the dependencies installed, run:

```text
python -m benchmark.paper_report <results-directory>
```

This does not need private workspaces/events. `public-recomputation.json` records
an actual isolated-directory check: `paper-report.json`, `conditions.csv`,
`contrasts.csv` and `paper-tables.md` were byte-identical. Recomputing an existing
table is distinct from rerunning the external model or auditing its private events.

`content-review.json` binds all 6,356 exported files to the archive and strict
audit. The corresponding one-off review source is saved as
`content-review-source.txt`; its recorded original location is
`.local/content_review.py`. It expects saved trial workspaces at their original
relative paths. It is evidence for this reviewed synthetic corpus, not a general
sanitizer for arbitrary Agent-created content. Historical source snapshots retain
the documentation as it existed when captured; current conclusions are in the
manuscript and evidence index.

## New experiments

Use a fresh output directory; drivers refuse to overwrite existing results.

```text
python -m benchmark.replay --output benchmark/results/new-replay --repetitions 5
python -m benchmark.analyze benchmark/results/new-replay
python -m benchmark.maintenance --output benchmark/results/new-maintenance
python -m benchmark.onboarding --output benchmark/results/new-onboarding
python -m benchmark.transport_run --output benchmark/results/new-transport --samples 10
python -m benchmark.transport_analyze benchmark/results/new-transport
```

The maintenance fixture deliberately models an additive command and a breaking
rename. Its file diffs are observable maintenance artifacts, not measured human
work-hours or evidence about every real CLI release.

For the full model study, see `benchmark/README.md` and `docs/experiment-protocol.md`.
The six-condition, twelve-task, five-replicate run invokes the model 360 times.
Model usage can be substantial; keep pilot and formal runs separate.

## Verification and data handling

- Retain every run, including infrastructure and approval failures.
- Do not accept the Agent's own completion statement as the verifier.
- Keep `.local/agent-trials` private: raw harness events may contain model
  reasoning and environment metadata. Public results contain selected synthetic
  tool traces and measured fields only.
- After a run, `python -m benchmark.audit_agent <directory>` uses saved private
  workspaces and traces to apply the strengthened verifier. It preserves the
  original judgment. Publish aggregate audit results, not private raw events.
  Audit schema 2 strictly parses saved event logs, binds private event/trace
  hashes and all workspace-file hashes, and cross-checks public execution traces.
  A missing trace in a no-call trial is retained as incomplete evidence and cannot
  count as success; missing events or malformed logs stop auditing. This does not
  identify the root cause of a failed trial.
- Only after complete matching records and audits exist, run
  `python -m benchmark.paper_report <directory>` to generate JSON, CSV and
  Markdown tables with task-paired contrasts.
  The report also checks the evaluation-source archive and its file hashes.
- `python -m benchmark.export_evidence <directory>` exports selected synthetic
  final-state files and their hashes. It excludes raw Agent events, Git hooks
  and config and unrelated paths. It is a path allowlist, not a content sanitizer:
  review allowed file/database/Git contents before publishing. Packed Git objects
  currently require explicit review rather than being silently omitted. The
  excluded-path manifest makes clear this is not a lossless private-workspace archive.
  Export requires matching final audit inputs and unchanged workspace files; its
  manifest binds the exact strict-audit hash. Keep previous audits when correcting
  a post-hoc evaluator, and perform final audit, export/content review, then report.
  Public records suffice to recompute tables; reproducing every original audit
  decision also requires the saved private events or an independently rerun study.
- A missing measurement remains null. Report cached tokens separately; input
  tokens are not equivalent to billed cost.
- DWS is a separate authenticated deployment case. Never publish its credentials
  or organizational data as part of the offline corpus.

## Current boundaries

No TTY, interactive login streaming, background task API or tenant routing.
HTTP endpoints must be protected by the deployment environment. Every caller
of one instance shares that instance's CLI environment unless separated outside
the adapter. Per-CLI profiles alone are not an access-control boundary.
