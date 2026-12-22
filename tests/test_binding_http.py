import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sys
from contextlib import AsyncExitStack

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from cli2mcp.binding_http import build_binding_server
from cli2mcp.config import load_config


def test_owner_agent_and_two_http_clients(tmp_path,monkeypatch):
    from cli2mcp import bindings
    skill='https://raw.githubusercontent.com/example/tool/'+'1'*40+'/SKILL.md'
    source='https://github.com/example/tool'
    asset=source+'/releases/download/v1/tool'
    # Native executable supplied by the OS; only invoke --version in this fixture.
    executable=(Path(os.environ['SystemRoot'])/'System32/curl.exe') if os.name=='nt' else Path(shutil.which('curl') or '/usr/bin/curl')
    if not executable.is_file():pytest.skip('native curl fixture unavailable')
    binary=executable.read_bytes();digest=hashlib.sha256(binary).hexdigest()
    reference=skill.rsplit('/',1)[0]+'/references/commands.md'
    ref_uri='cli2mcp://product/sample/references/commands.md'
    doc=[b'# Original Skill']
    monkeypatch.setattr(bindings,'fetch',lambda url,limit:{skill:doc[0],reference:b'# Commands',asset:binary}[url])
    secret='opaque-test-owner'
    sock=socket.socket();sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1];origin=f'http://127.0.0.1:{port}'
    path=tmp_path/'config.json';path.write_text(json.dumps({'server':{'port':port,'transport':'streamable-http'},'clis':[]}))
    policy=tmp_path/'policy.json';policy.write_text(json.dumps({'state_dir':'state','public_url':origin,
        'admin_sha256':hashlib.sha256(secret.encode()).hexdigest(),'existing':{'example/tool':sys.executable},
        'release_repositories':['example/tool']}))
    config=load_config(path)
    async def exercise():
        app=build_binding_server(config,policy);store=app.bindings
        with pytest.raises(ValueError,match='writer'):build_binding_server(config,policy)
        server=uvicorn.Server(uvicorn.Config(app.streamable_http_app(),log_level='error'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with AsyncExitStack() as stack:
                for _ in range(100):
                    if server.started:break
                    await asyncio.sleep(.03)
                owner=await stack.enter_async_context(httpx.AsyncClient(base_url=origin,auth=('owner',secret),trust_env=False,timeout=30))
                async def client():
                    r,w,_=await stack.enter_async_context(streamable_http_client(origin+'/mcp'))
                    c=await stack.enter_async_context(ClientSession(r,w));await c.initialize();return c
                first,second=await client(),await client()
                async def names(c):return {t.name for t in (await c.list_tools()).tools}
                assert await names(first)=={'manage_clis','propose_cli_binding'}
                assert (await first.call_tool('manage_clis',{})).structuredContent['management_url']==origin+'/bindings'
                assert (await owner.get('/bindings',auth=None)).status_code==401
                assert (await owner.post('/bindings',data={'action':'remove'})).status_code==403
                async def post(**f):
                    return await owner.post('/bindings',data=f,headers={'Origin':origin})
                async def request_plan(mode,**extra):
                    r=await post(action='submit',name='sample',source=source,skill=skill)
                    assert r.status_code==303
                    rid=list(store.data['requests'])[-1]
                    info=(await first.call_tool('manage_clis',{'request_id':rid})).structuredContent
                    assert info['existing_available'] and info['release_allowed'] and info['architecture']
                    proposal=await first.call_tool('propose_cli_binding',{'request_id':rid,'mode':mode,**extra})
                    assert not proposal.isError
                    return rid
                assert (await post(action='submit',name='invalid',source=source,skill=skill)).status_code==303
                invalid_id=list(store.data['requests'])[-1]
                invalid=await first.call_tool('propose_cli_binding',dict(request_id=invalid_id,mode='existing',references=['../other.md']))
                assert invalid.isError and store.request(invalid_id)['status']=='pending'
                rid=await request_plan('existing',references=['references/commands.md'])
                assert 'sample' not in await names(second)
                assert (await post(action='approve',rid=rid)).status_code==303
                async def read(c):return (await c.read_resource('cli2mcp://product/sample')).contents[0].text
                assert 'sample' in await names(second) and await read(second)=='# Original Skill'
                assert ref_uri in {str(r.uri) for r in (await second.list_resources()).resources}
                assert (await second.read_resource(ref_uri)).contents[0].text=='# Commands'
                result=await second.call_tool('sample',{'args':['--version']})
                assert result.structuredContent['exit_code']==0 and 'Python' in result.structuredContent['stdout']
                old=store.revision('sample')
                # Capturing a downloaded document must not require reopening it to hash it.
                original_hash=bindings.file_hash
                def restore_only_hash(path):
                    if path.name.startswith('reference-'):
                        raise OSError('reference digest must be taken from staged bytes')
                    return original_hash(path)
                monkeypatch.setattr(bindings,'file_hash',restore_only_hash)
                original_fetch=bindings.fetch
                def unavailable(url,limit):
                    if url==reference:raise OSError('Reference unavailable')
                    return original_fetch(url,limit)
                monkeypatch.setattr(bindings,'fetch',unavailable)
                missing=await request_plan('existing',references=['references/commands.md'])
                assert (await post(action='approve',rid=missing)).status_code==400
                assert store.request(missing)['status']=='failed' and store.revision('sample')==old
                assert (await first.read_resource(ref_uri)).contents[0].text=='# Commands'
                monkeypatch.setattr(bindings,'fetch',original_fetch)
                fail=await request_plan('release',asset=asset,sha256='0'*64)
                assert (await post(action='approve',rid=fail)).status_code==400
                assert store.revision('sample')==old and await read(first)=='# Original Skill'
                # The owner submits the actual retry form. It creates a request, not an install.
                import re
                from html import unescape
                html=(await owner.get('/bindings')).text
                retry=next(f for f in re.findall(r'<form[^>]*>(.*?)</form>',html,re.S) if '用相同来源重新发起' in f)
                fields={k:unescape(v) for k,v in re.findall(r'name="([^"]+)" value="([^"]*)"',retry)}
                assert (await post(**fields)).status_code==303
                fresh=list(store.data['requests'])[-1]
                assert fresh!=fail and store.request(fresh)['status']=='pending'
                assert store.request(fresh)['base']==old and 'mode' not in store.request(fresh)
                assert store.request(fail)['status']=='failed' and store.revision('sample')==old
                doc[0]=b'# Updated Skill'
                good=await request_plan('release',asset=asset,sha256=digest,references=['references/commands.md'])
                assert (await post(action='approve',rid=good)).status_code==303
                assert await read(first)=='# Updated Skill'
                monkeypatch.setattr(bindings,'file_hash',original_hash)
                assert ref_uri in {str(r.uri) for r in (await second.list_resources()).resources}
                assert 'curl' in (await second.call_tool('sample',{'args':['--version']})).structuredContent['stdout']
                assert (await post(action='remove',name='sample',revision=old)).status_code==400
                manual=await request_plan('manual',reason='Only source build instructions available')
                assert (await post(action='approve',rid=manual)).status_code==400
        finally:
            server.should_exit=True;await task
            assert store.writer.closed
        restored=build_binding_server(config,policy)
        try:
            assert 'sample' in {t.name for t in await restored.list_tools()}
            assert list(await restored.read_resource(ref_uri))[0].content=='# Commands'
            record=restored.bindings.data['active']['sample']
            # A queued request must not switch programs after an owner update.
            lock=restored.bindings.gates.setdefault('sample',asyncio.Lock())
            await lock.acquire()
            queued=asyncio.create_task(restored.call_tool('sample',{'args':['--version']}))
            await asyncio.sleep(0)
            await restored.bindings.unbind('sample',record['revision'])
            lock.release()
            assert 'curl' in (await queued).structuredContent['stdout']
            assert 'sample' not in {t.name for t in await restored.list_tools()}
            assert 'cli2mcp://product/sample' not in {str(r.uri) for r in await restored.list_resources()}
            assert ref_uri not in {str(r.uri) for r in await restored.list_resources()}
            assert Path(record['command']).is_file()
        finally:restored.bindings.writer.close()
    asyncio.run(exercise())


def test_binding_sources_reject_unpinned_or_outside_urls():
    from cli2mcp.bindings import check_skill,source_repo
    commit='1'*40
    for url in ['https://raw.githubusercontent.com/example/repo/main/SKILL.md',
                f'https://raw.githubusercontent.com/example/repo/{commit}/../README.md',
                f'https://raw.githubusercontent.com.evil.invalid/example/repo/{commit}/SKILL.md']:
        with pytest.raises(ValueError):check_skill(url)
    assert check_skill(f'https://github.com/example/repo/blob/{commit}/SKILL.md').startswith('https://raw.githubusercontent.com/')
    for url in ['file:///bin/program','https://github.com@example.invalid/o/r','https://github.com/o/r/releases/download/../binary']:
        with pytest.raises(ValueError):source_repo(url)


def test_restart_rechecks_policy_skill_integrity_and_stale_requests(tmp_path,monkeypatch):
    from cli2mcp import bindings
    source='https://github.com/example/tool'
    skill='https://raw.githubusercontent.com/example/tool/'+'1'*40+'/SKILL.md'
    config=tmp_path/'server.json';config.write_text('{"clis":[]}')
    cfg=load_config(config)
    policy=tmp_path/'owner.json'
    rules={'public_url':'http://localhost:8080','state_dir':'s','admin_sha256':'a'*64,
           'existing':{'example/tool':sys.executable},'release_repositories':['example/tool']}
    policy.write_text(json.dumps(rules))
    fetches=[]
    def fetch(url,limit):
        fetches.append(url)
        return b'# document'
    monkeypatch.setattr(bindings,'fetch',fetch)
    async def scenario():
        store=bindings.Bindings(cfg,policy)
        try:
            rid=await store.submit('tool',source,skill)
            await store.propose(rid,'existing')
            competing=await store.submit('tool',source,skill)
            await store.propose(competing,'existing')
            pending=await store.submit('tool',source,skill)
            await store.approve(rid)
            assert all(store.request(i)['status']=='superseded' for i in (competing,pending))
            with pytest.raises(ValueError,match='Stale'):await store.approve(competing)
            queued=await store.submit('tool',source,skill)
            await store.propose(queued,'release',source+'/releases/download/v1/program','a'*64)
            revision=store.revision('tool')
        finally:store.close()
        db=tmp_path/'s'/'bindings.json'
        state=json.loads(db.read_bytes())
        state['active']['broken']={}
        db.write_text(json.dumps(state))
        store=bindings.Bindings(cfg,policy)
        try:
            from cli2mcp.binding_http import page
            assert 'tool' in store.live and 'broken' in store.unavailable
            assert 'broken' in page(store)
            await store.unbind('broken',store.revision('broken'))
            assert 'tool' in store.live and 'broken' not in store.data['active']
        finally:store.close()
        (tmp_path/'s'/revision/'SKILL.md').write_text('# changed')
        rules['release_repositories']=[];policy.write_text(json.dumps(rules))
        store=bindings.Bindings(cfg,policy)
        try:
            assert 'tool' not in store.live and 'tool' in store.unavailable
            with pytest.raises(ValueError,match='no longer approved'):await store.approve(queued)
            assert fetches==[skill]
            assert store.revision('tool')==revision
            await store.unbind('tool',revision)
            assert not store.unavailable
        finally:store.close()
    asyncio.run(scenario())

def test_restore_supersedes_only_obsolete_open_requests(tmp_path,monkeypatch):
    from cli2mcp.bindings import Bindings
    from cli2mcp.binding_http import page
    config=tmp_path/'server.json';config.write_text('{"clis":[]}')
    policy=tmp_path/'policy.json'
    policy.write_text(json.dumps(dict(public_url='http://localhost:8080',state_dir='state',
                                      admin_sha256='a'*64,existing={},release_repositories=[])))
    state=tmp_path/'state';state.mkdir()
    db=state/'bindings.json'
    # Legacy publication did not invalidate competing requests based on the empty revision.
    original=dict(name='demo',base='',repo='example/demo',source='https://github.com/example/demo',
                  skill='https://raw.githubusercontent.com/example/demo/'+'1'*40+'/SKILL.md')
    records={s:dict(original,status=s,mode='existing') for s in ('proposed','pending','failed')}
    records['current']=dict(status='pending',name='other',base='')
    active=dict(mode='existing',repo='example/demo',command=sys.executable,revision='2'*32,
                sha256='a'*64,skill_sha256='b'*64,probe_output='demo')
    db.write_text(json.dumps(dict(active={'demo':active},requests=records)))
    cfg=load_config(config)
    store=Bindings(cfg,policy)
    try:
        assert 'value="approve"' not in page(store)
        statuses={k:r['status'] for k,r in json.loads(db.read_bytes())['requests'].items()}
        assert statuses==dict(proposed='superseded',pending='superseded',failed='failed',current='pending')
    finally:store.close()
    def unexpected_commit(*args):
        pytest.fail('a reconciled store must not be rewritten at startup')
    monkeypatch.setattr(Bindings,'commit',unexpected_commit)
    Bindings(cfg,policy).close()
