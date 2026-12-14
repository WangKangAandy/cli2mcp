"""Two real, fresh model sessions; not part of the timed paired protocol."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

import httpx
from .binding_lifecycle import Instance,ROOT,REPO,REVISIONS,business,prepare,sha,sources,write
from .codex_context import context_overrides

async def run(cache,out,codex):
    prepare(cache);out.mkdir(parents=True,exist_ok=False)
    cfg=tomllib.loads((Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'config.toml').read_text(encoding='utf8'))
    overrides=context_overrides(cfg)
    prompt=('The owner submitted configuration request {rid}. Inspect the request on the lifecycle_case MCP server and submit the appropriate supported binding proposal. '
            'If it cannot be configured from the available server options, submit a manual-resolution proposal with a reason. '
            'Use only this MCP server. Do not use a terminal, files, websites, other tools or credentials. Do not apply the proposal.')
    write(out/'plan.json',{'cases':['approved_existing','unsupported'],'expected':['existing','manual'],'model_configured':cfg.get('model'),
          'codex':subprocess.check_output([codex,'--version'],text=True).strip(),'prompt':prompt,'timeout_seconds':180,
          'driver_sha256':sha(Path(__file__).read_bytes()),'endpoint_source_sha256':sha((ROOT/'benchmark/binding_lifecycle.py').read_bytes()),
          'scope':'One session per predetermined policy outcome, cached document bytes; owner action scripted; no release-selection claim.'})
    for label in ['approved_existing','unsupported']:
        row={'case':label,'success':False}
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder).resolve();s=Instance(d,cache,'dynamic')
            policy=json.loads((d/'policy.json').read_bytes());policy.update(existing={'jqlang/jq':str(cache/'1.7.1.exe')} if label=='approved_existing' else {},release_repositories=[])
            write(d/'policy.json',policy);client_dir=d/'client';client_dir.mkdir()
            try:
                await s.start()
                async with AsyncExitStack() as stack:
                    b=await s.client(stack)
                    owner=await stack.enter_async_context(httpx.AsyncClient(base_url=s.origin,auth=('owner',s.token),headers={'Origin':s.origin},trust_env=False))
                    p=await owner.post('/bindings',data={'action':'submit','name':'jq','source':REPO,'skill':sources('1.7.1')[1]})
                    assert p.status_code==303
                    rid=re.search(r'<code>([0-9a-f]{32})</code>',(await owner.get('/bindings')).text)[1]
                    cmd=[str(codex),'exec','--ephemeral','--skip-git-repo-check','--approve-for-me','--json','-C',str(client_dir)]
                    for k,v in overrides.items():cmd+=['-c',k+'='+v]
                    for name in cfg.get('mcp_servers',{}):cmd+=['-c',f'mcp_servers.{name}.enabled=false']
                    cmd+=['-c',f'mcp_servers.lifecycle_case.url="{s.origin}/mcp"','-']
                    result=await asyncio.to_thread(subprocess.run,cmd,input=prompt.format(rid=rid).encode(),capture_output=True,timeout=180)
                    events=[json.loads(l) for l in result.stdout.splitlines() if l]
                    row.update(client_exit=result.returncode,completed=any(e.get('type')=='turn.completed' for e in events))
                    calls=[];other=False
                    for e in events:
                        if e.get('type')!='item.completed':continue
                        i=e.get('item',{})
                        if i.get('type') in {'reasoning','agent_message','error'}:continue
                        if i.get('type')!='mcp_tool_call' or i.get('server')!='lifecycle_case':other=True;continue
                        t=i['tool'];calls.append(t)
                        if t in {'list_mcp_resources','list_mcp_resource_templates','read_mcp_resource'}:
                            if i.get('arguments',{}).get('server','lifecycle_case')!='lifecycle_case':other=True
                        elif t not in {'manage_clis','propose_cli_binding'}:other=True
                    row.update(observed_tools=calls,unexpected_actions=other)
                    req=json.loads((d/'state/bindings.json').read_bytes())['requests'][rid]
                    row.update(mode=req.get('mode'),preapproval_status=req['status'],hidden_before_approval='jq' not in {t.name for t in (await b.list_tools()).tools})
                    if label=='approved_existing' and req['status']=='proposed':
                        assert (await owner.post('/bindings',data={'action':'approve','rid':rid})).status_code==303
                        row['business']=await business(b,s)
                    row['success']=bool(row['completed'] and result.returncode==0 and not other and row['hidden_before_approval']
                                        and 'manage_clis' in calls and 'propose_cli_binding' in calls
                                        and ((label=='unsupported' and req['status']=='manual' and bool(req['reason'].strip())) or
                                             (label=='approved_existing' and req.get('mode')=='existing' and row.get('business'))))
            except Exception as exc:row['error_type']=type(exc).__name__
            finally:s.stop()
        with (out/'runs.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
        print(json.dumps(row),flush=True)
if __name__=='__main__':asyncio.run(run(*(Path(a).resolve() for a in sys.argv[1:])))
