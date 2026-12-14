"""Post-hoc stricter verification; never overwrite original run judgments.

Requires private saved workspaces/events. Public audit outputs contain no raw
reasoning or arbitrary API error text. Re-run after the full study completes.
"""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from .corpus import TASKS,verify
from .agent_run import parse_events


def strict_events(path:Path):
    if not path.is_file():raise ValueError('Missing audit evidence: '+path.name)
    raw=path.read_bytes()
    if raw and not raw.endswith(b'\n'):raise ValueError('Incomplete audit evidence: '+path.name)
    try:
        events=[json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
        if any(not isinstance(event,dict) for event in events):raise ValueError()
    except (ValueError,UnicodeError):
        raise ValueError('Invalid JSON audit evidence: '+path.name) from None
    return events,hashlib.sha256(raw).hexdigest()


def workspace_hashes(work:Path):
    files={}
    for path in sorted(work.rglob('*')):
        if path.is_symlink():raise ValueError('Symlink in audit workspace')
        if path.is_file():
            if not path.resolve().is_relative_to(work.resolve()):raise ValueError('Outside audit workspace')
            files[path.relative_to(work).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def audit(directory:Path):
    raw=(directory/'runs.jsonl').read_bytes()
    if raw and not raw.endswith(b'\n'):raise ValueError('Run log has an incomplete trailing record; retry after writer flush')
    runs=[json.loads(line) for line in raw.decode('utf-8').splitlines() if line]
    input_hashes={'runs.jsonl':hashlib.sha256(raw).hexdigest(),
                  'manifest.json':hashlib.sha256((directory/'manifest.json').read_bytes()).hexdigest()}
    private=Path('.local/agent-trials')/directory.name
    tasks={t.id:t for t in TASKS}
    results=[]
    for r in runs:
        trial_id=f"{r['task_id']}-{r['arm']}-{r['replicate']}"
        trial=private/trial_id
        if not (trial/'workspace').is_dir():raise ValueError('Missing saved workspace: '+trial_id)
        task=tasks[r['task_id']]
        events,event_hash=strict_events(trial/'events.jsonl')
        trace_path=trial/'server-trace.jsonl'
        # The frozen harness creates this file on its first server event only.
        # Retain no-call failures, but absence must never establish success.
        traces,trace_hash=strict_events(trace_path) if trace_path.is_file() else ([],None)
        evidence_complete=bool(events) and trace_hash is not None
        if trace_hash is None and r['execution_trace']:
            raise ValueError('Missing trace for recorded executions: '+trial_id)
        if [e for e in traces if e.get('kind')=='execution']!=r['execution_trace']:
            raise ValueError('Private/public execution evidence mismatch: '+trial_id)
        observed=[e['result'] for e in traces if e.get('kind')=='execution' and e.get('cli')==task.cli]
        state=verify(task,trial/'workspace',observed)
        parsed=parse_events(events)
        warnings=0;approvals=0;violations=list(r['protocol_violations'])+parsed['protocol_violations']
        for event in events:
            item=event.get('item',{})
            if event.get('type')!='item.completed':continue
            if item.get('type')=='error':warnings+=1
            if item.get('type') in {'web_search','browser_action','image_generation'}:violations.append(item['type'])
            if item.get('type')=='mcp_tool_call':
                if 'approval' in str(item.get('error','')).lower():approvals+=1
                if item.get('server')!='cli2mcp_study':
                    args=item.get('arguments',{})
                    if item.get('tool') not in {'list_mcp_resources','list_mcp_resource_templates','read_mcp_resource'}:
                        violations.append('other_mcp_server')
                    elif args.get('server') not in {None,'cli2mcp_study'} or (args.get('uri') and not args['uri'].startswith('cli2mcp://')):
                        violations.append('other_resource')
        completed=r['codex_exit_code']==0 and r['turn_completed'] and parsed['turn_completed'] and not r['timed_out']
        valid=state and completed and not violations and evidence_complete
        results.append({'task_id':r['task_id'],'arm':r['arm'],'replicate':r['replicate'],
            'original_verified':r['verified'],'strict_state_verified':state,
            'valid_completed_trial_success':valid,'warnings':warnings,'approval_failures':approvals,
            'protocol_violations':sorted(set(violations)),
            'evidence_complete':evidence_complete,'events_turn_completed':parsed['turn_completed'],
            'private_evidence_sha256':{'events.jsonl':event_hash,'server-trace.jsonl':trace_hash},
            'workspace_files_sha256':workspace_hashes(trial/'workspace')})
    report={'audit_schema_version':2,'posthoc':True,'verifier_sha256':hashlib.sha256(Path(__file__).with_name('corpus.py').read_bytes()).hexdigest(),
        'auditor_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'input_sha256':input_hashes,
        'runs_audited':len(results),'strict_successes':sum(r['valid_completed_trial_success'] for r in results),
        'changed_judgments':sum(r['original_verified']!=r['valid_completed_trial_success'] for r in results),
        'note':'Original records retained. This audit strengthens Git initial-state and rg identity/path/range checks; it is not a new treatment.',
        'runs':results}
    root=Path(__file__).resolve().parent.parent
    evaluation_hashes={}
    with zipfile.ZipFile(directory/'evaluation-source.zip','w',zipfile.ZIP_DEFLATED) as snapshot:
        for folder in ['cli2mcp','benchmark']:
            for path in sorted((root/folder).rglob('*')):
                if not path.is_file() or path.suffix not in {'.py','.md','.yaml'} or 'results' in path.parts:continue
                name=path.relative_to(root).as_posix();data=path.read_bytes()
                snapshot.writestr(name,data);evaluation_hashes[name]=hashlib.sha256(data).hexdigest()
    report['evaluation_source_sha256']=evaluation_hashes
    report['evaluation_archive_sha256']=hashlib.sha256((directory/'evaluation-source.zip').read_bytes()).hexdigest()
    (directory/'strict-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    r=audit(p.parse_args().directory)
    print(json.dumps({k:r[k] for k in ['runs_audited','strict_successes','changed_judgments']}))
