"""Stage only application source, never downloaded dependencies or user data."""
from pathlib import Path
import shutil, hashlib
root=Path(__file__).resolve().parents[2]
dst=root/"build"/"windows-public"
if dst.exists():raise SystemExit("Use a clean staging directory")
dst.mkdir(parents=True)
for name in ("arus","examples","web","THIRD_PARTY"):
    shutil.copytree(root/name,dst/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.pyo"))
for name in ("README.md","MCP.md","BACA-DULU.txt","AUDIT-2.50.md","requirements-lock.txt","requirements-cad-lock.txt","requirements-mcp.txt"):
    shutil.copy2(root/name,dst/name)
shutil.copy2(root/"ci/windows-public/bootstrap_runtime.py",dst/"bootstrap_runtime.py")
expected={
    "suite_channel_sst.toml":"aabbdd7caf03b60ea481e783450c3ffb571076aa8aaaeefa194ac4e63a737838",
    "suite_cavity_transient.toml":"59ca761fc8a6442267558cb9d32cc0fd91551087c976620880e4cbe3ccd2768b",
}
for name,digest in expected.items():
    path=dst/"arus/native_bench_fixtures/examples/cases/bench"/name
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, f"Upstream fixture changed: {name}"
print("Both pinned upstream benchmark fixture hashes verified.")
assert not any(p.suffix.lower() in (".dll",".exe",".whl",".pyd") for p in dst.rglob("*") if p.is_file())
print("Staged source-only app",sum(p.stat().st_size for p in dst.rglob("*") if p.is_file()),"bytes")
