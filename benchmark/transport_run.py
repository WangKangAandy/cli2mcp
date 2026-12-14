"""Local-loopback transport microbenchmark; no LLM or WAN claims."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import importlib.metadata
import json
from pathlib import Path
import platform
import random
import socket
import subprocess
import sys
import tempfile
import time

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from cli2mcp.config import load_config
from cli2mcp.service import ExecutionService


@asynccontextmanager
async def endpoint(transport,config):
    start=time.perf_counter()
    if transport=='direct':
        service=ExecutionService(load_config(config).clis)
        async def invoke(args):return (await service.execute('emit',args)).as_dict()
        yield invoke,None
    elif transport=='stdio':
        params=StdioServerParameters(command=sys.executable,args=['-m','cli2mcp','--config',str(config),'--transport','stdio'])
        async with stdio_client(params) as (r,w):
            async with ClientSession(r,w) as client:
                await client.initialize()
                async def invoke(args):return (await client.call_tool('emit',{'args':args})).structuredContent
                yield invoke,(time.perf_counter()-start)*1000
    else:
        cfg=load_config(config)
        with (config.parent/'http.log').open('w') as log:
            proc=subprocess.Popen([sys.executable,'-m','cli2mcp','--config',str(config),'--transport','streamable-http'],
                stdin=subprocess.DEVNULL,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    if proc.poll() is not None:raise RuntimeError('HTTP server exited')
                    try:
                        _,writer=await asyncio.open_connection('127.0.0.1',cfg.server.port)
                        writer.close();await writer.wait_closed();break
                    except OSError:await asyncio.sleep(.1)
                else:raise RuntimeError('HTTP startup timeout')
                async with streamable_http_client(f'http://127.0.0.1:{cfg.server.port}/mcp') as (r,w,_):
                    async with ClientSession(r,w) as client:
                        await client.initialize()
                        async def invoke(args):return (await client.call_tool('emit',{'args':args})).structuredContent
                        yield invoke,(time.perf_counter()-start)*1000
            finally:
                proc.terminate()
                try:await asyncio.to_thread(proc.wait,timeout=10)
                except subprocess.TimeoutExpired:proc.kill();await asyncio.to_thread(proc.wait)


async def run(output:Path,samples=10,sizes=None,seed=20261212):
    sizes=[0,1024,65536] if sizes is None else sizes
    if samples<1 or not sizes or any(n<0 or n>1048576 for n in sizes):raise ValueError('Invalid sample/payload range')
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):raise ValueError('Use a new output directory')
    rng=random.Random(seed);arms=['direct','stdio','streamable-http'];rng.shuffle(arms)
    (output/'manifest.json').write_text(json.dumps({'driver':'transport_microbenchmark','topology':'same-host loopback',
        'samples_per_size':samples,'sizes':sizes,'arms':arms,'seed':seed,'python':platform.python_version(),
        'os':platform.platform(),'mcp':importlib.metadata.version('mcp'),
        'limitation':'One randomized arm order; host CPU/I/O load not isolated. Descriptive observations, not causal WAN performance.'},indent=2))
    records=[]
    with tempfile.TemporaryDirectory(prefix='cli2mcp-transport-') as tmp:
        root=Path(tmp);script=root/'emit.py';script.write_text('import sys;sys.stdout.write("x"*int(sys.argv[1]))')
        skill=root/'skill.md';skill.write_text('# Emit N bytes')
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        config=root/'config.json';config.write_text(json.dumps({'server':{'host':'127.0.0.1','port':port},
            'clis':[{'name':'emit','command':sys.executable,'prefix_args':[str(script)],'max_output_bytes':max(sizes)+1024,
                     'skill':{'product':str(skill)}}]}))
        with (output/'runs.jsonl').open('w',encoding='utf-8') as log:
            for arm in arms:
                async with endpoint(arm,config) as (invoke,initialization):
                    order=[(size,rep) for size in sizes for rep in range(1,samples+1)];rng.shuffle(order)
                    for size,rep in order:
                        start=time.perf_counter();r=await invoke([str(size)])
                        elapsed=(time.perf_counter()-start)*1000
                        observed=len(r['stdout'].encode('utf-8'))
                        row={'driver':'transport_microbenchmark','transport':arm,'payload_bytes':size,'replicate':rep,
                             'client_elapsed_ms':elapsed,'cli_duration_ms':r['duration_ms'],
                             'non_cli_observed_ms':elapsed-r['duration_ms'],'connection_initialization_ms':initialization,
                             'stdout_bytes':observed,'verified':r['exit_code']==0 and observed==size}
                        log.write(json.dumps(row)+'\n');log.flush();records.append(row)
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--samples',type=int,default=10);a=p.parse_args()
    r=asyncio.run(run(a.output,a.samples));print(json.dumps({'runs':len(r),'verified':sum(x['verified'] for x in r)}))
