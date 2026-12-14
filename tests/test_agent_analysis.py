from pathlib import Path
import json
import pytest


def test_agent_analysis_uses_complete_denominator_and_task_clusters(tmp_path):
    assert Path('benchmark/agent_analyze.py').is_file(), 'Agent analysis missing'
    from benchmark.agent_analyze import analyze
    records=[]
    for task in ['a','b']:
        for rep in [1,2]:
            records.append({'task_id':task,'arm':'per_cli_both','replicate':rep,'driver':'codex_agent',
                'verified':task=='a','state_verified':task=='a','turn_completed':True,
                'timed_out':False,'codex_exit_code':0,'protocol_violations':[],
                'elapsed_ms':100,'input_tokens':None,'output_tokens':10,'cached_input_tokens':None,
                'execution_trace':[],'resources_read':[]})
    manifest={'planned_runs':4,'order':[{k:r[k] for k in ['task_id','arm','replicate']} for r in records]}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest))
    (tmp_path/'runs.jsonl').write_text('\n'.join(json.dumps(r) for r in records))
    report=analyze(tmp_path)
    row=report['conditions'][0]
    assert row['tasks']==2 and row['runs']==4
    assert row['success_rate']==.5
    assert row['mean_input_tokens'] is None
    assert row['success_ci95']==[0.0,1.0]
    (tmp_path/'runs.jsonl').write_text(json.dumps(records[0]))
    with pytest.raises(ValueError,match='incomplete'):analyze(tmp_path)
