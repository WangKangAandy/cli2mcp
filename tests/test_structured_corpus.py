import asyncio
import pytest
from benchmark.corpus import TASKS,prepare,verify
from benchmark.agent_server import build_research_server
from benchmark.structured_reference import CALLS


@pytest.mark.parametrize('task',TASKS,ids=lambda t:t.id)
def test_structured_interface_covers_target_task_actions(tmp_path,task):
    work=tmp_path/'work';prepare(task,work)
    server=build_research_server(work,'structured','product',tmp_path/'trace.jsonl')
    async def run():
        results=[]
        for name,args in CALLS[task.id]:
            r=await server.call_tool(name,args)
            assert not r.isError,r.content
            results.append(r.structuredContent)
        assert verify(task,work,results)
    asyncio.run(run())
