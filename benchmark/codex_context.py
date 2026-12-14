"""Per-invocation context controls; never change user's saved configuration.

Uses public Codex config fields. Keeps model, provider and approval flow intact.
This controls task documentation/catalog contamination, not a security boundary.
"""
import json
from pathlib import Path
import yaml


def local_skill_names():
    names=set()
    for root in [Path.home()/'.agents/skills',Path.home()/'.codex/skills']:
        if not root.exists():continue
        for path in root.rglob('SKILL.md'):
            text=path.read_text(encoding='utf-8',errors='replace')
            if text.startswith('---'):
                try:
                    meta=yaml.safe_load(text.split('---',2)[1])
                    if isinstance(meta,dict) and isinstance(meta.get('name'),str):names.add(meta['name'])
                except (ValueError,yaml.YAMLError):continue
    return sorted(names)


def context_overrides(config,skill_names=None):
    names=local_skill_names() if skill_names is None else skill_names
    entries=['{ name = '+json.dumps(name)+', enabled = false }' for name in names]
    values={'skills.include_instructions':'false','skills.bundled.enabled':'false',
            'skills.config':'['+', '.join(entries)+']','project_doc_max_bytes':'0',
            'cloud.skills.enabled':'false'}
    for name in config.get('plugins',{}):
        values['plugins.'+json.dumps(name)+'.enabled']='false'
    return values
