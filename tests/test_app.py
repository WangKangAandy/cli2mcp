from __future__ import annotations

import subprocess
import sys


def test_package_module_entrypoint_is_available() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "cli2mcp", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Expose configured CLIs through MCP" in result.stdout
