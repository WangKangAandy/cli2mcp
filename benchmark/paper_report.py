"""Final paper tables from a COMPLETE run set and matching strict audit."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import statistics
import zipfile

from .agent_analyze import analyze,ci95


PAIRS=[('per_cli_framework','per_cli_none'),('per_cli_product','per_cli_none'),
       ('per_cli_both','per_cli_none'),('per_cli_both','per_cli_product'),
       ('per_cli_both','per_cli_framework'),('unified_both','per_cli_both'),
       ('structured_product','per_cli_product')]


def key(r):return r['task_id'],r['arm'],r['replicate']


def metrics(r,a):
    inp,cache=r.get('input_tokens'),r.get('cached_input_tokens')
    uncached=inp-cache if inp is not None and cache is not None and 0<=cache<=inp else None
    return {'success':float(a['valid_completed_trial_success']),
        'state_success':float(a['strict_state_verified']),
        'input_tokens':inp,'cached_input_tokens':cache,'uncached_input_tokens':uncached,
        'output_tokens':r.get('output_tokens'),'elapsed_ms':r.get('elapsed_ms'),
        'execution_calls':len(r['execution_trace']),
        'model_visible_mcp_calls':r.get('mcp_calls'),
        'resource_reads':len(r.get('resources_read',[])),
        'client_tool_errors':sum(e.get('kind')=='tool_call_error' for e in r.get('client_errors',[])),
        'cli_error_calls':sum(c['result'].get('exit_code')!=0 for c in r['execution_trace']),
        'approval_failures':a.get('approval_failures',0)}


def report(directory:Path):
    analyze(directory)  # refuses incomplete/duplicate/unexpected source runs
    audit_path=directory/'strict-audit.json'
    if not audit_path.is_file():raise ValueError('strict audit required')
    audit_document=json.loads(audit_path.read_text(encoding='utf-8'))
    if audit_document.get('audit_schema_version')!=2:
        raise ValueError('strict audit schema 2 with evidence bindings required')
    for name in ['manifest.json','runs.jsonl']:
        if audit_document.get('input_sha256',{}).get(name)!=hashlib.sha256((directory/name).read_bytes()).hexdigest():
            raise ValueError('strict audit input hash mismatch: '+name)
    archive=directory/'evaluation-source.zip'
    if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=audit_document.get('evaluation_archive_sha256'):
        raise ValueError('audit evaluation archive hash mismatch')
    with zipfile.ZipFile(archive) as snapshot:
        hashes={n:hashlib.sha256(snapshot.read(n)).hexdigest() for n in snapshot.namelist()}
        if len(snapshot.namelist())!=len(hashes) or hashes!=audit_document.get('evaluation_source_sha256'):
            raise ValueError('audit evaluation source hash mismatch')
    audit=audit_document['runs']
    runs=[json.loads(l) for l in (directory/'runs.jsonl').read_text(encoding='utf-8').splitlines() if l]
    if len(audit)!=len(runs) or len({key(r) for r in audit})!=len(audit) or {key(r) for r in audit}!={key(r) for r in runs}:
        raise ValueError('strict audit is incomplete or mismatched')
    audits={key(r):r for r in audit}
    for r in runs:
        a=audits[key(r)]
        if not set(r['protocol_violations']).issubset(a.get('protocol_violations',[])):
            raise ValueError('audit removed original protocol violations')
        completed=r['codex_exit_code']==0 and r['turn_completed'] and not r['timed_out']
        expected=bool(a['strict_state_verified'] and completed and a['events_turn_completed']
                      and a['evidence_complete'] and not a.get('protocol_violations',[]))
        if bool(a['valid_completed_trial_success'])!=expected:
            raise ValueError('audit valid-completed success contradicts trial state')
    groups=defaultdict(lambda:defaultdict(list))
    for r in runs:groups[r['arm']][r['task_id']].append(metrics(r,audits[key(r)]))
    task_means={}
    for arm,tasks in groups.items():
        task_means[arm]={}
        for task,items in tasks.items():
            task_means[arm][task]={name:statistics.mean(i[name] for i in items)
                if all(i[name] is not None for i in items) else None for name in items[0]}
    conditions=[]
    for arm,tasks in sorted(task_means.items()):
        row={'arm':arm,'tasks':len(tasks),'runs':sum(len(v) for v in groups[arm].values())}
        for metric in next(iter(tasks.values())):
            values=[t[metric] for t in tasks.values()]
            row['mean_'+metric]=statistics.mean(values) if all(v is not None for v in values) else None
        row['success_ci95']=ci95([t['success'] for t in tasks.values()])
        conditions.append(row)
    contrasts=[]
    for treatment,baseline in PAIRS:
        if treatment not in task_means or baseline not in task_means:continue
        a,b=task_means[treatment],task_means[baseline]
        if a.keys()!=b.keys():raise ValueError('Unpaired task sets across conditions')
        for metric in next(iter(a.values())):
            if any(a[t][metric] is None or b[t][metric] is None for t in a):
                difference=None;interval=None
            else:
                diffs=[a[t][metric]-b[t][metric] for t in sorted(a)]
                difference=statistics.mean(diffs);interval=ci95(diffs)
            contrasts.append({'treatment':treatment,'baseline':baseline,'metric':metric,
                'mean_difference':difference,'ci95':interval,'independent_tasks':len(a)})
    return {'total_runs':len(runs),'conditions':conditions,'contrasts':contrasts,
        'input_sha256':{name:hashlib.sha256((directory/name).read_bytes()).hexdigest()
                       for name in ['manifest.json','runs.jsonl','strict-audit.json']},
        'notes':['Success uses strict valid-completed-trial audit, with state success separately reported.',
                 'All planned runs retained; missing token measurements stay null.',
                 'Contrasts are treatment minus baseline, paired by task after averaging repeats.',
                 'Task-cluster percentile bootstrap intervals are descriptive, not multiplicity-corrected.',
                 'Nonzero CLI exit counts are diagnostic, not automatically task failures.',
                 'CLI executions exclude schema-rejected calls; model-visible MCP calls also include Resource calls but not automatic SDK housekeeping.',
                 'Input/cache/uncached counts are model-reported tokens, not monetary cost.']}


def write_report(directory:Path):
    r=report(directory)
    (directory/'paper-report.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
    for name,rows in [('conditions',r['conditions']),('contrasts',r['contrasts'])]:
        with (directory/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
            if rows:
                w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    lines=['# Strictly audited Agent results','',*['- '+n for n in r['notes']],'',
           '| Condition | Runs | Tasks | Success | Task CI95 | Mean input tokens | Mean CLI executions |',
           '|---|---:|---:|---:|---|---:|---:|']
    for x in r['conditions']:
        lines.append(f"| {x['arm']} | {x['runs']} | {x['tasks']} | {x['mean_success']:.3f} | {x['success_ci95']} | {x['mean_input_tokens']} | {x['mean_execution_calls']:.2f} |")
    (directory/'paper-tables.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return r


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    a=p.parse_args();print(json.dumps({'runs':write_report(a.directory)['total_runs']}))
