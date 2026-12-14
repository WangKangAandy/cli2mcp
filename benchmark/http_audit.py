"""Bind normalized wire calls, client receipts and final files after a study."""
import json
import sys
import importlib.metadata
from pathlib import Path
from benchmark.http_discovery import ROOT, SKILL, DEFAULT_FRAMEWORK_SKILL, digest, score

def audit(out):
    plan=json.loads((out/'plan.json').read_bytes())
    rows=[json.loads(l) for l in (out/'runs.jsonl').read_bytes().splitlines()]
    assert [[r['task'],r['arm'],r['rep']] for r in rows]==plan['order']
    assert all(digest(ROOT/n)==h for n,h in plan['source_sha256'].items())
    docs={'cli2mcp://product/duckdb':SKILL.read_text(encoding='utf8'),'cli2mcp://framework/remote-cli':DEFAULT_FRAMEWORK_SKILL}
    receipts=[]
    for r in rows:
        d=ROOT/'.local/http-discovery'/out.name/f"{r['task']}-{r['arm']}-{r['rep']}"
        raw=d/'trace.jsonl';assert digest(raw)==r['trace_sha256']
        wire=[json.loads(l) for l in raw.read_bytes().splitlines()]
        client=[];reads=[];codes=[];unexpected=[]
        for l in (d/'events').read_bytes().splitlines():
            e=json.loads(l);i=e.get('item',{})
            if e.get('type')!='item.completed':continue
            if i.get('type') in {'reasoning','agent_message','error'}:continue
            if i.get('type')!='mcp_tool_call' or i.get('server')!='case_study':
                unexpected.append(i.get('type'));continue
            a=i.get('arguments',{});t=i.get('tool');result=i.get('result') or {}
            if t=='warehouse':
                client.append(a);codes.append((result.get('structured_content') or {}).get('exit_code'))
            elif t=='read_mcp_resource':
                msg=json.loads(result['content'][0]['text']);uri=a['uri']
                assert a['server']==msg['server']=='case_study' and msg['contents'][0]['text']==docs[uri]
                reads.append(uri)
            elif t not in {'list_mcp_resources','list_mcp_resource_templates'} or a.get('server','case_study')!='case_study':
                unexpected.append(t)
        assert client==[w['args'] for w in wire if w['method']=='tools/call']
        work=d/'server';artifact=work/('report.'+r['task'])
        state=score(work,r['task']) and (work/'orders.csv').read_bytes()==b'city,units\n"North,west",2\nSouth,5\nSouth,5\n'
        assert not unexpected and state==r['state_ok']
        receipts.append({'task':r['task'],'arm':r['arm'],'rep':r['rep'],'matched_resources':reads,'target_exit_codes':codes,
                         'validated_state':state,'input_sha256':digest(work/'orders.csv'),'output_sha256':digest(artifact) if artifact.exists() else None,
                         'client_log_sha256':digest(d/'events'),'unexpected_completed_actions':unexpected})
    doc={'plan_sha256':digest(out/'plan.json'),'runs_sha256':digest(out/'runs.jsonl'),'end_of_run_source_matches':True,
         'additional_source_hash_at_audit':digest(ROOT/'benchmark/codex_context.py'),'audit_environment':{p:importlib.metadata.version(p) for p in ['mcp','uvicorn','duckdb-cli','pywin32']},'receipts':receipts}
    (out/'audit.json').write_text(json.dumps(doc,indent=2))
if __name__=='__main__':audit(Path(sys.argv[1]))
