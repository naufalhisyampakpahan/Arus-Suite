"""Package only distributable source and license notices, never project data."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,sys
root=Path(__file__).resolve().parent.parent
out=Path(sys.argv[1] if len(sys.argv)>1 else root/"dist"/"Arus-Suite-source.zip").resolve()
out.parent.mkdir(parents=True,exist_ok=True)
dirs=("arus","examples","web","tests","THIRD_PARTY","ci",".github")
files=[p for d in dirs for p in (root/d).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc",".pyo")]
files += [p for p in root.iterdir() if p.is_file() and (p.name in ("README.md","LICENSE","COPYRIGHT.md","MCP.md","AUDIT-1.1.md","AUDIT-1.2.md","AUDIT-1.3.md","QA-PERSONAS.md","ROADMAP.md","BACA-DULU.txt","launch.sh","setup.sh",".gitignore","Setup-Arus.bat","Setup-Arus-CAD.bat") or p.name.startswith(("Launch-Arus","TEST-RESULTS","requirements","AUDIT-","QA-","MASTERPLAN-","FOEHNCRAFT-CAPABILITY-AUDIT")))]
with ZipFile(out,"w",ZIP_DEFLATED,compresslevel=8) as z:
 for f in sorted(set(files)):
  if not f.resolve().is_relative_to(root):raise ValueError("External file")
  z.write(f,"Arus-Suite/"+f.relative_to(root).as_posix())
with ZipFile(out) as z:
 assert z.testzip() is None
 print(len(z.namelist()),"files",out.stat().st_size,"bytes",hashlib.sha256(out.read_bytes()).hexdigest())
