import asyncio
from pathlib import Path
import pytest


def test_corpus_has_real_multicli_tasks():
    assert Path('benchmark/corpus.py').is_file(), 'multi-CLI corpus missing'
    from benchmark.corpus import TASKS
    assert len(TASKS) >= 12
    assert {t.cli for t in TASKS} >= {'git','sqlite','rg'}
    assert len({t.id for t in TASKS}) == len(TASKS)


@pytest.mark.parametrize('index',range(12))
def test_reference_solution_passes_independent_verifier(tmp_path,index):
    assert Path('benchmark/corpus.py').is_file(), 'multi-CLI corpus missing'
    from benchmark.corpus import TASKS, prepare, registrations, verify
    from cli2mcp.service import ExecutionService
    task=TASKS[index]
    prepare(task,tmp_path)
    # Initial fixture is not already a valid completion.
    assert not verify(task,tmp_path,[])
    async def run():
        service=ExecutionService(registrations(tmp_path))
        results=[]
        for args in task.reference_args:
            result=await service.execute(task.cli,list(args))
            assert result.exit_code == 0, result.stderr
            results.append(result.as_dict())
        return results
    results=asyncio.run(run())
    assert verify(task,tmp_path,results)
    # Agent's own completion message cannot replace recorded tool results/state.
    if task.cli=='rg':
        assert not verify(task,tmp_path,[{'stdout':'TASK_COMPLETE','exit_code':0}])
