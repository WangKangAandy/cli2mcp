from pathlib import Path
import asyncio


def test_structured_arm_changes_schema_not_backend(tmp_path):
    assert Path('benchmark/structured.py').is_file(), 'structured baseline missing'
    from benchmark.structured import register_structured
    from benchmark.corpus import TASKS,prepare,registrations,verify
    from cli2mcp.service import ExecutionService
    from cli2mcp.runner import ExecutionOutput
    from mcp.server.fastmcp import FastMCP
    from mcp.types import CallToolResult,TextContent
    prepare(TASKS[0],tmp_path/'work')
    service=ExecutionService(registrations(tmp_path/'work'))
    trace=[]
    async def invoke(cli,args):
        trace.append((cli,args));r=await service.execute(cli,args);o=ExecutionOutput.from_result(r)
        return CallToolResult(content=[TextContent(type='text',text=o.model_dump_json())],structuredContent=o.model_dump(),isError=r.exit_code!=0)
    async def run():
        s=FastMCP('test');register_structured(s,invoke)
        r=await s.call_tool('git_switch',{'repository':'repo','branch':'analysis','create':True})
        assert r.structuredContent['exit_code']==0
        assert trace==[('git',['-C','repo','switch','-c','analysis'])]
        assert verify(TASKS[0],tmp_path/'work',[])
        assert 'args' not in (await s.list_tools())[0].inputSchema['properties']
    asyncio.run(run())
