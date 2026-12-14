import asyncio
from pathlib import Path
import json
import pytest


def test_research_server_knowledge_is_explicit_and_has_no_answer_leak(tmp_path):
    assert Path('benchmark/agent_server.py').is_file(), 'Agent study server missing'
    from benchmark.agent_server import build_research_server
    from benchmark.corpus import TASKS,prepare
    work=tmp_path/'work';prepare(TASKS[0],work)
    async def run():
        for knowledge,count in [('none',0),('framework',1),('product',3),('both',4)]:
            server=build_research_server(work,'per_cli',knowledge,tmp_path/(knowledge+'.jsonl'))
            tools=await server.list_tools()
            assert {t.name for t in tools}=={'git','sqlite','rg'}
            resources=await server.list_resources()
            assert len(resources)==count
            assert 'release-1' not in str(tools)
        server=build_research_server(work,'unified','both',tmp_path/'unified.jsonl')
        assert [t.name for t in await server.list_tools()]==['execute']
        framework=await server.read_resource('cli2mcp://framework/remote-cli')
        assert 'execute(cli=' in framework[0].content
        result=await server.call_tool('execute',{'cli':'sqlite','args':['inventory.db','SELECT COUNT(*) FROM inventory;']})
        assert result.structuredContent['exit_code']==0
        trace=[json.loads(l) for l in (tmp_path/'unified.jsonl').read_text().splitlines() if json.loads(l)['kind']=='execution'][0]
        assert trace['kind']=='execution' and trace['cli']=='sqlite'
        assert trace['result']['stdout'].strip()=='(3,)'
    asyncio.run(run())


def test_event_parser_keeps_unknown_token_counts_null_and_flags_shell_usage():
    assert Path('benchmark/agent_run.py').is_file(), 'Codex trial driver missing'
    from benchmark.agent_run import parse_events
    r=parse_events([{'type':'item.completed','item':{'type':'command_execution','command':'echo fake'}}])
    assert r['input_tokens'] is None
    assert r['protocol_violations']==['local_command_execution']
    r=parse_events([{'type':'turn.completed','usage':{'input_tokens':300,'output_tokens':20,'cached_input_tokens':100}}])
    assert r['input_tokens']==300 and r['output_tokens']==20 and r['cached_input_tokens']==100
