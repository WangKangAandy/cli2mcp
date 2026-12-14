from pathlib import Path


def test_maintenance_distinguishes_additions_from_breaking_changes(tmp_path):
    assert Path('benchmark/maintenance.py').is_file(), 'maintenance experiment missing'
    from benchmark.maintenance import run
    report=run(tmp_path)
    assert report['scope']=='controlled_fixture_not_human_effort'
    assert report['adapter_core_unchanged']
    assert report['additive']['argv_new_command_verified']
    assert report['additive']['old_structured_has_new_tool'] is False
    assert report['breaking']['old_argv_exit_code']!=0
    assert report['breaking']['updated_argv_verified']
    assert report['breaking']['old_structured_exit_code']!=0
    assert report['breaking']['updated_structured_verified']
    assert report['measured_developer_hours'] is None
