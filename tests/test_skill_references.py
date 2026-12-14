import asyncio,json,sys
import pytest
from cli2mcp.config import load_config,ConfigError
from cli2mcp.server import build_server


def config(tmp_path,key='references/help.md'):
    (tmp_path/'skill.md').write_text('# CLI\n[Details](references/help.md)',encoding='utf-8')
    (tmp_path/'detail.md').write_text('# Reference content',encoding='utf-8')
    p=tmp_path/'config.json'
    p.write_text(json.dumps({'clis':[{'name':'demo','command':sys.executable,
        'skill':{'product':'skill.md','resources':{key:'detail.md'}}}]}),encoding='utf-8')
    return p


def test_declared_reference_is_exposed_and_snapshotted(tmp_path):
    s=build_server(load_config(config(tmp_path)))
    async def run():
        uris={str(r.uri) for r in await s.list_resources()}
        assert 'cli2mcp://product/demo/references/help.md' in uris
        (tmp_path/'detail.md').write_text('# Changed')
        r=await s.read_resource('cli2mcp://product/demo/references/help.md')
        assert r[0].content=='# Reference content'
    asyncio.run(run())


@pytest.mark.parametrize('key',['../credentials','/absolute','a/../b','a?x=1','a//b'])
def test_reference_uri_keys_are_explicit_relative_identifiers(tmp_path,key):
    with pytest.raises(ConfigError):load_config(config(tmp_path,key))
