"""Restore and check the original HTTP study in a NEW directory (no model call).

python -m benchmark.restore_http011 <new-directory>
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WHEEL = "artifacts/revision-20261213/cli2mcp-0.1.1-py3-none-any.whl"
WHEEL_SHA = "426329195f9650ab2c4b97cd0044f1183496c373428e4e3998b2ea7122c6a337"
D = ROOT / "benchmark/results/http-production-20261213"

def verified(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Input differs from recorded evidence")
    return data

def restore(dest):
    dest = dest.resolve()
    if dest == ROOT or ROOT.is_relative_to(dest):
        raise ValueError("Use a fresh, separate destination")
    plan = json.loads((D / "plan.json").read_bytes())
    audit = json.loads((D / "audit.json").read_bytes())
    wheel = ROOT / WHEEL
    verified(wheel.read_bytes(), WHEEL_SHA)
    files = {}
    with zipfile.ZipFile(wheel) as z:
        for n, h in plan["source_sha256"].items():
            b = z.read(n) if n.startswith("cli2mcp/") else (ROOT/n).read_bytes()
            files[n] = verified(b, h)
    files["benchmark/codex_context.py"] = verified((ROOT/"benchmark/codex_context.py").read_bytes(), audit["additional_source_hash_at_audit"])
    skill = "benchmark/publication/duckdb-convert/SKILL.md"
    files[skill] = verified((ROOT/skill).read_bytes(), plan["product_sha256"])
    for n in ["benchmark/__init__.py","benchmark/http_audit.py","benchmark/publication/duckdb-convert/LICENSE"]:
        files[n] = (ROOT/n).read_bytes()
    dest.mkdir(parents=True, exist_ok=False)
    for n,b in files.items():
        p = dest/n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    code = """import json,sys
from pathlib import Path
from cli2mcp import __version__,__file__ as cli
from benchmark import http_discovery as driver
root=Path.cwd().resolve()
if __version__!='0.1.1' or not all(Path(p).resolve().is_relative_to(root) for p in [cli,driver.__file__]):raise RuntimeError('Wrong import origin')
print(json.dumps({'version':__version__,'adapter':str(Path(cli).resolve()),'driver':str(Path(driver.__file__).resolve())}))
"""
    env = dict(os.environ)
    env.pop("PYTHONPATH",None)
    out = subprocess.check_output([sys.executable,"-E","-c",code],cwd=dest,env=env,text=True)
    print(out.strip())
    return json.loads(out)

if __name__=="__main__": restore(Path(sys.argv[1]))
