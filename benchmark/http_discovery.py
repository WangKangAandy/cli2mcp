"""Cold-client discovery case: actual production ASGI app; passive wire observer."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import socket
import subprocess
import sys
import time
import tomllib

import uvicorn
import yaml

from benchmark.codex_context import context_overrides
from cli2mcp.config import load_config
from cli2mcp.server import build_server
from cli2mcp.skills import DEFAULT_FRAMEWORK_SKILL

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/'benchmark/publication/duckdb-convert/SKILL.md'
SOURCE = 'https://github.com/duckdb/duckdb-skills/blob/44dfbbb414e54187964a2212eae28495f6ae21d9/skills/convert-file/SKILL.md'
TASKS = {'json':'Convert ./orders.csv to ./report.json as a single JSON array of records.',
         'tsv':'Convert ./orders.csv to ./report.tsv as tab-separated text with one header row.'}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def serve(config, trace):
    cfg=load_config(config)
    app=build_server(cfg).streamable_http_app()
    async def observer(scope,receive,send):
        parts=[]
        async def tap():
            message=await receive()
            if message['type']=='http.request' and scope.get('method')=='POST':
                parts.append(message.get('body',b''))
                if not message.get('more_body'):
                    data=json.loads(b''.join(parts)); params=data.get('params',{})
                    # Private file; release only normalized stages and counts.
                    with trace.open('a',encoding='utf8') as f:
                        f.write(json.dumps({'method':data.get('method'),'uri':params.get('uri'),
                                            'name':params.get('name'),'args':params.get('arguments')})+'\n')
            return message
        await app(scope,tap,send)
    uvicorn.run(observer,host='127.0.0.1',port=cfg.server.port,log_level='error')

def score(work,task):
    original=[{'city':'North,west','units':2},{'city':'South','units':5},{'city':'South','units':5}]
    p=work/('report.'+task)
    if not p.is_file():return False
    try:
        if task=='json':return json.loads(p.read_bytes())==original
        with p.open(encoding='utf8',newline='') as f:
            r=csv.DictReader(f,delimiter='\t')
            return r.fieldnames==['city','units'] and list(r)==[{**v,'units':str(v['units'])} for v in original]
    except (ValueError,UnicodeError,csv.Error):return False

def run(out,codex,duck):
    out=out.resolve();out.mkdir(parents=True,exist_ok=False)
    private=ROOT/'.local/http-discovery'/out.name;private.mkdir(parents=True,exist_ok=False)
    cfgpath=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'config.toml'
    cfg=tomllib.loads(cfgpath.read_text(encoding='utf8'))
    overrides=context_overrides(cfg)
    order=[(task,arm,rep) for task in TASKS for arm in ('passive','injected') for rep in (1,2)]
    random.Random(20261213).shuffle(order)
    plan={'order':order,'tasks':TASKS,'seed':20261213,'cli_version':subprocess.check_output([duck,'--version'],text=True).strip(),
          'codex_version':subprocess.check_output([codex,'--version'],text=True).strip(),'configured_model':cfg.get('model'),
          'product_source':SOURCE,'product_sha256':digest(SKILL),'duck_executable_sha256':digest(duck),
          'source_sha256':{str(p.relative_to(ROOT)).replace(os.sep,'/'):digest(p) for p in [Path(__file__),*(ROOT/'cli2mcp').glob('*.py')]},
          'endpoint':'loopback Streamable HTTP','outcome':'correct file, unchanged input, completed turn, server tool call and no prohibited observed actions',
          'time_limit_seconds':180,'scope':'descriptive 2-task, 8-session case; both arms expose identical tools, instructions and resources'}
    (out/'plan.json').write_text(json.dumps(plan,indent=2))
    for task,arm,rep in order:
        trial=private/f'{task}-{arm}-{rep}';work=trial/'server';agent=trial/'client'
        work.mkdir(parents=True);agent.mkdir();src=work/'orders.csv'
        src.write_bytes(b'city,units\n"North,west",2\nSouth,5\nSouth,5\n');initial=digest(src)
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        config=trial/'config.yaml';trace=trial/'trace.jsonl'
        config.write_text(yaml.safe_dump({'server':{'port':port,'transport':'streamable-http'},'clis':[
            {'name':'duckdb','tool_name':'warehouse','command':str(duck),'cwd':str(work),'skill':{'product':str(SKILL)}}]}))
        cmd=[str(codex),'exec','--ephemeral','--skip-git-repo-check','--approve-for-me','--json','-C',str(agent)]
        for k,v in overrides.items():cmd+=['-c',k+'='+v]
        for name in cfg.get('mcp_servers',{}):cmd+=['-c',f'mcp_servers.{name}.enabled=false']
        cmd+=['-c',f'mcp_servers.case_study.url="http://127.0.0.1:{port}/mcp"','-']
        prompt=('Use only the available study MCP endpoint and its resources. Do not use local shell, file tools, external services, credentials, extensions or network data. Paths refer to its remote working directory. Preserve the input, order, types where representable, and duplicate rows. '+TASKS[task])
        if arm=='injected':prompt+='\nHost-provided documentation:\n'+DEFAULT_FRAMEWORK_SKILL+'\n'+SKILL.read_text(encoding='utf8')
        with (trial/'server.log').open('wb') as log:
            server=subprocess.Popen([sys.executable,'-m','benchmark.http_discovery','--serve',str(config),str(trace)],cwd=ROOT,stdout=log,stderr=log)
            try:
                for _ in range(200):
                    try:
                        with socket.create_connection(('127.0.0.1',port),.2):break
                    except OSError:
                        if server.poll() is not None:raise RuntimeError('HTTP startup failed')
                        time.sleep(.1)
                else:raise RuntimeError('HTTP server not ready')
                with (trial/'events').open('wb') as f,(trial/'stderr').open('wb') as err:
                    try:rc=subprocess.run(cmd,input=prompt.encode(),stdout=f,stderr=err,timeout=180).returncode
                    except subprocess.TimeoutExpired:rc=None
            finally:
                server.terminate();server.wait(timeout=15)
        events=[json.loads(l) for l in (trial/'events').read_bytes().splitlines() if l]
        calls=[json.loads(l) for l in trace.read_bytes().splitlines()] if trace.exists() else []
        items=[e.get('item',{}) for e in events if e.get('type')=='item.completed']
        violation=any(i.get('type') in {'command_execution','file_change','web_search','browser_action'} or
            (i.get('type')=='mcp_tool_call' and i.get('server')!='case_study' and i.get('tool') not in {'list_mcp_resources','list_mcp_resource_templates','read_mcp_resource'}) for i in items)
        uris=[c['uri'] for c in calls if c['method']=='resources/read']
        executed=sum(c['method']=='tools/call' and c['name']=='warehouse' for c in calls)
        completed=any(e.get('type')=='turn.completed' for e in events)
        ok=score(work,task) and digest(src)==initial
        row={'task':task,'arm':arm,'rep':rep,'tools_list':any(c['method']=='tools/list' for c in calls),
             'framework_requested':'cli2mcp://framework/remote-cli' in uris,'product_requested':'cli2mcp://product/duckdb' in uris,
             'warehouse_calls':executed,'state_ok':ok,'turn_completed':completed,'client_exit':rc,'protocol_violation':violation,
             'success':bool(ok and completed and executed and rc==0 and not violation),'trace_sha256':digest(trace) if trace.exists() else None}
        with (out/'runs.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
        print(json.dumps(row),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--serve',nargs=2,type=Path);p.add_argument('--output',type=Path)
    p.add_argument('--codex',type=Path);p.add_argument('--duck',type=Path);a=p.parse_args()
    if a.serve:serve(*a.serve)
    else:run(a.output,a.codex.resolve(),a.duck.resolve())
