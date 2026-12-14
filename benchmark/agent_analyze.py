"""Recompute Agent summaries with task-cluster bootstrap and complete denominators."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random
import statistics


def ci95(task_means,seed=20261212):
    if len(task_means)<2:return None
    rng=random.Random(seed)
    samples=sorted(statistics.mean(rng.choices(task_means,k=len(task_means))) for _ in range(2000))
    return [samples[49],samples[1949]]


def mean_known(items,key):
    vals=[r.get(key) for r in items]
    return statistics.mean(vals) if vals and all(v is not None for v in vals) else None


def analyze(directory:Path):
    m=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    runs=[json.loads(l) for l in (directory/'runs.jsonl').read_text(encoding='utf-8').splitlines() if l]
    key=lambda r:(r['task_id'],r['arm'],r['replicate'])
    seen=[key(r) for r in runs]
    if len(set(seen))!=len(seen):raise ValueError('duplicate run identifiers')
    if set(seen)!={key(r) for r in m['order']} or len(runs)!=m['planned_runs']:
        raise ValueError('incomplete or unexpected run set')
    if any(r.get('driver')!='codex_agent' for r in runs):raise ValueError('mixed drivers')
    grouped=defaultdict(list)
    for r in runs:grouped[r['arm']].append(r)
    rows=[]
    for arm,items in sorted(grouped.items()):
        tasks=defaultdict(list)
        for r in items:tasks[r['task_id']].append(r)
        means=[statistics.mean(float(r['verified']) for r in rs) for rs in tasks.values()]
        row={'arm':arm,'tasks':len(tasks),'runs':len(items),'verified_runs':sum(r['verified'] for r in items),
             'success_rate':statistics.mean(means),'success_ci95':ci95(means),
             'mean_input_tokens':mean_known(items,'input_tokens'),
             'mean_output_tokens':mean_known(items,'output_tokens'),
             'mean_cached_input_tokens':mean_known(items,'cached_input_tokens'),
             'mean_elapsed_ms':mean_known(items,'elapsed_ms'),
             'mean_execution_calls':statistics.mean(len(r['execution_trace']) for r in items),
             'runs_reading_resources':sum(bool(r['resources_read']) for r in items),
             'protocol_violations':sum(bool(r['protocol_violations']) for r in items),
             'infra_incomplete_runs':sum(r['timed_out'] or r['codex_exit_code']!=0 or not r['turn_completed'] for r in items)}
        rows.append(row)
    return {'driver':'codex_agent','conditions':rows,'total_runs':len(runs),
        'ci_method':'Percentile bootstrap over task-level mean success, 2000 samples, seed=20261212; not independent replicate bootstrap',
        'limitations':['Small task count limits generalization; intervals can be wide or degenerate.',
          'Tokens are Codex-reported totals including inherited context; not a price estimate.',
          'Resource exposure is not proof of consumption; inspect resources_read.',
          'All failures remain in the planned denominator.']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    a=p.parse_args();r=analyze(a.directory)
    (a.directory/'summary.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
    lines=['# Codex Agent study','',r['ci_method'],'',
           '| Condition | Verified / Runs | Tasks | Resource-reading runs | Mean input tokens |',
           '|---|---:|---:|---:|---:|']
    for x in r['conditions']:
        lines.append(f"| {x['arm']} | {x['verified_runs']} / {x['runs']} | {x['tasks']} | {x['runs_reading_resources']} | {x['mean_input_tokens']} |")
    lines+=['',*['- '+s for s in r['limitations']]]
    (a.directory/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'runs':r['total_runs'],'conditions':len(r['conditions'])}))
