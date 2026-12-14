"""Private Windows process supervisor; not a CLI2MCP Tool.

Join a kill-on-close Job before launching the actual CLI. Descendants inherit
membership, including when the CLI parent exits before they do. The job handle
is owned only by this supervisor. No shell or application arguments are parsed.
"""
import subprocess
import sys
from pathlib import Path


def main():
    import win32api
    import win32job

    job = win32job.CreateJobObject(None, '')
    limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limits['BasicLimitInformation']['LimitFlags'] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
    # No target process exists until membership is established.
    win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
    receipt = Path(sys.argv[1])
    try:
        child = subprocess.Popen(sys.argv[2:], shell=False)
    except OSError as exc:
        sys.stderr.buffer.write(str(exc).encode('utf-8', errors='replace'))
        sys.stderr.buffer.flush()
        return
    receipt.write_text('started', encoding='ascii')
    code = child.wait()
    receipt.write_text(str(code), encoding='ascii')
    # Keep the handle alive until process exit. Closing it explicitly here could
    # terminate this supervisor before the target exit code has been reported.
    import ctypes
    ctypes.windll.kernel32.ExitProcess(ctypes.c_uint32(code))


if __name__ == '__main__':
    main()
