"""Recompute the HTTP case table from release-intended files only."""
import json
import sys
from pathlib import Path
from .http_discovery import digest, score

def report(out):
    audit=json.loads((out/'audit.json').read_bytes())
    plan=json.loads((out/'plan.json').read_bytes())
    assert audit['plan_sha256']==digest(out/'plan.json') and audit['runs_sha256']==digest(out/'runs.jsonl')
    rows=[json.loads(l) for l in (out/'runs.jsonl').read_bytes().splitlines()]
    expected=[tuple(k) for k in plan['order']]
    key=lambda r:(r['task'],r['arm'],r['rep'])
    assert len(set(expected))==len(expected) and list(map(key,rows))==list(map(key,audit['receipts']))==expected
    totals={}
    for r,a in zip(rows,audit['receipts']):
        task,arm,rep=key(r);d=out/'states'/f'{task}-{arm}-{rep}'
        assert digest(d/'orders.csv')==a['input_sha256'] and digest(d/('report.'+task))==a['output_sha256']
        assert score(d,task)==r['state_ok']==a['validated_state']
        assert len(a['target_exit_codes'])==r['warehouse_calls']
        assert not a['unexpected_completed_actions']
        s=totals.setdefault(arm,dict(sessions=0,list_requests=0,both_documents_received=0,calls=0,zero_exits=0,successful_trials=0))
        s['sessions']+=1;s['list_requests']+=r['tools_list'];s['calls']+=r['warehouse_calls']
        s['both_documents_received']+=set(a['matched_resources'])=={'cli2mcp://product/duckdb','cli2mcp://framework/remote-cli'}
        s['zero_exits']+=a['target_exit_codes'].count(0)
        ok=bool(r['turn_completed'] and r['client_exit']==0 and r['state_ok'] and r['warehouse_calls'] and not r['protocol_violation'])
        assert ok==r['success'];s['successful_trials']+=ok
    return totals
if __name__=='__main__':print(json.dumps(report(Path(sys.argv[1])),indent=2))
