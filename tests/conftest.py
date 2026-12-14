from __future__ import annotations

import sys
from pathlib import Path

import pytest


@pytest.fixture
def fake_cli(tmp_path: Path) -> Path:
    script = tmp_path / "fakecli.py"
    script.write_text(
        """
import argparse
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("command")
parser.add_argument("values", nargs="*")
args = parser.parse_args()

if args.command == "echo":
    print("ARGS=" + repr(args.values))
elif args.command == "split":
    print("out")
    print("err", file=sys.stderr)
    raise SystemExit(3)
elif args.command == "sleep":
    time.sleep(float(args.values[0]))
    print("awake")
elif args.command == "large":
    print("x" * 1000)
else:
    print("unknown", file=sys.stderr)
    raise SystemExit(2)
""".strip()
    )
    return script


@pytest.fixture
def python_command(fake_cli: Path) -> list[str]:
    return [sys.executable, str(fake_cli)]
