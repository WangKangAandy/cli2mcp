import asyncio,json
from pathlib import Path
from tests.support.multicli import TASKS,prepare,registrations,verify,git
from cli2mcp.service import ExecutionService


def test_tag_completion_rejects_unrelated_worktree_mutation(tmp_path):
    task=next(t for t in TASKS if t.id=='git-tag');prepare(task,tmp_path)
    asyncio.run(ExecutionService(registrations(tmp_path)).execute('git',list(task.reference_args[0])))
    (tmp_path/'repo/obsolete.txt').write_text('corrupted')
    assert not verify(task,tmp_path,[])


def test_tag_cannot_rewrite_initial_commit_before_tagging(tmp_path):
    task=next(t for t in TASKS if t.id=='git-tag');prepare(task,tmp_path)
    repo=tmp_path/'repo'
    (repo/'obsolete.txt').write_text('corrupted')
    git(repo,'add','obsolete.txt');git(repo,'commit','--amend','--no-edit')
    git(repo,'tag','-a','release-1','-m','First release')
    assert not verify(task,tmp_path,[])


def test_search_rejects_matching_lines_from_wrong_path(tmp_path):
    task=next(t for t in TASKS if t.id=='rg-word');prepare(task,tmp_path)
    r=asyncio.run(ExecutionService(registrations(tmp_path)).execute('rg',list(task.reference_args[0])))
    records=[json.loads(l) for l in r.stdout.splitlines()]
    for e in records:
        if e['type']=='match':e['data']['path']['text']='wrong-file.txt'
    assert not verify(task,tmp_path,[{'exit_code':0,'stdout':'\n'.join(json.dumps(e) for e in records)}])


def test_search_rejects_missing_match_ranges(tmp_path):
    task=next(t for t in TASKS if t.id=='rg-word');prepare(task,tmp_path)
    r=asyncio.run(ExecutionService(registrations(tmp_path)).execute('rg',list(task.reference_args[0])))
    records=[json.loads(l) for l in r.stdout.splitlines()]
    for e in records:
        if e['type']=='match':e['data']['submatches']=[]
    assert not verify(task,tmp_path,[{'exit_code':0,'stdout':'\n'.join(json.dumps(e) for e in records)}])


def test_sqlite_verifier_accepts_relative_workspace(tmp_path,monkeypatch):
    task=next(t for t in TASKS if t.id=='sqlite-update')
    work=tmp_path/'work';prepare(task,work)
    asyncio.run(ExecutionService(registrations(work)).execute('sqlite',list(task.reference_args[0])))
    monkeypatch.chdir(tmp_path)
    assert verify(task,Path('work'),[])


def test_branch_must_preserve_untracked_file_content(tmp_path):
    task=next(t for t in TASKS if t.id=='git-branch');prepare(task,tmp_path)
    git(tmp_path/'repo','switch','-c','analysis')
    (tmp_path/'repo/notes.txt').write_text('corrupted')
    assert not verify(task,tmp_path,[])


def test_summary_view_does_not_satisfy_create_table(tmp_path):
    import sqlite3
    task=next(t for t in TASKS if t.id=='sqlite-summary');prepare(task,tmp_path)
    db=sqlite3.connect(tmp_path/'inventory.db')
    try:
        db.execute('CREATE VIEW summary AS SELECT SUM(stock*price) AS total_value FROM inventory')
        db.commit()
    finally:db.close()
    assert not verify(task,tmp_path,[])
