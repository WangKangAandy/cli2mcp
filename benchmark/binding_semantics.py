"""Diagnostic for the distinction between byte integrity and command compatibility.

Windows x64. Pass the cached jq release fixture (see binding_lifecycle.prepare),
the jq NEWS.md bytes from the pinned 1.8.1 commit, and a fresh output filename.
"""
import asyncio
from pathlib import Path
import tempfile
import sys
from unittest.mock import patch

from .binding_lifecycle import REPO, REVISIONS, fixture, sha, sources, write
from cli2mcp.config import load_config
from cli2mcp.binding_http import build_binding_server


async def run(cache, notes, output):
    if output.exists():
        raise ValueError("Choose a fresh output")
    document = notes.read_bytes()
    if b'Add `trim/0`' not in document:
        raise ValueError("Expected the release notes introducing trim/0")
    uri = sources('1.8.1')[1].replace('README.md', 'NEWS.md')
    def fetch(url, limit):
        if url == uri and len(document) <= limit:
            return document
        return fixture(cache, url, limit)
    rows = []
    with tempfile.TemporaryDirectory() as folder, patch('cli2mcp.bindings.fetch', fetch):
        d = Path(folder)
        write(d/'server.json', {'clis': []})
        write(d/'policy.json', {'public_url':'http://localhost:8080','state_dir':'state',
              'admin_sha256':'1'*64,'existing':{},'release_repositories':['jqlang/jq']})
        server = build_binding_server(load_config(d/'server.json'), d/'policy.json')
        store = server.bindings
        try:
            for v in ['1.7.1','1.8.1']:
                asset = sources(v)[0]
                rid = await store.submit('jq', asset, uri)
                await store.propose(rid, 'release', asset, REVISIONS[v][1])
                await store.approve(rid)
                text = list(await server.read_resource('cli2mcp://product/jq'))[0].content
                assert text == document.decode().replace('\r\n','\n')
                result = await server.call_tool('jq', {'args':['-n','"  sample  " | trim']})
                obj = result.structuredContent
                rows.append({'binary':v,'binary_sha256':REVISIONS[v][1],'document_sha256':sha(document),
                             'published':store.request(rid)['status']=='bound','exit_code':obj['exit_code'],
                             'stdout':obj['stdout'].strip(),'undefined_trim':'trim/0 is not defined' in obj['stderr']})
        finally: store.close()
    assert all(r['published'] for r in rows)
    assert rows[0]['exit_code']!=0 and rows[0]['undefined_trim']
    assert rows[1]['exit_code']==0 and rows[1]['stdout']=='"sample"'
    write(output, {'design':'post-hoc diagnostic; production binding methods and MCP handler in-process; trusted local source bytes; not an additional agent or HTTP timing trial',
                   'document':uri,'program_source':REPO,'filter':'"  sample  " | trim','rows':rows,'driver_sha256':sha(Path(__file__).read_bytes())})

if __name__=='__main__': asyncio.run(run(*(Path(a).resolve() for a in sys.argv[1:])))
