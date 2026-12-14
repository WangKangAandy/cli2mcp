from pathlib import Path
import asyncio
import pytest


def test_transport_benchmark_measures_three_actual_execution_paths(tmp_path):
    assert Path('benchmark/transport_run.py').exists(), 'transport benchmark missing'
    from benchmark.transport_run import run
    records=asyncio.run(run(tmp_path,samples=1,sizes=[7]))
    assert {r['transport'] for r in records}=={'direct','stdio','streamable-http'}
    assert all(r['verified'] and r['stdout_bytes']==7 for r in records)
    assert all(r['client_elapsed_ms']>=r['cli_duration_ms'] for r in records)
    assert all(r['driver']=='transport_microbenchmark' for r in records)
    from benchmark.transport_analyze import analyze
    assert analyze(tmp_path)['verified']==3
    lines=(tmp_path/'runs.jsonl').read_text().splitlines()
    (tmp_path/'runs.jsonl').write_text('\n'.join(lines[:-1]))
    with pytest.raises(ValueError,match='Incomplete'):analyze(tmp_path)
