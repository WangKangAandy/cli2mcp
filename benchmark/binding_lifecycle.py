"""Paired Windows loopback lifecycle experiment. No public network during timed trials.

prepare: python -m benchmark.binding_lifecycle prepare CACHE
run: python -m benchmark.binding_lifecycle run CACHE FRESH_OUTPUT
"""
import asyncio
from collections import Counter
from contextlib import AsyncExitStack, asynccontextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version

import httpx
import yaml
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from cli2mcp import bindings
from cli2mcp.binding_http import build_binding_server
from cli2mcp.config import load_config
from cli2mcp.server import build_server

ROOT=Path(__file__).resolve().parents[1]
REPO='https://github.com/jqlang/jq'
REVISIONS={
    '1.7.1':('71c2ab509a8628dbbad4bc7b3f98a64aa90d3297','7451fbbf37feffb9bf262bd97c54f0da558c63f0748e64152dd87b0a07b6d6ab','add9e9e77e47eda850a04a076e76761ea280f47daee2ac535e54d26ffce15939'),
    '1.8.1':('4467af7068b1bcd7f882defff6e7ea674c5357f4','23cb60a1354eed6bcc8d9b9735e8c7b388cd1fdcb75726b93bc299ef22dd9334','8d8885652b071a412749c366eb960dd54e76ab3232a98826a14e9a44083df716')}
sha=lambda b:hashlib.sha256(b).hexdigest()
def sources(v):
    return (f'{REPO}/releases/download/jq-{v}/jq-windows-amd64.exe',
            f'https://raw.githubusercontent.com/jqlang/jq/{REVISIONS[v][0]}/README.md')
def write(p,obj):p.write_text(json.dumps(obj,indent=2),encoding='utf8')
def fixture(cache,url,limit):
    for v,(_,exe,doc) in REVISIONS.items():
        for u,ext,h in zip(sources(v),('exe','md'),(exe,doc)):
            if u==url:
                b=(cache/(v+'.'+ext)).read_bytes()
                if len(b)>limit or sha(b)!=h:raise ValueError('Invalid cached fixture')
                return b
    raise ValueError('No fixture for URL')
def prepare(cache):
    cache.mkdir(parents=True,exist_ok=True)
    for v in REVISIONS:
        for url,ext,expected in zip(sources(v),('exe','md'),REVISIONS[v][1:]):
            p=cache/(v+'.'+ext)
            if not p.exists():
                data=bindings.fetch(url,64<<20)
                if sha(data)!=expected:raise ValueError('Upstream hash mismatch')
                p.write_bytes(data)
            fixture(cache,url,64<<20)

def serve(root,cache,arm):
    bindings.fetch=lambda url,limit:fixture(cache,url,limit)
    cfg=load_config(root/'server.yaml')
    app=build_binding_server(cfg,root/'policy.json') if arm=='dynamic' else build_server(cfg)
    asyncio.run(app.run_streamable_http_async())

class Instance:
    def __init__(self,d,cache,arm):
        self.d,self.cache,self.arm=d,cache,arm
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.origin=f'http://127.0.0.1:{self.port}';self.token=secrets.token_urlsafe()
        self.config([]);self.proc=None
        write(d/'policy.json',dict(public_url=self.origin,state_dir='state',admin_sha256=sha(self.token.encode()),
                                   existing={},release_repositories=['jqlang/jq']))
        self.source=d/'orders.json'
        write(self.source,[{'sku':'A','units':2},{'sku':'B','units':5},{'sku':'A','units':3}])
    def config(self,entries):
        p=self.d/'server.yaml';tmp=p.with_suffix('.tmp')
        tmp.write_text(yaml.safe_dump({'server':{'transport':'streamable-http','port':self.port},'clis':entries}));tmp.replace(p)
    async def start(self):
        with (self.d/'server.log').open('ab') as log:
            self.proc=subprocess.Popen([sys.executable,'-m','benchmark.binding_lifecycle','serve',str(self.d),str(self.cache),self.arm],cwd=ROOT,stdout=log,stderr=log)
        for _ in range(300):
            if self.proc.poll() is not None:raise RuntimeError('server failed to start')
            try:
                with socket.create_connection(('127.0.0.1',self.port),.1):return
            except OSError:await asyncio.sleep(.025)
        raise TimeoutError('server startup')
    def stop(self):
        if self.proc and self.proc.poll() is None:self.proc.terminate();self.proc.wait(timeout=10)
    async def client(self,stack):
        r,w,_=await stack.enter_async_context(streamable_http_client(self.origin+'/mcp'))
        c=await stack.enter_async_context(ClientSession(r,w));await c.initialize();return c

async def business(client,instance):
    r=await client.call_tool('jq',{'args':['-c','group_by(.sku)|map({sku:.[0].sku,total:map(.units)|add})',str(instance.source)]})
    assert not r.isError and r.structuredContent['exit_code']==0
    obj=json.loads(r.structuredContent['stdout'])
    assert obj==[{'sku':'A','total':5},{'sku':'B','total':5}]
    return obj

