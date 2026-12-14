import hashlib
import json
from pathlib import Path

import pytest

from benchmark.audit_agent import audit,strict_events,workspace_hashes
from benchmark.corpus import TASKS,prepare,git


@pytest.mark.parametrize('raw',[b'{broken}\n',b'{}',b'[]\n',b'\xff\n'])
def test_strict_events_rejects_damaged_evidence(tmp_path,raw):
    path=tmp_path/'events.jsonl';path.write_bytes(raw)
    with pytest.raises(ValueError,match='audit evidence'):strict_events(path)


def test_missing_evidence_is_not_an_empty_valid_log(tmp_path):
    with pytest.raises(ValueError,match='Missing audit evidence'):
        strict_events(tmp_path/'events.jsonl')


def test_audit_binds_state_and_does_not_accept_absent_trace(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    directory=Path('results/study');directory.mkdir(parents=True)
    trial=Path('.local/agent-trials/study/git-branch-per_cli_none-1')
    work=trial/'workspace';prepare(TASKS[0],work)
    git(work/'repo','switch','-c','analysis')
    events=trial/'events.jsonl'
    events.write_text(json.dumps({'type':'turn.completed','usage':{}})+'\n')
    row={'task_id':'git-branch','arm':'per_cli_none','replicate':1,'execution_trace':[],
         'protocol_violations':[],'codex_exit_code':0,'turn_completed':True,'timed_out':False,'verified':True}
    (directory/'runs.jsonl').write_text(json.dumps(row)+'\n')
    (directory/'manifest.json').write_text('{}')
    result=audit(directory)['runs'][0]
    assert result['strict_state_verified']
    assert not result['valid_completed_trial_success']
    assert not result['evidence_complete']
    assert result['private_evidence_sha256']['server-trace.jsonl'] is None
    assert result['private_evidence_sha256']['events.jsonl']==hashlib.sha256(events.read_bytes()).hexdigest()
    assert result['workspace_files_sha256']==workspace_hashes(work)
    execution={'kind':'execution','cli':'git','result':{'exit_code':0,'stdout':''}}
    (trial/'server-trace.jsonl').write_text(json.dumps(execution)+'\n')
    row['execution_trace']=[execution]
    (directory/'runs.jsonl').write_text(json.dumps(row)+'\n')
    assert audit(directory)['runs'][0]['valid_completed_trial_success']
    events.unlink()
    with pytest.raises(ValueError,match='Missing audit evidence'):audit(directory)
