"""Run the deterministic CLI2MCP benchmark tasks without an LLM.

This is the infrastructure smoke/evaluation layer. Agent adapters can emit the
same result schema when they are added for the paper experiments.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from cli2mcp.runner import ProcessRunner


async def run_task(task: dict, root: Path) -> dict:
    args = [str(value) for value in task["args"]]
    started = time.perf_counter()
    result = await ProcessRunner(timeout_seconds=10).run(
        sys.executable,
        [str(root / "examples" / "fakecli.py"), *args],
        cwd=root,
    )
    expected = task["expected"]
    success = True
    if "stdout_contains" in expected:
        success = success and expected["stdout_contains"] in result.stdout
    if "exit_code" in expected:
        success = success and result.exit_code == expected["exit_code"]
    return {
        "task_id": task["id"],
        "arm": "cli2mcp_runner",
        "model": None,
        "agent": "direct-runner",
        "replicate": 1,
        "success": success,
        "tool_calls": 1,
        "retries": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "wall_time_ms": int((time.perf_counter() - started) * 1000),
        "cli_execution_ms": result.duration_ms,
        "verification": {"passed": success},
        "execution": result.as_dict(),
    }


async def main(tasks_path: Path, root: Path) -> int:
    import yaml

    tasks = yaml.safe_load(tasks_path.read_text(encoding="utf-8"))
    records = [await run_task(task, root) for task in tasks]
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0 if all(record["success"] for record in records) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=Path, default=Path("benchmark/tasks.yaml"))
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.tasks, args.root.resolve())))
