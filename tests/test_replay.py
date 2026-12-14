from pathlib import Path


def test_replay_records_measurements_without_claiming_agent_evidence(tmp_path):
    assert Path('benchmark/replay.py').exists(), 'controlled replay driver missing'
    from benchmark.replay import run_experiment
    import asyncio
    records=asyncio.run(run_experiment(tmp_path, repetitions=1, task_ids=['sqlite-update'], seed=41))
    assert {r['arm'] for r in records}=={'direct','unified_mcp','per_cli_mcp'}
    assert all(r['verified'] for r in records)
    assert all(r['driver']=='reference_replay' and r['model'] is None for r in records)
    assert all(r['input_tokens'] is None and r['output_tokens'] is None for r in records)
    assert all(r['execution_trace'] and r['elapsed_ms']>0 for r in records)
    assert (tmp_path/'manifest.json').is_file()
    assert (tmp_path/'runs.jsonl').is_file()
