import asyncio
import sys
import json
from pathlib import Path
import os
import pytest


@pytest.mark.skipif(os.name != 'nt', reason='Windows supervisor receipt')
def test_existing_but_unlaunchable_binary_is_not_success(tmp_path):
    bad = tmp_path/'fixture.exe'
    bad.write_bytes(b'not a Windows executable')
    skill = tmp_path/'SKILL.md'
    skill.write_text('test')
    config = AppConfig(ServerConfig(),tuple(CLIConfig(n,c,n,product_skill=skill)
        for n,c in [('bad',str(bad)),('ok',sys.executable)]),tmp_path/'config.yaml')
    async def check():
        server = build_server(config)
        for name,args,expected,kind in [('bad',[],None,'spawn_error'),
                                        ('ok',['-c','raise SystemExit(1)'],1,None),
                                        ('ok',['-c','pass'],0,None)]:
            r = await server.call_tool(name,{'args':args})
            assert (r.isError,r.structuredContent['exit_code'],r.structuredContent['error_type']) == (expected!=0,expected,kind)
    asyncio.run(check())

from cli2mcp.runner import ProcessRunner
from cli2mcp.config import AppConfig, ServerConfig, CLIConfig
from cli2mcp.server import build_server


def test_timeout_preserves_output_emitted_before_wait():
    # Allow a busy Windows host to launch the supervisor and target before the
    # intended timeout; the target still sleeps far longer than this bound.
    result = asyncio.run(ProcessRunner(timeout_seconds=3.0).run(
        sys.executable, ['-c', 'import time; print("before-wait",flush=True); time.sleep(30)']))
    assert result.timed_out
    assert 'before-wait' in result.stdout


def test_valid_unicode_replacement_character_is_not_a_decode_error():
    result = asyncio.run(ProcessRunner().run(sys.executable,
        ['-c', 'import sys; sys.stdout.buffer.write(bytes.fromhex("efbfbd"))']))
    assert result.stdout == '\ufffd'
    assert result.encoding_replaced is False


def test_cancellation_reaps_child_before_it_can_write(tmp_path):
    marker = tmp_path / 'leaked-child.txt'
    script = tmp_path / 'child.py'
    script.write_text('import time,pathlib; time.sleep(1.5); pathlib.Path(' + repr(str(marker)) + ').write_text("leaked")')
    async def scenario():
        task = asyncio.create_task(ProcessRunner().run(sys.executable, [str(script)]))
        await asyncio.sleep(0.3)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        await asyncio.sleep(1.6)
    asyncio.run(scenario())
    assert not marker.exists(), 'cancelled CLI continued running'


def test_error_and_success_have_the_same_structured_contract(tmp_path):
    skill = tmp_path / 'SKILL.md'
    skill.write_text('# Test')
    config = AppConfig(ServerConfig(), (CLIConfig('python',sys.executable,'python',product_skill=skill),),tmp_path/'config.yaml')
    server = build_server(config)
    async def scenario():
        good = await server.call_tool('python', {'args':['-c','print("ok")']})
        bad = await server.call_tool('python', {'args':['-c','import sys; print("partial"); sys.exit(7)']})
        assert good.isError is False
        assert bad.isError is True
        assert bad.structuredContent['exit_code'] == 7
        assert 'partial' in bad.structuredContent['stdout']
        assert good.structuredContent.keys() == bad.structuredContent.keys()
        assert json.loads(bad.content[0].text) == bad.structuredContent
    asyncio.run(scenario())


def test_spawn_failure_classification_survives_mcp(tmp_path):
    skill = tmp_path / 'SKILL.md'
    skill.write_text('# Test')
    config = AppConfig(ServerConfig(), (CLIConfig('absent','cli2mcp-command-does-not-exist','absent',product_skill=skill),),tmp_path/'config.yaml')
    result = asyncio.run(build_server(config).call_tool('absent',{'args':[]}))
    assert result.isError
    assert result.structuredContent['error_type'] == 'spawn_error'


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job Object lifecycle')
def test_windows_parent_exit_cannot_leave_running_descendant(tmp_path):
    marker = tmp_path/'descendant.txt'
    child = tmp_path/'child.py'
    child.write_text('import time,pathlib;time.sleep(1.5);pathlib.Path('+repr(str(marker))+').write_text("leaked")')
    code = 'import subprocess,sys;subprocess.Popen([sys.executable,'+repr(str(child))+'])'
    async def run():
        await ProcessRunner(timeout_seconds=0.7).run(sys.executable,['-c',code])
        await asyncio.sleep(1.7)
    asyncio.run(run())
    assert not marker.exists()


def test_noninteractive_stdin_is_eof():
    r=asyncio.run(ProcessRunner(timeout_seconds=5).run(sys.executable,
        ['-c','import sys; print(repr(sys.stdin.read()))']))
    assert r.exit_code == 0
    assert r.stdout.strip() == "''"


def test_both_output_streams_are_drained_after_limit():
    r=asyncio.run(ProcessRunner(timeout_seconds=5,max_output_bytes=32).run(sys.executable,
        ['-c','import sys;sys.stdout.buffer.write(b"x"*2000000);sys.stderr.buffer.write(b"y"*2000000)']))
    assert r.exit_code == 0
    assert r.stdout == 'x'*32 and r.stderr == 'y'*32
    assert r.stdout_truncated and r.stderr_truncated


def test_cleanup_error_does_not_replace_original_cancellation(monkeypatch):
    def fail(_pid):raise OSError('simulated cleanup error')
    monkeypatch.setattr(ProcessRunner,'_terminate_process_tree',staticmethod(fail))
    async def run():
        task=asyncio.create_task(ProcessRunner().run(sys.executable,['-c','import time;time.sleep(.5)']))
        await asyncio.sleep(.1);task.cancel()
        with pytest.raises(asyncio.CancelledError):await task
    asyncio.run(run())
