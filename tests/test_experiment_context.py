from pathlib import Path


def test_clean_context_overrides_do_not_change_model_or_approval():
    assert Path('benchmark/codex_context.py').is_file(), 'controlled context adapter missing'
    from benchmark.codex_context import context_overrides
    config={'model':'keep-current-model','approval_policy':'never','plugins':{'one@market':{'enabled':True}}}
    values=context_overrides(config,skill_names=['demo','another'])
    assert values['skills.include_instructions']=='false'
    assert values['project_doc_max_bytes']=='0'
    assert values['plugins."one@market".enabled']=='false'
    assert 'model' not in values and 'approval_policy' not in values
    assert 'demo' in values['skills.config']
    assert config['plugins']['one@market']['enabled'] is True
