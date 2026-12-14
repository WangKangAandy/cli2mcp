"""Controlled CLI evolution experiment; reports changes, never invented labor time."""
import argparse
import asyncio
import difflib
import hashlib
import json
from pathlib import Path
import sys

from mcp.server.fastmcp import FastMCP
from cli2mcp.config import CLIConfig
from cli2mcp.service import ExecutionService
from cli2mcp.runner import ExecutionOutput


MAPPINGS={
    1:{'create':{'command':'create','flag':'--name'},'list':{'command':'list'}},
    2:{'create':{'command':'create','flag':'--name'},'list':{'command':'list'},'count':{'command':'count'}},
    3:{'create':{'command':'add','flag':'--label'},'list':{'command':'list'},'count':{'command':'count'}},
}
SKILLS={1:'records create --name <value>\nrecords list\n',
        2:'records create --name <value>\nrecords list\nrecords count\n',
        3:'records add --label <value>\nrecords list\nrecords count\n'}


def service(work,version):
    return ExecutionService((CLIConfig('records',sys.executable,'records',
        prefix_args=(str(Path(__file__).with_name('fixtures')/'versioned_cli.py'),'--version-contract',str(version)),cwd=work),))


def structured(executor,mapping):
    server=FastMCP('declarative-command-wrapper')
    for tool,spec in mapping.items():
        def handler(s):
            if 'flag' in s:
                async def with_name(name:str)->ExecutionOutput:
                    return ExecutionOutput.from_result(await executor.execute('records',[s['command'],s['flag'],name]))
                return with_name
            async def no_args()->ExecutionOutput:
                return ExecutionOutput.from_result(await executor.execute('records',[s['command']]))
            return no_args
        server.add_tool(handler(spec),name=tool)
    return server


def delta(a,b):
    lines=list(difflib.ndiff(a.splitlines(),b.splitlines()))
    return {'added_lines':sum(l.startswith('+ ') for l in lines),'removed_lines':sum(l.startswith('- ') for l in lines)}


def core_hash():
    root=Path(__file__).resolve().parent.parent/'cli2mcp'
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob('*.py')}


async def experiment(output):
    before=core_hash()
    for v in [1,2,3]:
        (output/f'mapping-v{v}.json').write_text(json.dumps(MAPPINGS[v],indent=2)+'\n')
        (output/f'skill-v{v}.md').write_text(SKILLS[v])
    added=output/'additive';added.mkdir();(added/'records.json').write_text('["first","second"]')
    exe=service(added,2)
    r=await exe.execute('records',['count'])
    old=structured(exe,MAPPINGS[1])
    has_count='count' in {t.name for t in await old.list_tools()}
    updated=structured(exe,MAPPINGS[2])
    mapped=await updated.call_tool('count',{})
    argv=output/'breaking-argv';argv.mkdir();a=service(argv,3)
    old_argv=await a.execute('records',['create','--name','new'])
    new_argv=await a.execute('records',['add','--label','new'])
    wrapped=output/'breaking-structured';wrapped.mkdir();b=service(wrapped,3)
    old_structured=await structured(b,MAPPINGS[2]).call_tool('create',{'name':'new'})
    new_structured=await structured(b,MAPPINGS[3]).call_tool('create',{'name':'new'})
    report={'scope':'controlled_fixture_not_human_effort','adapter_core_unchanged':core_hash()==before,
        'adapter_source_sha256':before,'measured_developer_hours':None,
        'additive':{'argv_new_command_verified':r.exit_code==0 and json.loads(r.stdout)=={'count':2},
            'old_structured_has_new_tool':has_count,
            'updated_structured_count_verified':json.loads(mapped[1]['stdout'])=={'count':2}},
        'breaking':{'old_argv_exit_code':old_argv.exit_code,
            'updated_argv_verified':new_argv.exit_code==0 and json.loads((argv/'records.json').read_text())==['new'],
            'old_structured_exit_code':old_structured[1]['exit_code'],
            'updated_structured_verified':new_structured[1]['exit_code']==0 and json.loads((wrapped/'records.json').read_text())==['new']},
        'changes':{'additive_mapping':delta(json.dumps(MAPPINGS[1],indent=2),json.dumps(MAPPINGS[2],indent=2)),
            'breaking_mapping':delta(json.dumps(MAPPINGS[2],indent=2),json.dumps(MAPPINGS[3],indent=2)),
            'additive_skill':delta(SKILLS[1],SKILLS[2]),'breaking_skill':delta(SKILLS[2],SKILLS[3])},
        'limitations':['Synthetic three-version CLI; not a longitudinal field study.',
            'Both approaches keep their generic core unchanged; structured wrapper edits mapping data.',
            'Native argv accepts new syntax but stale instructions still fail on breaking changes.',
            'No automatic command learning or human time saving is established.']}
    (output/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


def run(output:Path):
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):raise ValueError('Use an empty output directory')
    return asyncio.run(experiment(output))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    r=run(p.parse_args().output)
    print(json.dumps({'core_unchanged':r['adapter_core_unchanged'],'additive':r['additive'],'breaking':r['breaking']}))
