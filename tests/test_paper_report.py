import json
import hashlib
import zipfile
from pathlib import Path
import pytest


def test_paper_report_requires_complete_strict_audit_and_pairs_tasks(tmp_path):
    assert Path('benchmark/paper_report.py').exists(), 'final report generator missing'
    from benchmark.paper_report import report
    runs=[];audits=[]
    for task in ['a','b']:
        for arm in ['per_cli_none','per_cli_both']:
            for rep in [1,2]:
                key={'task_id':task,'arm':arm,'replicate':rep}
                runs.append({**key,'driver':'codex_agent','verified':True,'input_tokens':100 if arm=='per_cli_none' else 80,
                    'output_tokens':10,'cached_input_tokens':20,'elapsed_ms':10,'execution_trace':[],
                    'resources_read':[],'codex_exit_code':0,'turn_completed':True,'timed_out':False,
                    'protocol_violations':[]})
                audits.append({**key,'valid_completed_trial_success':True,'strict_state_verified':True,'approval_failures':0,
                               'evidence_complete':True,'events_turn_completed':True,'protocol_violations':[]})
    manifest={'planned_runs':8,'order':[{k:r[k] for k in ['task_id','arm','replicate']} for r in runs]}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest))
    (tmp_path/'runs.jsonl').write_text('\n'.join(json.dumps(r) for r in runs))
    with pytest.raises(ValueError,match='audit'):report(tmp_path)
    (tmp_path/'strict-audit.json').write_text(json.dumps({'runs':audits[:-1]}))
    with pytest.raises(ValueError,match='audit'):report(tmp_path)
    binding={name:hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() for name in ['manifest.json','runs.jsonl']}
    with zipfile.ZipFile(tmp_path/'evaluation-source.zip','w'):pass
    metadata={'audit_schema_version':2,'evaluation_source_sha256':{},
              'evaluation_archive_sha256':hashlib.sha256((tmp_path/'evaluation-source.zip').read_bytes()).hexdigest()}
    (tmp_path/'strict-audit.json').write_text(json.dumps({**metadata,'runs':audits,'input_sha256':binding}))
    result=report(tmp_path)
    delta=next(r for r in result['contrasts'] if r['metric']=='input_tokens')
    assert delta['mean_difference']==-20
    assert delta['ci95']==[-20.0,-20.0]
    assert delta['independent_tasks']==2
    runs[0]['codex_exit_code']=1
    runs[0]['turn_completed']=False
    (tmp_path/'runs.jsonl').write_text('\n'.join(json.dumps(r) for r in runs))
    with pytest.raises(ValueError,match='hash|completed'):
        report(tmp_path)
    binding={name:hashlib.sha256((tmp_path/name).read_bytes()).hexdigest() for name in ['manifest.json','runs.jsonl']}
    (tmp_path/'strict-audit.json').write_text(json.dumps({**metadata,'runs':audits,'input_sha256':binding}))
    with pytest.raises(ValueError,match='completed'):
        report(tmp_path)
