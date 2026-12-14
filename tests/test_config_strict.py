import json
import pytest
from cli2mcp.config import load_config,ConfigError


@pytest.mark.parametrize('section,key,value',[
    ('server','stateless_http','false'),('server','port',True),('server','port','invalid'),
    ('cli','timeout_seconds',float('nan')),('cli','timeout_seconds',True),
    ('cli','max_concurrency',1.5),('cli','name','a/b'),('cli','tool_name','x'*65),
    ('root','schema_version',True),('cli','env',{'BAD=KEY':'value'}),
    ('cli','timeout_second',10),('server','endpoint','mcp'),
    ('cli','prefix_args',['bad\u0000argument']),('cli','command','bad\u0000command'),
    ('server','host',None),('cli','cwd',True),
])
def test_config_rejects_ambiguous_values(tmp_path,section,key,value):
    (tmp_path/'skill.md').write_text('# Skill')
    config={'server':{},'clis':[{'name':'demo','command':'demo','skill':{'product':'skill.md'}}]}
    target=config if section=='root' else config['server'] if section=='server' else config['clis'][0]
    target[key]=value
    p=tmp_path/'config.yaml';p.write_text(json.dumps(config))
    with pytest.raises(ConfigError):load_config(p)


def test_product_skill_is_a_startup_snapshot(tmp_path):
    import asyncio,sys
    from cli2mcp.server import build_server
    skill=tmp_path/'skill.md';skill.write_text('# Original')
    p=tmp_path/'config.json';p.write_text(json.dumps({'clis':[{'name':'demo','command':sys.executable,'skill':{'product':'skill.md'}}]}))
    server=build_server(load_config(p))
    skill.write_text('# Changed after startup')
    assert asyncio.run(server.read_resource('cli2mcp://product/demo'))[0].content=='# Original'
