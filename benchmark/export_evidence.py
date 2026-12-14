"""Export allowlisted synthetic final state; this is NOT a content sanitizer."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
from .audit_agent import workspace_hashes


def allowed(relative:str):
    if relative in {'inventory.db','repo/README.txt','repo/obsolete.txt','repo/notes.txt'}:return True
    if relative in {'text/app.log','text/literal.txt','text/words.txt','text/status.txt'}:return True
    if relative in {'repo/.git/HEAD','repo/.git/index','repo/.git/packed-refs'}:return True
    if relative.startswith(('repo/.git/refs/','repo/.git/logs/')):return True
    return bool(re.fullmatch(r'repo/\.git/objects/[a-f0-9]{2}/[a-f0-9]{38}',relative))


def export(directory:Path,private:Path|None=None):
    directory=directory.resolve()
    private=(private or Path('.local/agent-trials')/directory.name).resolve()
    plan=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    runs=[json.loads(l) for l in (directory/'runs.jsonl').read_text(encoding='utf-8').splitlines() if l]
    key=lambda r:(r['task_id'],r['arm'],r['replicate'])
    if len(runs)!=plan['planned_runs'] or len({key(r) for r in runs})!=len(runs) or {key(r) for r in runs}!={key(r) for r in plan['order']}:
        raise ValueError('Cannot export incomplete/duplicate run set')
    audit_path=directory/'strict-audit.json'
    audit=json.loads(audit_path.read_text(encoding='utf-8'))
    if audit.get('audit_schema_version')!=2:raise ValueError('Export requires audit schema 2')
    for name in ['manifest.json','runs.jsonl']:
        if audit['input_sha256'].get(name)!=hashlib.sha256((directory/name).read_bytes()).hexdigest():
            raise ValueError('Export audit input mismatch')
    audited={key(r):r for r in audit['runs']}
    if len(audit['runs'])!=len(audited):raise ValueError('Duplicate audit run identifiers')
    if len(audited)!=len(runs) or set(audited)!={key(r) for r in runs}:raise ValueError('Export audit trials mismatch')
    output=directory/'synthetic-final-states.zip'
    if output.exists():raise ValueError('Export already exists; preserve prior artifact')
    files={};excluded=[]
    with zipfile.ZipFile(output.with_suffix('.partial'),'w',zipfile.ZIP_DEFLATED) as archive:
        for r in runs:
            trial=f"{r['task_id']}-{r['arm']}-{r['replicate']}"
            work=private/trial/'workspace'
            if not work.is_dir():raise ValueError('Missing final workspace: '+trial)
            if workspace_hashes(work)!=audited[key(r)]['workspace_files_sha256']:
                raise ValueError('Export state differs from audited evidence: '+trial)
            for path in sorted(work.rglob('*')):
                if not path.is_file():continue
                relative=path.relative_to(work).as_posix()
                if relative.startswith('repo/.git/objects/pack/') and path.suffix in {'.pack','.idx'}:
                    raise ValueError('Packed Git objects require explicit export review: '+relative)
                if not allowed(relative):
                    excluded.append(trial+'/'+relative);continue
                if path.is_symlink() or not path.resolve().is_relative_to(work.resolve()):
                    raise ValueError('Refuse symlink/outside path: '+relative)
                if path.stat().st_size>2_000_000:raise ValueError('Unexpectedly large fixture: '+relative)
                data=path.read_bytes();name=trial+'/workspace/'+relative
                if audited[key(r)]['workspace_files_sha256'].get(relative)!=hashlib.sha256(data).hexdigest():
                    raise ValueError('Export state differs from audited evidence: '+relative)
                archive.writestr(name,data);files[name]=hashlib.sha256(data).hexdigest()
    output.with_suffix('.partial').replace(output)
    manifest={'selected_synthetic_state_only':True,'files_sha256':files,'excluded_paths':excluded,
        'strict_audit_sha256':hashlib.sha256(audit_path.read_bytes()).hexdigest(),
        'archive_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
        'note':'Path allowlist, not content sanitization. Raw model events, config/hooks and unrelated paths excluded; inspect allowed file/database/Git object contents before publishing. Preserve original strict audit for state not represented by this selected export.'}
    (directory/'synthetic-export.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    a=p.parse_args();r=export(a.directory)
    print(json.dumps({'exported_files':len(r['files_sha256']),'excluded_files':len(r['excluded_paths'])}))
