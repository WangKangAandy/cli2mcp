"""Capability-equivalence replay, NOT an Agent/Skill effectiveness benchmark."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import platform
import random
import tempfile
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent
from cli2mcp.config import AppConfig, ServerConfig
from cli2mcp.runner import ExecutionOutput
from cli2mcp.service import ExecutionService
from cli2mcp.server import build_server
from .corpus import TASKS, prepare, registrations, verify


ARMS = ('direct','unified_mcp','per_cli_mcp')


def unified_server(clis):
    service=ExecutionService(clis)
    server=FastMCP('unified-reference')
    @server.tool()
    async def execute(cli: str, args: list[str]) -> ExecutionOutput:
        r=await service.execute(cli,args)
        output=ExecutionOutput.from_result(r)
        return CallToolResult(content=[TextContent(type='text',text=output.model_dump_json())],
            structuredContent=output.model_dump(),isError=r.exit_code!=0)
    return server


def source_hashes():
    root=Path(__file__).resolve().parent.parent
    return {str(p.relative_to(root)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
            for directory in ['cli2mcp','benchmark'] for p in sorted((root/directory).rglob('*'))
            if p.is_file() and p.suffix in {'.py','.md','.yaml'} and 'results' not in p.parts}


async def run_experiment(output: Path, repetitions=5, task_ids=None, seed=20261212):
    if repetitions<1:raise ValueError('repetitions must be positive')
    output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):raise ValueError('Output directory must be empty; never overwrite a run')
    selected=[t for t in TASKS if task_ids is None or t.id in task_ids]
    if not selected or (task_ids and set(task_ids)-{t.id for t in selected}):raise ValueError('Unknown or empty task selection')
    order=[(t,a,r) for t in selected for a in ARMS for r in range(1,repetitions+1)]
    random.Random(seed).shuffle(order)
    manifest={'schema_version':1,'driver':'reference_replay','transport':'in_process_sdk',
        'purpose':'Capability equivalence only; no Agent success rate, Skill effect or network latency claims',
        'seed':seed,'repetitions':repetitions,'arms':ARMS,'tasks':[t.id for t in selected],
        'planned_runs':len(order),'python':platform.python_version(),'os':platform.platform(),
        'mcp':importlib.metadata.version('mcp'),'source_sha256':source_hashes(),
        'order':[{'task_id':t.id,'arm':a,'replicate':r} for t,a,r in order]}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    records=[]
    with (output/'runs.jsonl').open('w',encoding='utf-8') as log:
        for task,arm,replicate in order:
            record={'task_id':task.id,'cli':task.cli,'arm':arm,'replicate':replicate,
                'driver':'reference_replay','model':None,'input_tokens':None,'output_tokens':None,
                'verified':False,'execution_trace':[],'error':None}
            with tempfile.TemporaryDirectory(prefix='cli2mcp-corpus-') as directory:
                workspace=Path(directory)
                try:
                    prepare(task,workspace)
                    clis=registrations(workspace)
                    service=ExecutionService(clis)
                    server=(unified_server(clis) if arm=='unified_mcp' else
                        build_server(AppConfig(ServerConfig(),clis,workspace/'config.yaml')))
                    start=time.perf_counter()
                    for args in task.reference_args:
                        if arm=='direct':result=(await service.execute(task.cli,list(args))).as_dict()
                        else:
                            call=await server.call_tool('execute' if arm=='unified_mcp' else task.cli,
                                {'cli':task.cli,'args':list(args)} if arm=='unified_mcp' else {'args':list(args)})
                            result=call.structuredContent
                        record['execution_trace'].append({'cli':task.cli,'args':list(args),'result':result})
                    record['elapsed_ms']=(time.perf_counter()-start)*1000
                    record['verified']=verify(task,workspace,[c['result'] for c in record['execution_trace']])
                except Exception as exc:
                    record['error']={'type':type(exc).__name__,'message':str(exc)}
                    record.setdefault('elapsed_ms',None)
            records.append(record)
            log.write(json.dumps(record,ensure_ascii=True)+'\n');log.flush()
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--repetitions',type=int,default=5)
    p.add_argument('--seed',type=int,default=20261212)
    a=p.parse_args()
    records=asyncio.run(run_experiment(a.output,a.repetitions,seed=a.seed))
    print(json.dumps({'runs':len(records),'verified':sum(r['verified'] for r in records)}))
    raise SystemExit(0 if all(r['verified'] for r in records) else 1)
