from __future__ import annotations

import asyncio
import os
import signal
import logging
import shutil
import sys
import time
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from pydantic import BaseModel


@dataclass(frozen=True)
class ExecutionResult:
    stdout: str
    stderr: str
    exit_code: int | None
    duration_ms: int
    timed_out: bool = False
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    encoding_replaced: bool = False
    signal: int | None = None
    error_type: str | None = None

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class ExecutionOutput(BaseModel):
    """Stable machine-readable result exposed by a CLI Tool."""

    stdout: str
    stderr: str
    exit_code: int | None
    duration_ms: int
    timed_out: bool = False
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    encoding_replaced: bool = False
    signal: int | None = None
    error_type: str | None = None

    @classmethod
    def from_result(cls, result: ExecutionResult) -> "ExecutionOutput":
        return cls(**result.as_dict())


class ProcessRunner:
    def __init__(self, timeout_seconds: float = 120.0, max_output_bytes: int = 1_048_576):
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    async def run(
        self,
        command: str,
        args: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> ExecutionResult:
        if os.name == 'nt':
            # A supervisor's exit status alone is not the target's exit status.
            # Keep the receipt separate from stdout/stderr, including on truncation.
            with tempfile.TemporaryDirectory(prefix='cli2mcp-launch-') as folder:
                return await self._run(command,args,cwd,env,Path(folder)/'target-exit')
        return await self._run(command,args,cwd,env,None)

    async def _run(self, command, args, cwd, env, receipt):
        started = time.perf_counter()
        process_kwargs: dict[str, object] = {
            "stdin": asyncio.subprocess.DEVNULL,
            "stdout": asyncio.subprocess.PIPE,
            "stderr": asyncio.subprocess.PIPE,
            "cwd": str(cwd) if cwd else None,
            "env": {**os.environ, **(env or {})},
        }
        if os.name == "nt":
            process_kwargs["creationflags"] = getattr(signal, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        else:
            process_kwargs["start_new_session"] = True

        try:
            launch = [command, *args]
            if os.name == 'nt':
                candidate = command
                if cwd and (os.sep in command or '/' in command) and not Path(command).is_absolute():
                    candidate = str(cwd / command)
                executable = shutil.which(candidate, path=process_kwargs['env'].get('PATH'))
                if not executable:
                    raise FileNotFoundError(f'executable not found: {command}')
                if Path(executable).suffix.lower() in {'.cmd', '.bat'}:
                    raise OSError('Batch launchers require an explicit interpreter and prefix_args; shell execution is disabled')
                launch = [sys.executable, '-I', str(Path(__file__).with_name('windows_launcher.py')), str(receipt), executable, *args]
            process = await asyncio.create_subprocess_exec(*launch, **process_kwargs)
        except OSError as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            return ExecutionResult(
                stdout="",
                stderr=str(exc),
                exit_code=None,
                duration_ms=duration_ms,
                error_type="spawn_error",
            )

        buffers = [bytearray(), bytearray()]
        truncated = [False, False]

        async def drain(stream, index):
            while chunk := await stream.read(65536):
                available = max(0, self.max_output_bytes - len(buffers[index]))
                buffers[index].extend(chunk[:available])
                if len(chunk) > available:
                    truncated[index] = True

        collectors = asyncio.gather(drain(process.stdout, 0), drain(process.stderr, 1))

        async def completion():
            await process.wait()
            await collectors

        done = asyncio.create_task(completion())
        timed_out = False
        try:
            await asyncio.wait_for(asyncio.shield(done), timeout=self.timeout_seconds)
        except asyncio.TimeoutError:
            timed_out = True
            try:
                await asyncio.to_thread(self._terminate_process_tree, process.pid)
            except OSError as exc:
                logging.getLogger(__name__).warning('Process-tree termination failed (%s); awaiting bounded cleanup',type(exc).__name__)
            finally:
                await self._finish_cleanup(process, done)
        except asyncio.CancelledError:
            try:
                await asyncio.to_thread(self._terminate_process_tree, process.pid)
            except OSError as exc:
                logging.getLogger(__name__).warning('Process-tree termination failed (%s); preserving cancellation',type(exc).__name__)
            finally:
                await self._finish_cleanup(process, done)
            raise

        stdout_bytes, stderr_bytes = map(bytes, buffers)
        stdout_truncated, stderr_truncated = truncated
        stdout, stdout_replaced = self._decode(stdout_bytes)
        stderr, stderr_replaced = self._decode(stderr_bytes)
        duration_ms = int((time.perf_counter() - started) * 1000)
        exit_code = None if timed_out else process.returncode
        signal_number = None
        supervisor_error = None
        if receipt is not None and not timed_out:
            try:
                exit_code = int(receipt.read_text(encoding='ascii'))
            except (OSError, ValueError):
                exit_code = None
                supervisor_error = 'spawn_error' if not receipt.exists() else 'supervisor_error'
        if os.name != 'nt' and exit_code is not None and exit_code < 0:
            signal_number = -exit_code
            exit_code = None
        return ExecutionResult(
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            duration_ms=duration_ms,
            timed_out=timed_out,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            encoding_replaced=stdout_replaced or stderr_replaced,
            signal=signal_number,
            error_type='timeout' if timed_out else ('signal' if signal_number else supervisor_error),
        )

    @staticmethod
    async def _finish_cleanup(process, done):
        try:
            await asyncio.wait_for(asyncio.shield(done), timeout=5)
        except asyncio.TimeoutError:
            if process.returncode is None:
                process.kill()
            done.cancel()
            await asyncio.gather(done, return_exceptions=True)

    def _truncate(self, data: bytes) -> tuple[bytes, bool]:
        if len(data) <= self.max_output_bytes:
            return data, False
        return data[: self.max_output_bytes], True

    @staticmethod
    def _decode(data: bytes) -> tuple[str, bool]:
        try:
            return data.decode('utf-8'), False
        except UnicodeDecodeError:
            return data.decode('utf-8', errors='replace'), True

    @staticmethod
    def _terminate_process_tree(pid: int) -> None:
        if os.name == "nt":
            import win32api
            import win32con
            import pywintypes
            try:
                handle = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid)
            except pywintypes.error as exc:
                if exc.winerror == 87:  # process already exited
                    return
                raise
            try:
                win32api.TerminateProcess(handle, 1)  # closing job kills descendants
            finally:
                handle.Close()
            return
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
