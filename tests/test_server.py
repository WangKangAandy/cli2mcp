from __future__ import annotations

import asyncio
from pathlib import Path

from cli2mcp.config import load_config
from cli2mcp.server import build_server


def test_custom_tool_alias_has_explicit_native_cli_mapping(tmp_path):
    import sys,json
    (tmp_path/'skill.md').write_text('# Native CLI')
    path=tmp_path/'config.json'
    path.write_text(json.dumps({'clis':[{'name':'native','tool_name':'remote_alias',
        'command':sys.executable,'skill':{'product':'skill.md'}}]}))
    server=build_server(load_config(path))
    assert 'native' in server.instructions
    assert 'remote_alias' in server.instructions


def test_server_registers_one_tool_and_two_resources(tmp_path: Path, python_command: list[str]) -> None:
    (tmp_path / "framework.md").write_text("# Remote CLI")
    (tmp_path / "product.md").write_text("# Product CLI")
    command = "\n".join(python_command)
    config_path = tmp_path / "clis.yaml"
    config_path.write_text(
        f"""
server:
  name: test-server
clis:
  - name: demo
    command: {python_command[0]}
    prefix_args: [{python_command[1]!r}]
    skill:
      product: product.md
"""
    )

    server = build_server(load_config(config_path), framework_skill=tmp_path / "framework.md")

    tools = asyncio.run(server.list_tools())
    resources = asyncio.run(server.list_resources())

    assert [tool.name for tool in tools] == ["demo"]
    assert {str(resource.uri) for resource in resources} == {
        "cli2mcp://framework/remote-cli",
        "cli2mcp://product/demo",
    }


def test_server_tool_executes_registered_cli(tmp_path: Path, python_command: list[str]) -> None:
    (tmp_path / "framework.md").write_text("# Remote CLI")
    (tmp_path / "product.md").write_text("# Product CLI")
    config_path = tmp_path / "clis.yaml"
    config_path.write_text(
        f"""
server:
  name: test-server
clis:
  - name: demo
    command: {python_command[0]}
    prefix_args:
      - {python_command[1]}
    skill:
      product: product.md
"""
    )
    server = build_server(load_config(config_path), framework_skill=tmp_path / "framework.md")

    result = asyncio.run(server.call_tool("demo", {"args": ["echo", "remote value"]}))

    assert "remote value" in result.structuredContent["stdout"]
    assert result.structuredContent["exit_code"] == 0


def test_server_resource_returns_product_skill(tmp_path: Path, python_command: list[str]) -> None:
    (tmp_path / "framework.md").write_text("# Framework")
    (tmp_path / "product.md").write_text("# Product")
    config_path = tmp_path / "clis.yaml"
    config_path.write_text(
        f"""
clis:
  - name: demo
    command: {python_command[0]}
    prefix_args:
      - {python_command[1]}
    skill:
      product: product.md
"""
    )
    server = build_server(load_config(config_path), framework_skill=tmp_path / "framework.md")

    contents = asyncio.run(server.read_resource("cli2mcp://product/demo"))

    assert contents[0].content == "# Product"


def test_server_surfaces_cli_failure_as_tool_error(tmp_path: Path, python_command: list[str]) -> None:
    (tmp_path / "framework.md").write_text("# Framework")
    (tmp_path / "product.md").write_text("# Product")
    config_path = tmp_path / "clis.yaml"
    config_path.write_text(
        f"""
clis:
  - name: demo
    command: {python_command[0]}
    prefix_args:
      - {python_command[1]}
    skill:
      product: product.md
"""
    )
    server = build_server(load_config(config_path), framework_skill=tmp_path / "framework.md")

    result = asyncio.run(server.call_tool("demo", {"args": ["split"]}))
    assert result.isError is True
    assert result.structuredContent['exit_code'] == 3
