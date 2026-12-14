"""Summarize complete local-loopback measurements without WAN speedup claims."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics


def analyze(directory):
    m=json.loads((directory/'manifest.json').read_text())
    rows=[json.loads(l) for l in (directory/'runs.jsonl').read_text().splitlines() if l]
    expected={(a,n,r) for a in m['arms'] for n in m['sizes'] for r in range(1,m['samples_per_size']+1)}
    keys=[(r['transport'],r['payload_bytes'],r['replicate']) for r in rows]
    if len(set(keys))!=len(keys) or set(keys)!=expected:raise ValueError('Incomplete or duplicate transport cases')
    groups=defaultdict(list)
    for r in rows:groups[r['transport'],r['payload_bytes']].append(r)
    summary=[]
    for (transport,size),items in sorted(groups.items()):
        summary.append({'transport':transport,'payload_bytes':size,'runs':len(items),
            'verified':sum(r['verified'] for r in items),
            'median_client_ms':statistics.median(r['client_elapsed_ms'] for r in items),
            'median_cli_ms':statistics.median(r['cli_duration_ms'] for r in items),
            'median_non_cli_ms':statistics.median(r['non_cli_observed_ms'] for r in items)})
    return {'runs':len(rows),'verified':sum(r['verified'] for r in rows),'groups':summary,
        'limits':['Same-host loopback, not a remote-WAN experiment.',
            'Residual is computed for each call before taking its median; it is not a difference of medians.',
            'One connection per arm; first call may include tool schema discovery.',
            'Non-CLI residual includes SDK/serialization/scheduling and millisecond rounding, not pure network time.',
            'Host load was not isolated; medians are descriptive only.']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);a=p.parse_args()
    report=analyze(a.directory)
    (a.directory/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    text=['# Local-loopback transport measurements','',*['- '+s for s in report['limits']],'',
        '| Path | Bytes | Verified | Client median ms | CLI median ms | Non-CLI residual median ms |',
        '|---|---:|---:|---:|---:|---:|']
    for r in report['groups']:
        text.append(f"| {r['transport']} | {r['payload_bytes']} | {r['verified']}/{r['runs']} | {r['median_client_ms']:.2f} | {r['median_cli_ms']:.2f} | {r['median_non_cli_ms']:.2f} |")
    (a.directory/'summary.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
    print(json.dumps({'runs':report['runs'],'verified':report['verified']}))
