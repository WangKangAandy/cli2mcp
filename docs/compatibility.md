# Verified compatibility

These are observed runs, not a claim that every version or deployment is supported.

Latest release-candidate evidence: `benchmark/results/release-validation-20261212/`
contains Windows JUnit (79 passed), Linux JUnit (78 passed / 1 Windows-only skip),
source archive, wheel and matching SHA256 manifest. The table below preserves
the earlier compatibility observations; later analysis-only tests do not change
the validated production wheel.

The later analysis/verifier/export suite is separately archived under
`benchmark/results/analysis-final-validation-20261212/`: Windows 100 passed,
Linux 99 passed and one Windows-only skip. Both ran source archive SHA256
`0b42d786a3aba54010aac363ded0732d1294d98c0c5ac3e9adbbf1144d32260b`.
A subsequent one-line duplicate-audit-ID export guard and its focused passing
regression are recorded in `export-followup/`; this does not change the frozen
Agent experiment or the production wheel. The earlier 94-test run is retained
under `analysis-validation-20261212/`, not conflated with this 100-test snapshot.

| Environment | Python | MCP SDK | Git | ripgrep | SQLite | Outcome |
|---|---|---|---|---|---|---|
| Existing Windows development environment | 3.12.10 | 1.28.1 | 2.55.0.windows.1 | 15.1.0-cursor5 | 3.49.1 | 67 tests passed before maintenance test was added |
| Fresh Windows virtualenv, installed package | 3.12.10 | 1.30.0 | 2.55.0.windows.1 | 15.1.0-cursor5 | 3.49.1 | 68 passed |
| Fresh Linux virtualenv in dedicated Ubuntu-based container | 3.12.13 | 1.30.0 | 2.34.1 | 13.0.0 | 3.37.2 | 67 passed, 1 Windows-only test skipped |

The Linux container was separate from the authenticated DWS deployment and had
no DWS credentials or GPU mounts. It reused a locally cached image because the
host could not reach Docker Hub. Therefore this is a clean Python dependency
environment inside an existing base image, not a minimal distro image test.

Both full suites include real stdio and TCP Streamable HTTP roundtrips, failure
payloads, timeouts, multi-CLI tasks, and independent verifiers. The Windows
installed-package import and module entrypoint were also checked using `-I`.

The installed dev environment included an unused pytest-asyncio dependency and
emitted its fixture-scope deprecation warning. Tests use asyncio.run rather than
async pytest fixtures; the unnecessary dev dependency has subsequently been
removed from pyproject.toml. The recorded freezes preserve what was actually
installed during these runs.

Evidence is under `benchmark/results/compatibility-*-20261212/`. The Linux JUnit
XML/log and both environment freezes are retained. Windows validation.json
records command-session output; it is not fabricated JUnit or hosted CI output.

The formal Agent experiment uses the older recorded development environment
and a frozen source copy; these newer compatibility runs do not change its
conditions or retroactively prove its environment was fully pinned.

## Scope not yet established

- macOS has not been tested.
- Windows batch launchers (.cmd/.bat) are rejected by the generic Runner;
  configure the real interpreter and prefix_args instead.
- No interactive login streaming, TTY or persistent shell.
- Network-authenticated DWS is a case study, not part of offline public tests.
- Historical local validation and hosted CI are separate evidence. The [hosted workflow history](https://github.com/WangKangAandy/cli2mcp/actions/workflows/tests.yml) records subsequent checkout-based runs.
