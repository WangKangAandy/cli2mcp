"""Recompute capability-replay summaries, rejecting incomplete run sets."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics


def analyze(directory: Path):
    manifest=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    records=[json.loads(line) for line in (directory/'runs.jsonl').read_text(encoding='utf-8').splitlines() if line]
    key=lambda r:(r['task_id'],r['arm'],r['replicate'])
    keys=[key(r) for r in records]
    if len(keys)!=len(set(keys)):raise ValueError('duplicate run identifiers')
    expected={key(r) for r in manifest['order']}
    if set(keys)!=expected or len(records)!=manifest['planned_runs']:
        raise ValueError(f'missing or unexpected runs: expected {len(expected)}, observed {len(records)}')
    if any(r.get('driver')!='reference_replay' for r in records):
        raise ValueError('Do not mix Agent and reference-replay results')
    groups=defaultdict(list)
    for r in records:groups[(r['cli'],r['arm'])].append(r)
    rows=[]
    for (cli,arm),items in sorted(groups.items()):
        times=[r['elapsed_ms'] for r in items if r.get('elapsed_ms') is not None]
        rows.append({'cli':cli,'arm':arm,'runs':len(items),'verified':sum(r['verified'] for r in items),
                     'mean_elapsed_ms':statistics.mean(times) if times else None,
                     'median_elapsed_ms':statistics.median(times) if times else None})
    return {'claim_scope':'capability_replay_only','total_runs':len(records),
            'verified_runs':sum(r['verified'] for r in records),'groups':rows,
            'limitations':['Reference argv supplied; no model or Skill effect measured.',
                           'MCP arms use in-process SDK calls; no network latency inference.',
                           'Times exclude fixture creation and server construction.']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    a=p.parse_args();summary=analyze(a.directory)
    (a.directory/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    lines=['# Capability equivalence replay','',*['- '+s for s in summary['limitations']],'',
           '| CLI | Arm | Verified / Runs | Median ms |','|---|---|---:|---:|']
    for r in summary['groups']:
        median='n/a' if r['median_elapsed_ms'] is None else f"{r['median_elapsed_ms']:.2f}"
        lines.append(f"| {r['cli']} | {r['arm']} | {r['verified']} / {r['runs']} | {median} |")
    (a.directory/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'runs':summary['total_runs'],'verified':summary['verified_runs']}))
