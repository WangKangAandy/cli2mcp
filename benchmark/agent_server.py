"""Research-only MCP assembly; identical backend for all study arms."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Direct launch works from a disposable workspace without installing benchmark.
if __package__ in {None,''}:
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult,TextContent
from cli2mcp.runner import ExecutionOutput
from cli2mcp.service import ExecutionService
from cli2mcp.skills import DEFAULT_FRAMEWORK_SKILL
from benchmark.corpus import registrations


def build_research_server(workspace: Path, interface: str, knowledge: str, trace: Path):
    if interface not in {'unified','per_cli','structured'} or knowledge not in {'none','framework','product','both'}:
        raise ValueError('Unknown experiment condition')
    clis=registrations(workspace)
    service=ExecutionService(clis)
    instruction='Tools operate in the prepared workspace. Available CLI identities: git, sqlite, rg.'
    if knowledge!='none':instruction+=' Usage knowledge is available in resources/list; read relevant resources when needed.'
    server=FastMCP('cli2mcp-study',instructions=instruction)
    calls=0

    def record(item):
        with trace.open('a',encoding='utf-8') as f:f.write(json.dumps(item,ensure_ascii=True)+'\n')

    async def invoke(cli,args):
        nonlocal calls
        calls+=1
        if calls>20:raise ValueError('Trial execution-call budget exhausted (20)')
        result=await service.execute(cli,args)
        record({'kind':'execution','cli':cli,'args':args,'result':result.as_dict()})
        output=ExecutionOutput.from_result(result)
        return CallToolResult(content=[TextContent(type='text',text=output.model_dump_json())],
            structuredContent=output.model_dump(),isError=result.exit_code!=0)

    if interface=='structured':
        from benchmark.structured import register_structured
        register_structured(server,invoke)
    elif interface=='unified':
        @server.tool(description='Execute one registered CLI. cli is git, sqlite, or rg. args is its argument array, excluding the configured launch prefix.')
        async def execute(cli:str,args:list[str])->ExecutionOutput:
            return await invoke(cli,args)
    else:
        for cli in clis:
            def handler(name):
                async def execute(args:list[str])->ExecutionOutput:return await invoke(name,args)
                return execute
            server.add_tool(handler(cli.name),name=cli.name,
                description=f'Execute {cli.name}. args is its argument array, excluding the configured launch prefix.')

    def resource(uri,text):
        @server.resource(uri,mime_type='text/markdown')
        def read()->str:
            record({'kind':'resource_read','uri':uri})
            return text

    if knowledge in {'framework','both'}:
        framework=DEFAULT_FRAMEWORK_SKILL
        if interface=='unified':
            framework=framework.replace('Select the registered MCP tool for the CLI using the mapping in server instructions; tool aliases may differ from CLI names.',
                'Use execute(cli=<registered CLI identity>, args=<argument array>).')
        resource('cli2mcp://framework/remote-cli',framework)
    if knowledge in {'product','both'}:
        for cli in clis:
            resource('cli2mcp://product/'+cli.name,cli.product_skill.read_text(encoding='utf-8'))
    return server


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--workspace',type=Path,required=True)
    p.add_argument('--interface',choices=['unified','per_cli','structured'],required=True)
    p.add_argument('--knowledge',choices=['none','framework','product','both'],required=True)
    p.add_argument('--trace',type=Path,required=True)
    a=p.parse_args()
    build_research_server(a.workspace,a.interface,a.knowledge,a.trace).run(transport='stdio')
