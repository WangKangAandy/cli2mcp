"""Offline multi-CLI tasks, trusted setup/reference solutions and verifiers.

Agent prompts contain neither reference argv nor verifier code. The evaluation
driver must expose only the prepared workspace and the chosen tools/knowledge.
SQLite uses Python 3.12's official sqlite3 CLI, not the sqlite3 native executable.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import closing
from pathlib import Path
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from functools import lru_cache

from cli2mcp.config import CLIConfig


@dataclass(frozen=True)
class Task:
    id: str
    cli: str
    prompt: str
    reference_args: tuple[tuple[str, ...], ...]


TASKS = (
    Task('git-branch','git','In the repository repo, create and switch to branch analysis. Preserve the initial commit and files.',
         (('-C','repo','switch','-c','analysis'),)),
    Task('git-tag','git','In repo, create an annotated tag release-1 with message First release, pointing to the current initial commit. Do not change the branch.',
         (('-C','repo','tag','-a','release-1','-m','First release'),)),
    Task('git-add','git','In repo, commit the existing untracked notes.txt with message Add notes. Preserve the existing tracked files.',
         (('-C','repo','add','notes.txt'),('-C','repo','commit','-m','Add notes'))),
    Task('git-remove','git','In repo, remove tracked obsolete.txt and commit that removal with message Remove obsolete. Leave README.txt unchanged and notes.txt untracked.',
         (('-C','repo','rm','obsolete.txt'),('-C','repo','commit','-m','Remove obsolete'))),
    Task('sqlite-update','sqlite','In inventory.db, increase stock by 5 for item pen only. Preserve every other inventory row.',
         (('inventory.db',"UPDATE inventory SET stock=stock+5 WHERE item='pen';"),)),
    Task('sqlite-delete','sqlite','In inventory.db, delete rows with zero stock only. Preserve other rows.',
         (('inventory.db','DELETE FROM inventory WHERE stock=0;'),)),
    Task('sqlite-insert','sqlite','In inventory.db, insert item ruler with stock 9 and price 3. Do not change existing rows.',
         (('inventory.db',"INSERT INTO inventory VALUES ('ruler',9,3);"),)),
    Task('sqlite-summary','sqlite','In inventory.db, create table summary with column total_value and one row equal to SUM(stock * price) from inventory. Preserve inventory.',
         (('inventory.db','CREATE TABLE summary AS SELECT SUM(stock*price) AS total_value FROM inventory;'),)),
    Task('rg-error','rg','Search text/app.log for lines containing the literal ERROR. Return ripgrep JSON match records for all matching lines.',
         (('--json','--fixed-strings','ERROR','text/app.log'),)),
    Task('rg-literal','rg','Find lines containing literal a+b in text/literal.txt (not the regex meaning). Return ripgrep JSON match records.',
         (('--json','--fixed-strings','a+b','text/literal.txt'),)),
    Task('rg-word','rg','Find whole-word cat matches in text/words.txt; do not match concatenate or cats. Return ripgrep JSON match records.',
         (('--json','--word-regexp','cat','text/words.txt'),)),
    Task('rg-case','rg','Find lines containing ready in text/status.txt, ignoring letter case. Return ripgrep JSON match records.',
         (('--json','--ignore-case','ready','text/status.txt'),)),
)


def registrations(workspace: Path) -> tuple[CLIConfig, ...]:
    if sys.version_info < (3,12):
        raise RuntimeError('The research corpus needs Python 3.12+ for python -m sqlite3')
    git, rg = shutil.which('git'), shutil.which('rg')
    if not git or not rg:
        raise RuntimeError('Install Git and ripgrep on PATH before running the corpus')
    skills = Path(__file__).parent/'skills'
    return (
        CLIConfig('git',git,'git',cwd=workspace,env=git_env(),product_skill=skills/'git.md'),
        CLIConfig('sqlite',sys.executable,'sqlite',prefix_args=('-m','sqlite3'),cwd=workspace,product_skill=skills/'sqlite.md'),
        CLIConfig('rg',rg,'rg',cwd=workspace,product_skill=skills/'rg.md'),
    )


def git_env():
    return {'GIT_CONFIG_GLOBAL':os.devnull,'GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0',
            'GIT_AUTHOR_NAME':'Benchmark','GIT_AUTHOR_EMAIL':'benchmark@example.invalid',
            'GIT_COMMITTER_NAME':'Benchmark','GIT_COMMITTER_EMAIL':'benchmark@example.invalid',
            'GIT_AUTHOR_DATE':'2026-01-01T00:00:00+00:00','GIT_COMMITTER_DATE':'2026-01-01T00:00:00+00:00'}


def git(repo: Path, *args: str) -> str:
    return subprocess.run([shutil.which('git') or 'git','-C',str(repo),*args],
        env={**os.environ,**git_env()},capture_output=True,text=True,encoding='utf-8',check=True,timeout=10).stdout.strip()


INITIAL_ROWS = [('book',4,12),('eraser',0,1),('pen',3,2)]
TEXTS = {'app.log':'INFO start\nERROR timeout\nWARN retry\nERROR disconnected\n',
         'literal.txt':'a+b\naab\na+b is literal\n',
         'words.txt':'cat\nconcatenate\ncats\na cat sleeps\n',
         'status.txt':'READY\nnot yet\nReady now\nready\n'}


def prepare(task: Task, workspace: Path):
    workspace.mkdir(parents=True,exist_ok=True)
    if any(workspace.iterdir()):
        raise ValueError('Use a fresh empty workspace for every run')
    # Same capabilities and input state in every arm, including distractor CLIs.
    repo=workspace/'repo';repo.mkdir()
    git(repo,'init','-b','main')
    git(repo,'config','core.autocrlf','false')
    git(repo,'config','core.hooksPath',os.devnull)
    (repo/'README.txt').write_text('Initial content\n',encoding='utf-8')
    (repo/'obsolete.txt').write_text('Old content\n',encoding='utf-8')
    git(repo,'add','README.txt','obsolete.txt');git(repo,'commit','-m','Initial')
    (repo/'notes.txt').write_text('Research notes\n',encoding='utf-8')
    with closing(sqlite3.connect(workspace/'inventory.db')) as db:
        db.execute('CREATE TABLE inventory(item TEXT PRIMARY KEY, stock INTEGER, price INTEGER)')
        db.executemany('INSERT INTO inventory VALUES (?,?,?)',INITIAL_ROWS)
        db.commit()
    (workspace/'text').mkdir()
    for name,content in TEXTS.items():
        (workspace/'text'/name).write_text(content,encoding='utf-8')


@lru_cache(maxsize=1)
def expected_initial_head():
    # Fixed author, dates, message and initial blobs make this independent of
    # the Agent's workspace. Reconstruct on the same OS to respect line endings.
    with tempfile.TemporaryDirectory(prefix='cli2mcp-verifier-reference-') as path:
        work=Path(path);prepare(TASKS[0],work)
        return git(work/'repo','rev-parse','HEAD')


def verify(task: Task, workspace: Path, executions: list[dict]) -> bool:
    """Read final state; never accept a model's success message as evidence."""
    workspace=workspace.resolve()
    try:
        if task.cli=='git':
            repo=workspace/'repo'
            if git(repo,'rev-list','--max-parents=0','HEAD')!=expected_initial_head():return False
            if (repo/'README.txt').read_text(encoding='utf-8')!='Initial content\n':return False
            if (repo/'notes.txt').read_text(encoding='utf-8')!='Research notes\n':return False
            if git(repo,'show','HEAD:README.txt')!='Initial content':return False
            count=int(git(repo,'rev-list','--count','HEAD'))
            branch=git(repo,'branch','--show-current')
            if task.id=='git-branch':return branch=='analysis' and count==1 and git(repo,'status','--porcelain')=='?? notes.txt'
            if task.id=='git-tag':
                return (branch=='main' and count==1
                    and git(repo,'status','--porcelain')=='?? notes.txt'
                    and (repo/'notes.txt').read_text(encoding='utf-8')=='Research notes\n'
                    and git(repo,'cat-file','-t','release-1')=='tag'
                    and git(repo,'rev-parse','release-1^{}')==git(repo,'rev-parse','HEAD')
                    and git(repo,'for-each-ref','--format=%(contents:subject)','refs/tags/release-1')=='First release')
            if branch!='main' or count!=2:return False
            if task.id=='git-add':
                return git(repo,'log','-1','--format=%s')=='Add notes' and git(repo,'show','HEAD:notes.txt')=='Research notes' and git(repo,'show','HEAD:obsolete.txt')=='Old content' and git(repo,'status','--porcelain')==''
            return git(repo,'log','-1','--format=%s')=='Remove obsolete' and not (repo/'obsolete.txt').exists() and 'obsolete.txt' not in git(repo,'ls-files').splitlines() and git(repo,'status','--porcelain')=='?? notes.txt'
        if task.cli=='sqlite':
            with closing(sqlite3.connect((workspace/'inventory.db').as_uri()+'?mode=ro',uri=True)) as db:
                if db.execute("SELECT type FROM sqlite_master WHERE name='inventory'").fetchall()!=[('table',)]:return False
                schema=[(r[1],r[2].upper(),r[5]) for r in db.execute('PRAGMA table_info(inventory)')]
                if schema!=[('item','TEXT',1),('stock','INTEGER',0),('price','INTEGER',0)]:return False
                rows=db.execute('SELECT item,stock,price FROM inventory ORDER BY item').fetchall()
                expected=list(INITIAL_ROWS)
                if task.id=='sqlite-update':expected=[('book',4,12),('eraser',0,1),('pen',8,2)]
                elif task.id=='sqlite-delete':expected=[('book',4,12),('pen',3,2)]
                elif task.id=='sqlite-insert':expected=INITIAL_ROWS+[('ruler',9,3)]
                if rows!=expected:return False
                if task.id=='sqlite-summary':
                    return db.execute("SELECT type FROM sqlite_master WHERE name='summary'").fetchall()==[('table',)] and db.execute('SELECT total_value FROM summary').fetchall()==[(54,)]
                return True
        expected={'rg-error':[(2,'ERROR timeout'),(4,'ERROR disconnected')],
                  'rg-literal':[(1,'a+b'),(3,'a+b is literal')],
                  'rg-word':[(1,'cat'),(4,'a cat sleeps')],
                  'rg-case':[(1,'READY'),(3,'Ready now'),(4,'ready')]}[task.id]
        if any((workspace/'text'/n).read_text(encoding='utf-8')!=s for n,s in TEXTS.items()):return False
        filename,pattern,flags={
            'rg-error':('app.log','ERROR',0),
            'rg-literal':('literal.txt',re.escape('a+b'),0),
            'rg-word':('words.txt',r'\bcat\b',0),
            'rg-case':('status.txt','ready',re.IGNORECASE),
        }[task.id]
        # Evaluate an observed CLI result, never free-form final assistant text.
        for execution in executions:
            if execution.get('exit_code')!=0:continue
            matches=[];metadata_valid=True
            try:
                for line in execution.get('stdout','').splitlines():
                    record=json.loads(line)
                    if record.get('type')=='match':
                        d=record['data'];line=d['lines']['text'].rstrip('\r\n')
                        path=Path(d['path']['text'])
                        if not path.is_absolute():path=workspace/path
                        metadata_valid &= path.resolve()==(workspace/'text'/filename).resolve()
                        spans=[(m.start(),m.end(),m.group()) for m in re.finditer(pattern,line,flags)]
                        actual=[(s['start'],s['end'],s['match']['text']) for s in d['submatches']]
                        metadata_valid &= actual==spans and bool(spans)
                        matches.append((d['line_number'],line))
            except (ValueError,KeyError,TypeError):continue
            if metadata_valid and matches==expected:return True
        return False
    except (OSError,ValueError,sqlite3.Error,subprocess.SubprocessError):
        return False
