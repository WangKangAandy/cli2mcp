"""Run separately per release: python -I probe_wheel.py path/to/wheel."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile
import hashlib

async def check(wheel):
    with TemporaryDirectory() as folder:
        root=Path(folder)
        with zipfile.ZipFile(wheel) as z:z.extractall(root/'pkg')
        sys.path.insert(0,str(root/'pkg'))
        from cli2mcp.config import AppConfig,ServerConfig,CLIConfig
        from cli2mcp.server import build_server
        bad=root/'invalid.exe';bad.write_bytes(b'not a Windows executable')
        skill=root/'s.md';skill.write_text('test')
        server=build_server(AppConfig(ServerConfig(),tuple(CLIConfig(n,c,n,product_skill=skill) for n,c in
            [('invalid',str(bad)),('python',sys.executable)]),root/'config.yaml'))
        rows=[]
        for n,args in [('invalid',[])]*3+[('python',['-c','raise SystemExit(1)']),('python',['-c','pass'])]:
            r=await server.call_tool(n,{'args':args});o=r.structuredContent
            rows.append({'tool':n,'args':args,'isError':r.isError,'exit_code':o['exit_code'],'error_type':o['error_type'],'nonempty_stderr':bool(o['stderr'])})
        return {'wheel':wheel.name,'sha256':hashlib.sha256(wheel.read_bytes()).hexdigest(),'cases':rows}
if __name__=='__main__':print(json.dumps(asyncio.run(check(Path(sys.argv[1]))),indent=2))