async def trial(d,cache,arm,row):
    s=Instance(d,cache,arm);events=row['events'];counts=Counter();row['counts']=counts
    async def reload(entries):
        s.config(entries);counts['yaml_replacements']+=1;s.stop();await s.start();counts['server_restarts']+=1
    try:
        await s.start()
        async with AsyncExitStack() as stack:
            a,b=await s.client(stack),await s.client(stack)
            owner=await stack.enter_async_context(httpx.AsyncClient(base_url=s.origin,auth=('owner',s.token),headers={'Origin':s.origin},trust_env=False))
            for c in (a,b):assert 'jq' not in {t.name for t in (await c.list_tools()).tools}
            for phase,v in [('first','1.7.1'),('reject','1.8.1'),('update','1.8.1'),('remove','1.8.1')]:
                url,skill=sources(v);expected='0'*64 if phase=='reject' else REVISIONS[v][1]
                started=time.perf_counter();event={'phase':phase};events.append(event)
                if arm=='static':
                    if phase=='remove':await reload([])
                    else:
                        doc=fixture(cache,skill,512<<10);binary=fixture(cache,url,64<<20)
                        if sha(binary)!=expected:
                            assert phase=='reject';event['candidate_rejected']=True
                        else:
                            loc=d/v;loc.mkdir();exe=loc/'jq.exe';exe.write_bytes(binary);md=loc/'SKILL.md';md.write_bytes(doc)
                            assert subprocess.check_output([exe,'--version'],text=True).strip()=='jq-'+v
                            await reload([{'name':'jq','command':str(exe),'skill':{'product':str(md)}}])
                elif phase=='remove':
                    html=(await owner.get('/bindings')).text
                    revision=re.search(r'name="revision" value="([0-9a-f]{32})"',html)[1]
                    response=await owner.post('/bindings',data={'action':'remove','name':'jq','revision':revision})
                    assert response.status_code==303;counts['owner_posts']+=1
                else:
                    resp=await owner.post('/bindings',data={'action':'submit','name':'jq','source':url,'skill':skill})
                    assert resp.status_code==303;counts['owner_posts']+=1
                    html=(await owner.get('/bindings')).text
                    rid=re.search(r'<code>([0-9a-f]{32})</code>',html)[1]
                    info=await a.call_tool('manage_clis',{'request_id':rid})
                    assert info.structuredContent['release_allowed']
                    proposal=await a.call_tool('propose_cli_binding',{'request_id':rid,'mode':'release','asset':url,'sha256':expected})
                    assert not proposal.isError;counts['proposal_calls']+=1
                    resp=await owner.post('/bindings',data={'action':'approve','rid':rid});counts['owner_posts']+=1
                    if phase=='reject':
                        assert resp.status_code==400 and 'SHA256 mismatch' in resp.text;event['candidate_rejected']=True
                    else:assert resp.status_code==303
                event['clients']={}
                for label,c in [('B',b),('A',a)]:
                    names=[t.name for t in (await c.list_tools()).tools]
                    receipts=event['clients'][label]={}
                    if phase=='remove':
                        assert 'jq' not in names and 'cli2mcp://product/jq' not in {str(x.uri) for x in (await c.list_resources()).resources}
                        assert (await c.call_tool('jq',{'args':['--version']})).isError
                        receipts['absent']=True
                    else:
                        assert 'jq' in names
                        actual='1.7.1' if phase=='reject' else v
                        doc=(await c.read_resource('cli2mcp://product/jq')).contents[0].text
                        receipts['doc_sha256']=sha(doc.encode())
                        assert receipts['doc_sha256']==REVISIONS[actual][2]
                        receipts['business']=await business(c,s)
                        if label=='B':event['to_B_business_ms']=round((time.perf_counter()-started)*1000,2)
                        result=await c.call_tool('jq',{'args':['--version']})
                        receipts['cli_version']=result.structuredContent['stdout'].strip()
                        assert receipts['cli_version']=='jq-'+actual
            row.update(success=True,client_config_edits=0,explicit_client_reinitializations=0)
    finally:s.stop()

async def run(cache,out):
    if os.name!='nt':raise RuntimeError('This fixture pins Windows x64 release files')
    prepare(cache);out.mkdir(parents=True,exist_ok=False)
    orders=[['static','dynamic'] for _ in range(3)]+[['dynamic','static'] for _ in range(3)]
    random.Random(20261214).shuffle(orders)
    plan={'blocks':orders,'versions':REVISIONS,'deadline_metric':'after empty endpoints and two clients initialized: URL delivery to verified output at B, includes relisting and document read, excludes subsequent version check',
          'human_actions_measured':False,'human_time_measured':False,'retrieval':'identical pre-staged URL bytes; no external download latency',
          'driver_sha256':sha(Path(__file__).read_bytes()),'python':platform.python_version(),'mcp':version('mcp'),
          'cli2mcp_sources':{p.name:sha(p.read_bytes()) for p in sorted((ROOT/'cli2mcp').glob('*.py'))}}
    write(out/'plan.json',plan)
    with (out/'runs.jsonl').open('x',encoding='utf8') as f:
        for block,arms in enumerate(orders,1):
            for arm in arms:
                row={'block':block,'arm':arm,'events':[],'success':False}
                try:
                    with tempfile.TemporaryDirectory() as d:await trial(Path(d).resolve(),cache,arm,row)
                except Exception as exc:
                    row['error_type']=type(exc).__name__
                    import traceback
                    traceback.print_exc()
                f.write(json.dumps(row)+'\n');f.flush();print(block,arm,row['success'],flush=True)

if __name__=='__main__':
    action,*args=sys.argv[1:];paths=[Path(n).resolve() for n in args]
    if action=='serve':serve(paths[0],paths[1],args[2])
    elif action=='prepare':prepare(paths[0])
    elif action=='run':asyncio.run(run(*paths))
