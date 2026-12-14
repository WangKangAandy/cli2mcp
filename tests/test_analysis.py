import json
from pathlib import Path
import pytest


def test_report_rejects_missing_or_duplicate_runs(tmp_path):
    assert Path('benchmark/analyze.py').exists(), 'analysis entrypoint missing'
    from benchmark.analyze import analyze
    planned=[{'task_id':'x','arm':'direct','replicate':1},{'task_id':'x','arm':'per_cli_mcp','replicate':1}]
    (tmp_path/'manifest.json').write_text(json.dumps({'planned_runs':2,'order':planned}))
    r={**planned[0],'cli':'git','verified':True,'elapsed_ms':10,'driver':'reference_replay'}
    (tmp_path/'runs.jsonl').write_text(json.dumps(r)+'\n')
    with pytest.raises(ValueError,match='missing'):analyze(tmp_path)
    (tmp_path/'runs.jsonl').write_text(json.dumps(r)+'\n'+json.dumps(r)+'\n')
    with pytest.raises(ValueError,match='duplicate'):analyze(tmp_path)
    second={**r,**planned[1],'verified':False,'elapsed_ms':20}
    (tmp_path/'runs.jsonl').write_text(json.dumps(r)+'\n'+json.dumps(second)+'\n')
    report=analyze(tmp_path)
    assert report['total_runs']==2
    assert report['verified_runs']==1
    assert report['claim_scope']=='capability_replay_only'
