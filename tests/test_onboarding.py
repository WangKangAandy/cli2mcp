from pathlib import Path


def test_onboarding_measures_consumed_config_and_skill_artifacts(tmp_path):
    assert Path('benchmark/onboarding.py').exists(), 'onboarding artifact measurement missing'
    from benchmark.onboarding import run
    rows=run(tmp_path)
    assert {r['cli'] for r in rows}=={'git','sqlite','rg'}
    assert all(r['verified'] and r['production_core_changed_files']==0 for r in rows)
    assert all(r['config_bytes']>0 and r['skill_bytes']>0 for r in rows)
    assert all(r['human_minutes'] is None for r in rows)
