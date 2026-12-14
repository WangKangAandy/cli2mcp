from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, TextContent

from .config import AppConfig, CLIConfig
from .runner import ExecutionOutput
from .service import ExecutionService
from .skills import DEFAULT_FRAMEWORK_SKILL, FRAMEWORK_URI, read_skill, load_product_documents


def _product_uri(cli: CLIConfig) -> str:
    return f"cli2mcp://product/{cli.name}"


def _tool_description(cli: CLIConfig) -> str:
    example = '["--help"]'
    return (
        f"Execute the configured {cli.name} CLI. Pass native CLI arguments as an argv array. "
        f"Example: args={example}. Read {_product_uri(cli)} for command knowledge."
    )


def build_server(config: AppConfig, framework_skill: Path | None = None, *,
                 server_class=FastMCP, extra_instructions: str = "") -> FastMCP:
    service = ExecutionService(config.clis)
    framework_text = (
        read_skill(framework_skill) if framework_skill is not None else DEFAULT_FRAMEWORK_SKILL
    )
    instructions = (
        "This server exposes configured CLI tools. "
        f"Read {FRAMEWORK_URI} before calling them. "
        f"CLI to MCP Tool mapping: {', '.join(cli.name + ' -> ' + cli.tool_name for cli in config.clis)}."
    )
    mcp = server_class(
        config.server.name,
        instructions=instructions + extra_instructions,
        host=config.server.host,
        port=config.server.port,
        streamable_http_path=config.server.endpoint,
        stateless_http=config.server.stateless_http,
    )
    # FastMCP 1.x omits version from its public constructor. Set the underlying
    # SDK Server metadata in this one compatibility boundary; wire tests guard it.
    mcp._mcp_server.version = config.server.version

    @mcp.resource(FRAMEWORK_URI, name="remote-cli-framework", mime_type="text/markdown")
    def framework_resource() -> str:
        return framework_text

    for cli in config.clis:
        if cli.product_skill is None:
            continue

        def make_product_resource(document):
            @mcp.resource(document.uri, name=document.name, mime_type="text/markdown")
            def product_resource() -> str:
                return document.text

            return product_resource

        for document in load_product_documents(cli):
            make_product_resource(document)

        def make_execute(
            registered_cli: CLIConfig,
        ):
            async def execute(args: list[str]) -> ExecutionOutput:
                result = await service.execute(registered_cli.tool_name, args)
                output = ExecutionOutput.from_result(result)
                text = output.model_dump_json()
                return CallToolResult(
                    content=[TextContent(type='text', text=text)],
                    structuredContent=output.model_dump(),
                    isError=result.timed_out or result.exit_code != 0,
                )

            return execute

        execute = make_execute(cli)

        mcp.add_tool(
            execute,
            name=cli.tool_name,
            description=_tool_description(cli),
        )

    return mcp
