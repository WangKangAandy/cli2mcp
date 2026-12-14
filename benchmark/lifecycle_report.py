"""Validate per-phase observations and summarize by paired workflow, not individual calls."""
from pathlib import Path
import json
import statistics
import sys

def report(out):
    plan=json.loads((out/'plan.json').read_bytes())
    rows=[json.loads(line) for line in (out/'runs.jsonl').read_bytes().splitlines()]
    expected=[(i,arm) for i,arms in enumerate(plan['blocks'],1) for arm in arms]
    if [(r['block'],r['arm']) for r in rows]!=expected:raise ValueError('wrong trial set/order')
    for r in rows:
        if not r['success']:continue
        assert [e['phase'] for e in r['events']]==['first','reject','update','remove']
        for e in r['events']:
            assert set(e['clients'])=={'A','B'}
            for c in e['clients'].values():
                if e['phase']=='remove':assert c['absent'];continue
                v='1.8.1' if e['phase']=='update' else '1.7.1'
                assert c['cli_version']=='jq-'+v and c['doc_sha256']==plan['versions'][v][2]
                assert c['business']==[{'sku':'A','total':5},{'sku':'B','total':5}]
                assert e['to_B_business_ms']>0
                if e['phase']=='reject':assert e['candidate_rejected']
    summary={'denominator':len(rows),'unit':'scripted lifecycle on one Windows loopback host','arms':{}}
    for arm in ['static','dynamic']:
        group=[r for r in rows if r['arm']==arm];ok=[r for r in group if r['success']]
        d=summary['arms'][arm]={'n':len(group),'successful':len(ok),'counts_total':{},'human_actions':None,'timing_successful_only_ms':{}}
        for k in ['server_restarts','yaml_replacements','owner_posts','proposal_calls']:
            d['counts_total'][k]=sum(r['counts'].get(k,0) for r in ok)
        for k in ['client_config_edits','explicit_client_reinitializations']:
            d['counts_total'][k]=sum(r[k] for r in ok)
        for i,phase in enumerate(['first','reject','update']):
            x=[r['events'][i]['to_B_business_ms'] for r in ok]
            if x:d['timing_successful_only_ms'][phase]={'median':statistics.median(x),'min':min(x),'max':max(x)}
    pairs={ (r['arm'],r['block']):r for r in rows if r['success']}
    summary['paired_dynamic_minus_static_ms']={}
    for phase,index in [('first',0),('reject',1),('update',2)]:
        diffs=[pairs['dynamic',i]['events'][index]['to_B_business_ms']-pairs['static',i]['events'][index]['to_B_business_ms'] for i in range(1,len(plan['blocks'])+1) if ('dynamic',i) in pairs and ('static',i) in pairs]
        summary['paired_dynamic_minus_static_ms'][phase]={'pairs':len(diffs),'median':statistics.median(diffs) if diffs else None}
    return summary

if __name__=='__main__':print(json.dumps(report(Path(sys.argv[1])),indent=2))
