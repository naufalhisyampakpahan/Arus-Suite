"""Stage only application source, never downloaded dependencies or user data."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[2]
dst=root/"build"/"windows-public"
if dst.exists():raise SystemExit("Use a clean staging directory")
dst.mkdir(parents=True)
for name in ("arus","examples","web","THIRD_PARTY"):
    shutil.copytree(root/name,dst/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.pyo"))
for name in ("README.md","MCP.md","BACA-DULU.txt","AUDIT-2.50.md","requirements-lock.txt","requirements-cad-lock.txt","requirements-mcp.txt"):
    shutil.copy2(root/name,dst/name)
shutil.copy2(root/"ci/windows-public/bootstrap_runtime.py",dst/"bootstrap_runtime.py")
assert not any(p.suffix.lower() in (".dll",".exe",".whl",".pyd") for p in dst.rglob("*") if p.is_file())
print("Staged source-only app",sum(p.stat().st_size for p in dst.rglob("*") if p.is_file()),"bytes")
