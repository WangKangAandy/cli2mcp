"""Codex-driven trials. Reference argv is never supplied to the Agent."""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
import tomllib
import zipfile
from pathlib import Path

from .corpus import TASKS,prepare,verify
from .replay import source_hashes
from .codex_context import context_overrides


CONDITIONS={'per_cli_none':('per_cli','none'),'per_cli_framework':('per_cli','framework'),
    'per_cli_product':('per_cli','product'),'per_cli_both':('per_cli','both'),
    'unified_both':('unified','both'),'structured_product':('structured','product')}


def parse_events(events):
    totals={'input_tokens':None,'output_tokens':None,'cached_input_tokens':None}
    violations=[];completed=False;errors=[];mcp_calls=0
    for event in events:
        if event.get('type')=='turn.completed':
            completed=True
            for key in totals:
                value=event.get('usage',{}).get(key)
                if value is not None:totals[key]=(totals[key] or 0)+value
        if event.get('type') in {'error','turn.failed'}:errors.append({'kind':event['type']})
        item=event.get('item',{})
        if event.get('type')=='item.completed':
            if item.get('type') in {'command_execution','file_change'}:violations.append('local_'+item['type'])
            if item.get('type')=='mcp_tool_call':
                mcp_calls+=1
                if item.get('server')!='cli2mcp_study' and item.get('tool') not in {'list_mcp_resources','list_mcp_resource_templates','read_mcp_resource'}:
                    violations.append('other_mcp_server')
                if item.get('error'):
                    message=str(item['error']).lower()
                    errors.append({'kind':'approval' if 'approval' in message else 'tool_call_error'})
    return {**totals,'turn_completed':completed,'protocol_violations':sorted(set(violations)),
            'client_errors':errors,'mcp_calls':mcp_calls}


def read_events(path):
    events=[]
    if path.exists():
        for line in path.read_text(encoding='utf-8',errors='replace').splitlines():
            try:events.append(json.loads(line))
            except ValueError:pass
    return events


def codex_command(workspace,condition,trace,final,config,clean_context=False,source_root=None):
    root=source_root or Path(__file__).resolve().parent.parent
    executable=shutil.which('codex.cmd' if os.name=='nt' else 'codex')
    if not executable:raise RuntimeError('Codex CLI is required')
    interface,knowledge=CONDITIONS[condition]
    cmd=[executable,'exec','--ephemeral','--skip-git-repo-check','--approve-for-me','--json',
         '-C',str(workspace),'-o',str(final)]
    if clean_context:
        for key,value in context_overrides(config).items():cmd+=['-c',key+'='+value]
    for name in config.get('mcp_servers',{}):
        cmd+=['-c',f'mcp_servers.{name}.enabled=false']
    opts={'command':sys.executable,'args':[str(root/'benchmark/agent_server.py'),
        '--workspace',str(workspace),'--interface',interface,'--knowledge',knowledge,'--trace',str(trace)],
        'enabled':True,'tool_timeout_sec':60}
    for key,value in opts.items():
        cmd+=['-c',f'mcp_servers.cli2mcp_study.{key}='+json.dumps(value)]
    return cmd


