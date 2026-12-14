from pathlib import Path
import hashlib,json,zipfile
import pytest


def test_export_omits_raw_agent_events_and_unrelated_files(tmp_path):
    assert Path('benchmark/export_evidence.py').exists(), 'synthetic evidence exporter missing'
    from benchmark.export_evidence import export
    from benchmark.audit_agent import workspace_hashes
    out=tmp_path/'study';out.mkdir()
    key={'task_id':'sqlite-update','arm':'per_cli_both','replicate':1}
    (out/'manifest.json').write_text(json.dumps({'planned_runs':1,'order':[key]}))
    (out/'runs.jsonl').write_text(json.dumps(key)+'\n')
    private=tmp_path/'private';trial=private/'sqlite-update-per_cli_both-1'
    work=trial/'workspace';work.mkdir(parents=True)
    (work/'inventory.db').write_bytes(b'synthetic database fixture')
    (work/'private.txt').write_text('not for export')
    (trial/'events.jsonl').write_text('raw model events')
    audit={'audit_schema_version':2,
           'input_sha256':{n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ['manifest.json','runs.jsonl']},
           'runs':[{**key,'workspace_files_sha256':workspace_hashes(work)}]}
    (out/'strict-audit.json').write_text(json.dumps(audit))
    duplicate={**audit,'runs':audit['runs']*2}
    (out/'strict-audit.json').write_text(json.dumps(duplicate))
    with pytest.raises(ValueError,match='Duplicate audit'):export(out,private)
    (out/'strict-audit.json').write_text(json.dumps(audit))
    (work/'inventory.db').write_bytes(b'changed after audit')
    with pytest.raises(ValueError,match='differs from audited'):export(out,private)
    (work/'inventory.db').write_bytes(b'synthetic database fixture')
    manifest=export(out,private)
    with zipfile.ZipFile(out/'synthetic-final-states.zip') as z:
        names=z.namelist()
        assert any(n.endswith('inventory.db') for n in names)
        assert not any('events' in n or 'private.txt' in n for n in names)
    assert manifest['excluded_paths']
    assert manifest['strict_audit_sha256']==hashlib.sha256((out/'strict-audit.json').read_bytes()).hexdigest()
