"""Wire-level integration tests using the official MCP client."""
import asyncio
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


async def exercise(read, write):
    async with ClientSession(read,write) as client:
        initialized=await client.initialize()
        assert initialized.serverInfo.version=='0.2.0'
        tools=await client.list_tools()
        assert {t.name for t in tools.tools}=={'alpha','beta','absent','slow'}
        res=await client.read_resource('cli2mcp://product/alpha')
        assert res.contents[0].text=='# Product knowledge'
        for name,args,code,kind in [
            ('alpha',['-c','print("first")'],0,None),
            ('beta',[],0,None),
            ('alpha',['-c','import sys;print("partial");sys.exit(7)'],7,None),
            ('absent',[],None,'spawn_error'),
            ('slow',['-c','import time;print("early",flush=True);time.sleep(30)'],None,'timeout'),
        ]:
            r=await client.call_tool(name,{'args':args})
            output=r.structuredContent
            assert output is not None, f'{name}: missing structured CLI result: {r.content!r}'
            assert r.isError == (code!=0), (
                f"{name}: expected exit={code}, got exit={output['exit_code']} "
                f"type={output['error_type']} elapsed={output['duration_ms']}ms")
            assert r.structuredContent['exit_code']==code
            assert r.structuredContent['error_type']==kind
            assert json.loads(r.content[0].text)==r.structuredContent
            if name=='beta':assert r.structuredContent['stdout'].strip()=='second'
            if kind=='timeout':assert 'early' in r.structuredContent['stdout']


@pytest.mark.parametrize('transport',['stdio','streamable-http'])
def test_real_transport_roundtrip(tmp_path,transport):
    skill=tmp_path/'skill.md';skill.write_text('# Product knowledge',encoding='utf-8')
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    config={'server':{'transport':transport,'host':'127.0.0.1','port':port},'clis':[
        {'name':'alpha','command':sys.executable,'skill':{'product':str(skill)}},
        {'name':'slow','command':sys.executable,'timeout_seconds':4,'skill':{'product':str(skill)}},
        {'name':'beta','command':sys.executable,'prefix_args':['-c','print("second")'],'skill':{'product':str(skill)}},
        {'name':'absent','command':'cli2mcp-does-not-exist','skill':{'product':str(skill)}}]}
    path=tmp_path/'config.json';path.write_text(json.dumps(config),encoding='utf-8')
    command=[sys.executable,'-m','cli2mcp','--config',str(path)]
    async def run_stdio():
        async with stdio_client(StdioServerParameters(command=command[0],args=command[1:])) as (r,w):
            await exercise(r,w)
    async def run_http(proc):
        for _ in range(100):
            assert proc.poll() is None, 'HTTP child exited before ready'
            try:
                r,w=await asyncio.open_connection('127.0.0.1',port)
                w.close();await w.wait_closed();break
            except OSError:await asyncio.sleep(.1)
        else:raise AssertionError('HTTP startup timed out')
        async with streamable_http_client(f'http://127.0.0.1:{port}/mcp') as (r,w,_):
            await exercise(r,w)
    if transport=='stdio':asyncio.run(run_stdio())
    else:
        with (tmp_path/'http.log').open('w',encoding='utf-8') as log:
            proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
            try:asyncio.run(run_http(proc))
            finally:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
