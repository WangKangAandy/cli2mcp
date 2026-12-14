"""Run from the project root with a separate pinned upstream checkout.

python -m benchmark.scanner_probe CHECKOUT DUCKDB_EXE FRESH_OUTPUT
"""
import asyncio
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PIN = '0a9ca106c99374e5adb129d1e8ee7d155a71496c'
def main(checkout, duck, out):
    assert subprocess.check_output(['git','-C',checkout,'rev-parse','HEAD'],text=True).strip()==PIN
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(checkout/'src'))
    from cli2mcp.scanner import scan
    from cli2mcp.server import create_server
    os.environ['PATH']=str(duck.parent)+os.pathsep+os.environ['PATH']
    results=[]
    old=Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        for name in ['git','rg','duckdb']:
            descriptor=scan(name)
            path=out/(name+'.json')
            path.write_text(json.dumps(descriptor,indent=2))
            row={'cli':name,'version':subprocess.check_output([name,'--version'],text=True).splitlines()[0],
                 'descriptor_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                 'descriptor_entries':len(descriptor['tools'])}
            try:
                server=create_server(path)
                tools=asyncio.run(server.list_tools())
                row['registered']=len(tools)
                row['schema_keys']={t.name:list(t.inputSchema['properties']) for t in tools}
                if name=='duckdb':
                    for suffix,fmt in [('json','JSON, ARRAY true'),('tsv',"CSV, HEADER, DELIMITER '\\t'")]:
                        Path('orders.csv').write_text('city,units\n"North,west",2\nSouth,5\nSouth,5\n')
                        sql=f"COPY (FROM 'orders.csv') TO 'report.{suffix}' (FORMAT {fmt});"
                        asyncio.run(server.call_tool('duckdb',{'c':sql}))
                        dest=Path('report.'+suffix)
                        if suffix=='json':
                            row['json_state_ok']=json.loads(dest.read_bytes())==[{'city':'North,west','units':2},{'city':'South','units':5},{'city':'South','units':5}]
                        else:
                            with dest.open() as f: row['tsv_state_ok']=list(csv.reader(f,delimiter='\t'))==[['city','units'],['North,west','2'],['South','5'],['South','5']]
            except Exception as exc:
                row['error_type']=type(exc).__name__
                row['error']=str(exc)[:150]
            results.append(row)
        os.chdir(old)
    (out/'summary.json').write_text(json.dumps({'upstream':PIN,'method':'fresh unedited descriptors; in-process registration, trusted DuckDB calls, no model','results':results},indent=2))
if __name__=='__main__':main(*(Path(v).resolve() for v in sys.argv[1:]))
