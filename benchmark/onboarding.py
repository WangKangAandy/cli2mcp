"""Measure actual registration artifacts, not hypothetical developer effort."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import tempfile
import yaml

from .corpus import TASKS,prepare,verify,git_env
from .maintenance import core_hash
from cli2mcp.config import load_config
from cli2mcp.server import build_server


async def experiment(output):
    before=core_hash();rows=[]
    for name in ['git','sqlite','rg']:
        task=next(t for t in TASKS if t.cli==name)
        skill=(Path(__file__).with_name('skills')/(name+'.md')).read_text(encoding='utf-8')
        registration={'name':name,'command':'python' if name=='sqlite' else name,
            'cwd':'workspace','skill':{'product':'skill.md'}}
        if name=='sqlite':registration['prefix_args']=['-m','sqlite3']
        if name=='git':registration['env']=git_env()
        text=yaml.safe_dump({'schema_version':1,'clis':[registration]},sort_keys=False)
        with tempfile.TemporaryDirectory(prefix='cli2mcp-onboarding-') as folder:
            root=Path(folder);work=root/'workspace';prepare(task,work)
            (root/'config.yaml').write_text(text,encoding='utf-8')
            (root/'skill.md').write_text(skill,encoding='utf-8')
            server=build_server(load_config(root/'config.yaml'))
            results=[]
            for args in task.reference_args:
                result=await server.call_tool(name,{'args':list(args)})
                results.append(result.structuredContent)
            passed=verify(task,work,results)
        after=core_hash()
        core_changes=sum(before.get(k)!=after.get(k) for k in before.keys()|after.keys())
        (output/(name+'.yaml')).write_text(text,encoding='utf-8')
        (output/(name+'-skill.md')).write_text(skill,encoding='utf-8')
        rows.append({'cli':name,'task_id':task.id,'verified':passed,
            'config_bytes':len(text.encode()),'config_nonblank_lines':sum(bool(l.strip()) for l in text.splitlines()),
            'skill_bytes':len(skill.encode()),'skill_nonblank_lines':sum(bool(l.strip()) for l in skill.splitlines()),
            'config_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'skill_sha256':hashlib.sha256(skill.encode()).hexdigest(),
            'production_core_changed_files':core_changes,'human_minutes':None})
    (output/'summary.json').write_text(json.dumps({'rows':rows,'core_sha256':before,
        'scope':'Observed artifact sizes and config-only integration for three prepared CLI tasks. No developer time study.',
        'reproduction':'The runner prepares workspace/ and skill.md beside each consumed config in a temporary directory; exported files show those exact contents.'},indent=2),encoding='utf-8')
    return rows


def run(output):
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):raise ValueError('Use a fresh output directory')
    return asyncio.run(experiment(output))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    r=run(p.parse_args().output);print(json.dumps(r))
