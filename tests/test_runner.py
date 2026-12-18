from __future__ import annotations

import asyncio

from cli2mcp.runner import ProcessRunner


def test_runner_passes_each_argument_without_shell(python_command: list[str]) -> None:
    result = asyncio.run(
        ProcessRunner(timeout_seconds=10).run(
            python_command[0], python_command[1:] + ["echo", "a b", "$(not-shell)"]
        )
    )

    assert result.exit_code == 0
    assert "a b" in result.stdout
    assert "$(not-shell)" in result.stdout
    assert result.stderr == ""
    assert result.timed_out is False


def test_runner_preserves_stderr_and_nonzero_exit_code(python_command: list[str]) -> None:
    result = asyncio.run(
        ProcessRunner(timeout_seconds=5).run(
            python_command[0], python_command[1:] + ["split"]
        )
    )

    assert result.stdout.strip() == "out"
    assert result.stderr.strip() == "err"
    assert result.exit_code == 3
    assert result.timed_out is False


def test_runner_terminates_timed_out_process(python_command: list[str]) -> None:
    result = asyncio.run(
        ProcessRunner(timeout_seconds=0.05).run(
            python_command[0], python_command[1:] + ["sleep", "1"]
        )
    )

    assert result.timed_out is True
    assert result.exit_code is None


def test_runner_marks_output_truncation(python_command: list[str]) -> None:
    result = asyncio.run(
        ProcessRunner(timeout_seconds=5, max_output_bytes=32).run(
            python_command[0], python_command[1:] + ["large"]
        )
    )

    assert result.stdout_truncated is True
    assert len(result.stdout.encode()) <= 32


def test_runner_reports_spawn_error() -> None:
    result = asyncio.run(
        ProcessRunner(timeout_seconds=5).run("definitely-not-a-real-cli2mcp-command", [])
    )

    assert result.exit_code is None
    assert result.error_type == "spawn_error"
