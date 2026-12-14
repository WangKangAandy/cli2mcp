"""Explicit opt-in network check of a real published standalone binary."""
import asyncio
import hashlib
import json
import os
import platform
import secrets
import socket
import subprocess
import sys

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@pytest.mark.skipif(os.environ.get('CLI2MCP_ONLINE_RELEASE_TEST')!='1' or os.name!='nt'
                    or platform.machine().lower() not in {'amd64','x86_64'},reason='opt-in Windows x64 GitHub release download')
def test_install_call_unbind_published_jq(tmp_path):
    # Upstream sha256sum.txt, jq-1.7.1. No shell/build or use of system PATH.
    digest='7451fbbf37feffb9bf262bd97c54f0da558c63f0748e64152dd87b0a07b6d6ab'
    repo='https://github.com/jqlang/jq'
    asset=repo+'/releases/download/jq-1.7.1/jq-windows-amd64.exe'
    skill='https://github.com/jqlang/jq/blob/71c2ab509a8628dbbad4bc7b3f98a64aa90d3297/README.md'
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    origin=f'http://127.0.0.1:{port}';token=secrets.token_urlsafe(32)
    config=tmp_path/'config.json';policy=tmp_path/'policy.json';state=tmp_path/'state'/'bindings.json'
    config.write_text(json.dumps({'server':{'transport':'streamable-http','port':port},'clis':[]}))
    policy.write_text(json.dumps({'public_url':origin,'state_dir':'state','admin_sha256':hashlib.sha256(token.encode()).hexdigest(),
                                  'release_repositories':['jqlang/jq'],'existing':{}}))
    async def run():
        async with httpx.AsyncClient(base_url=origin,auth=('owner',token),headers={'Origin':origin},trust_env=False,timeout=130) as owner:
            for _ in range(100):
                try:
                    if (await owner.get('/bindings')).status_code==200:break
                except httpx.ConnectError:pass
                await asyncio.sleep(.1)
            else:pytest.fail('management service failed to start')
            async with streamable_http_client(origin+'/mcp') as (rd,wr,_), ClientSession(rd,wr) as agent:
                await agent.initialize()
                assert {t.name for t in (await agent.list_tools()).tools}=={'manage_clis','propose_cli_binding'}
                submit=await owner.post('/bindings',data=dict(action='submit',name='jq',source=repo,skill=skill))
                assert submit.status_code==303
                rid=next(iter(json.loads(state.read_bytes())['requests']))
                result=await agent.call_tool('propose_cli_binding',dict(request_id=rid,mode='release',asset=asset,sha256=digest))
                assert not result.isError
                approved=await owner.post('/bindings',data=dict(action='approve',rid=rid))
                assert approved.status_code==303,json.loads(state.read_bytes())['requests'][rid].get('error')
                assert 'jq' in {t.name for t in (await agent.list_tools()).tools}
                assert (await agent.read_resource('cli2mcp://product/jq')).contents[0].text.startswith('# jq')
                out=await agent.call_tool('jq',{'args':['-n','[1,2,3] | add']})
                assert not out.isError and out.structuredContent['stdout'].strip()=='6'
                rev=json.loads(state.read_bytes())['active']['jq']['revision']
                assert (await owner.post('/bindings',data=dict(action='remove',name='jq',revision=rev))).status_code==303
                assert 'jq' not in {t.name for t in (await agent.list_tools()).tools}
                assert (await agent.call_tool('jq',{'args':['--version']})).isError
    with (tmp_path/'server.log').open('wb') as log:
        proc=subprocess.Popen([sys.executable,'-m','cli2mcp','--config',str(config),'--bindings-policy',str(policy)],stdout=log,stderr=log)
        try:asyncio.run(run())
        finally:proc.terminate();proc.wait(timeout=10)
