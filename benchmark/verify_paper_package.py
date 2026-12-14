"""Run inside an extracted paper package: python -m benchmark.verify_paper_package.

Uses archived evaluation code and public data only; no model or live server.
Run only on a trusted archive: the frozen evaluator is executable Python.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from .http_public_report import report


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path.cwd().resolve()
    manifest = json.loads((root / "MANIFEST.json").read_bytes())["file_sha256"]
    for name, digest in manifest.items():
        p = (root / name).resolve()
        if not p.is_relative_to(root) or sha(p) != digest:
            raise ValueError(f"Package content mismatch: {name}")
    d = root / "benchmark/results/agent-controlled-20261212"
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder).resolve()
        with zipfile.ZipFile(d / "evaluation-source.zip") as z:
            for name in z.namelist():
                if not (work/name).resolve().is_relative_to(work):
                    raise ValueError("Unsafe snapshot member")
            z.extractall(work)
        data = work/"inputs"
        data.mkdir()
        for name in ["manifest.json","runs.jsonl","strict-audit.json","evaluation-source.zip"]:
            shutil.copyfile(d/name,data/name)
        subprocess.run([sys.executable,"-m","benchmark.paper_report",str(data)],cwd=work,check=True)
        for name in ["conditions.csv","contrasts.csv","paper-report.json","paper-tables.md"]:
            # CSV and text output newline convention can differ between OSes.
            if (data/name).read_text(encoding="utf8") != (d/name).read_text(encoding="utf8"):
                raise ValueError(f"Recomputed output mismatch: {name}")
        http = report(root/"benchmark/results/http-production-20261213")
    from .lifecycle_report import report as lifecycle_report
    d=root/'benchmark/results/lifecycle-20261214'
    lifecycle=lifecycle_report(d)
    if lifecycle!=json.loads((d/'summary.json').read_bytes()):raise ValueError('Lifecycle summary mismatch')
    binding_plan=json.loads((d/'plan.json').read_bytes())
    if any(sha(root/'cli2mcp'/n)!=v for n,v in binding_plan['cli2mcp_sources'].items()) or sha(root/'benchmark/binding_lifecycle.py')!=binding_plan['driver_sha256']:
        raise ValueError('Lifecycle source mismatch')
    d=root/'benchmark/results/lifecycle-proposals-20261214'
    plan=json.loads((d/'plan.json').read_bytes())
    cases=[json.loads(l) for l in (d/'runs.jsonl').read_bytes().splitlines()]
    if ([r['case'] for r in cases]!=plan['cases'] or [r['mode'] for r in cases]!=plan['expected']
            or not all(r['completed'] and not r['unexpected_actions'] and r['client_exit']==0
                and r['hidden_before_approval'] and r['success'] and 'propose_cli_binding' in r['observed_tools'] for r in cases)
            or cases[0]['business']!=[{'sku':'A','total':5},{'sku':'B','total':5}]
            or sha(root/'benchmark/binding_proposals.py')!=plan['driver_sha256']):
        raise ValueError('Proposal case mismatch')
    print(json.dumps({"members_verified":len(manifest),"main_report_outputs_matched":4,"http":http,
                      "lifecycles":lifecycle['denominator'],"proposal_cases":len(cases)},indent=2))


if __name__ == "__main__":
    main()