def run_study(output:Path,conditions:list[str],tasks:list[str],repetitions:int=3,seed:int=20261212,
              clean_context=False,delivery='resources'):
    output=output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):raise ValueError('Use a new empty output directory')
    if repetitions<1 or set(conditions)-CONDITIONS.keys() or delivery not in {'resources','injected'}:raise ValueError('Invalid conditions/repetitions/delivery')
    chosen=[t for t in TASKS if t.id in tasks]
    if len(chosen)!=len(set(tasks)):raise ValueError('Unknown task id')
    config_path=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'config.toml'
    config=tomllib.loads(config_path.read_text(encoding='utf-8')) if config_path.exists() else {}
    order=[(t,c,r) for t in chosen for c in conditions for r in range(1,repetitions+1)]
    random.Random(seed).shuffle(order)
    private=Path('.local/agent-trials')/output.name
    private=private.resolve();private.mkdir(parents=True,exist_ok=True)
    manifest={'driver':'codex_agent','transport':'stdio','planned_runs':len(order),'seed':seed,
        'clean_context':clean_context,'knowledge_delivery':delivery,
        'conditions':conditions,'repetitions':repetitions,'source_sha256':source_hashes(),
        'model_configured':config.get('model'),'reasoning_effort':config.get('model_reasoning_effort'),
        'approval':'approve-for-me','max_execution_calls':20,'timeout_seconds':240,
        'harness_config':'Existing Codex config retained; all unrelated MCP servers disabled per invocation',
        'order':[{'task_id':t.id,'arm':c,'replicate':r} for t,c,r in order]}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    source_root=private/'source-snapshot'
    source_root.mkdir()
    with zipfile.ZipFile(output/'source-snapshot.zip','w',zipfile.ZIP_DEFLATED) as snapshot:
        for name in manifest['source_sha256']:
            data=Path(name).read_bytes()
            snapshot.writestr(name,data)
            dest=source_root/name
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
    records=[]
    with (output/'runs.jsonl').open('w',encoding='utf-8') as log:
        for task,condition,replicate in order:
            trial_id=f'{task.id}-{condition}-{replicate}'
            trial=private/trial_id;trial.mkdir()
            workspace=trial/'workspace';prepare(task,workspace)
            trace=trial/'server-trace.jsonl'
            cmd=codex_command(workspace,condition,trace,trial/'answer.md',config,clean_context,source_root)
            prompt=('This is an authorized research trial on disposable synthetic data. '
                'Use ONLY cli2mcp_study MCP tools and resources. Do not use local shell, file tools, browser, other servers, '
                'outside files, or evaluation code. Do not inspect reference solutions. '
                'The user authorizes the specified changes in the prepared workspace. '
                'All three CLIs are available: git, sqlite (python -m sqlite3), rg. '
                'All file paths refer to the tool workspace, not your local machine. '
                'You have at most 20 execution calls; finish once the task is done. '
                'Use normal approval flow; never bypass a denial. Task: '+task.prompt)
            if delivery=='injected':
                # Controlled knowledge experiment, distinct from passive Resource discovery.
                # This is documented as host injection from local Skill snapshots, NOT
                # falsely logged as Agent resources/read consumption.
                from .corpus import registrations
                from cli2mcp.skills import DEFAULT_FRAMEWORK_SKILL
                interface,knowledge=CONDITIONS[condition]
                pieces=[]
                if knowledge in {'framework','both'}:
                    text=DEFAULT_FRAMEWORK_SKILL
                    if interface=='unified':text=text.replace('Select the registered MCP tool for the CLI using the mapping in server instructions; tool aliases may differ from CLI names.',
                        'Use execute(cli=<registered CLI identity>, args=<argument array>).')
                    pieces.append(text)
                if knowledge in {'product','both'}:
                    pieces.extend((source_root/'benchmark/skills'/f'{name}.md').read_text(encoding='utf-8') for name in ['git','sqlite','rg'])
                prompt+='\n\nHost-supplied usage documentation:\n'+'\n\n'.join(pieces)
            cmd.append(prompt)
            start=time.perf_counter();timeout=False
            with (trial/'events.jsonl').open('w',encoding='utf-8') as out,(trial/'stderr.log').open('w',encoding='utf-8') as err:
                proc=subprocess.Popen(cmd,stdout=out,stderr=err)
                try:exit_code=proc.wait(timeout=240)
                except subprocess.TimeoutExpired:
                    timeout=True
                    if os.name=='nt':subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True)
                    else:proc.terminate()
                    exit_code=proc.wait(timeout=15)
            events=parse_events(read_events(trial/'events.jsonl'))
            evidence=read_events(trace)
            executions=[r for r in evidence if r.get('kind')=='execution']
            verified=verify(task,workspace,[r['result'] for r in executions])
            record={'task_id':task.id,'cli':task.cli,'arm':condition,'replicate':replicate,
                'driver':'codex_agent','model':config.get('model'),'codex_exit_code':exit_code,
                'timed_out':timeout,'elapsed_ms':(time.perf_counter()-start)*1000,**events,
                'state_verified':verified,'verified':verified and not events['protocol_violations'] and not timeout,
                'execution_trace':executions,'resources_read':[r['uri'] for r in evidence if r.get('kind')=='resource_read']}
            records.append(record);log.write(json.dumps(record,ensure_ascii=True)+'\n');log.flush()
            print(json.dumps({'trial':trial_id,'verified':record['verified'],'calls':len(executions),'tokens':events['input_tokens']}),flush=True)
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--conditions',nargs='+',choices=list(CONDITIONS),default=['per_cli_none','per_cli_both'])
    p.add_argument('--tasks',nargs='+',default=[t.id for t in TASKS])
    p.add_argument('--repetitions',type=int,default=3)
    p.add_argument('--clean-context',action='store_true')
    p.add_argument('--delivery',choices=['resources','injected'],default='resources')
    a=p.parse_args()
    run_study(a.output,a.conditions,a.tasks,a.repetitions,clean_context=a.clean_context,delivery=a.delivery)
