"""Transport-independent execution of registered CLIs.

The production MCP adapter and research baselines share this implementation.
An instance is owned by one event loop; it contains no user/session identity.
"""
from __future__ import annotations

import asyncio
from collections.abc import Iterable

from .config import CLIConfig
from .runner import ExecutionResult, ProcessRunner


class ExecutionService:
    def __init__(self, clis: Iterable[CLIConfig]):
        self._entries = {}
        for cli in clis:
            if cli.tool_name in self._entries:
                raise ValueError(f'duplicate tool: {cli.tool_name}')
            self._entries[cli.tool_name] = (
                cli, ProcessRunner(cli.timeout_seconds, cli.max_output_bytes),
                asyncio.Semaphore(cli.max_concurrency),
            )

    async def execute(self, tool_name: str, args: list[str]) -> ExecutionResult:
        if not isinstance(args, list) or any(not isinstance(a, str) or '\x00' in a for a in args):
            raise ValueError('args must be an array of strings without NUL characters')
        cli, runner, semaphore = self._entries[tool_name]
        async with semaphore:
            return await runner.run(cli.command, [*cli.prefix_args, *args], cwd=cli.cwd, env=cli.env)
