from __future__ import annotations

from pathlib import Path

import pytest

from cli2mcp.config import ConfigError, load_config


def write_config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "clis.yaml"
    path.write_text(text)
    return path


def test_load_config_resolves_relative_skill_and_cwd_paths(tmp_path: Path) -> None:
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "demo.md").write_text("# Demo")
    (tmp_path / "work").mkdir()
    config_path = write_config(
        tmp_path,
        """
server:
  name: demo
clis:
  - name: demo
    command: demo-cli
    cwd: work
    timeout_seconds: 5
    skill:
      product: skills/demo.md
""",
    )

    config = load_config(config_path)

    cli = config.clis[0]
    assert cli.name == "demo"
    assert cli.tool_name == "demo"
    assert cli.cwd == tmp_path / "work"
    assert cli.product_skill == tmp_path / "skills" / "demo.md"


def test_load_config_rejects_duplicate_tool_names(tmp_path: Path) -> None:
    (tmp_path / "skill.md").write_text("# Skill")
    config_path = write_config(
        tmp_path,
        """
clis:
  - name: one
    command: one
    tool_name: same
    skill:
      product: skill.md
  - name: two
    command: two
    tool_name: same
    skill:
      product: skill.md
""",
    )

    with pytest.raises(ConfigError, match="tool_name"):
        load_config(config_path)


def test_load_config_fails_when_product_skill_is_missing(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        """
clis:
  - name: demo
    command: demo
    skill:
      product: missing.md
""",
    )

    with pytest.raises(ConfigError, match="Product Skill"):
        load_config(config_path)


def test_load_config_rejects_invalid_tool_name(tmp_path: Path) -> None:
    (tmp_path / "skill.md").write_text("# Skill")
    config_path = write_config(
        tmp_path,
        """
clis:
  - name: demo
    tool_name: bad.name
    command: demo
    skill:
      product: skill.md
""",
    )

    with pytest.raises(ConfigError, match="tool_name"):
        load_config(config_path)
