"""Cross-stage a private, complete Windows x64 offline preview from downloaded official archives.

No claims of Windows runtime validation: stage on build host, then run Offline-Check.cmd on Windows.
"""
from pathlib import Path
from importlib.metadata import distributions
import hashlib,json,shutil,subprocess,sys,zipfile
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[2]
DOWNLOAD=ROOT/"build/windows-downloads"
WHEELS=ROOT/"build/windows-wheelhouse"
DEST=ROOT/"build/Arus-Suite-1.2-Preview"
EXPECTED_SOLVER="c7965ee7cb7600e5abe35386cf440a107f43ff93b3a4efa9902d05def4b8fbf7"
EXPECTED_GMSH="f1883d840c1bccfd23b15076d039f20d1ddc04789ff142e12120f6e29d1b0ff8"
def sha(p):return hashlib.file_digest(p.open("rb"),"sha256").hexdigest()
def unzip(path,output):
    with zipfile.ZipFile(path) as z:
        for item in z.infolist():
            target=(output/item.filename).resolve()
            if not target.is_relative_to(output.resolve()):raise ValueError("Archive path escapes stage")
            if item.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as src,target.open("wb") as dst:shutil.copyfileobj(src,dst)
def icon(color,output):
    im=Image.new("RGBA",(256,256),(0,0,0,0));d=ImageDraw.Draw(im)
    d.rounded_rectangle((6,6,250,250),radius=30,fill="#17212a")
    d.polygon([(62,35),(222,35),(180,206),(26,206)],fill=color);d.polygon([(42,214),(182,214),(179,222),(39,222)],fill=color)
    d.polygon([(85,178),(122,62),(164,62),(177,178),(144,178),(141,155),(113,155),(106,178)],fill="#17212a")
    d.polygon([(120,131),(138,131),(132,94)],fill=color);im.save(output,format="ICO",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
def main():
    if DEST.exists():raise SystemExit("Use an unused staging path; do not overwrite staged data.")
    DEST.mkdir()
    for folder in ("arus","examples","web","THIRD_PARTY"):
        shutil.copytree(ROOT/folder,DEST/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in ("README.md","MCP.md","AUDIT-1.1.md","AUDIT-1.2.md","QA-PERSONAS.md","BACA-DULU.txt","ROADMAP.md","requirements-lock.txt","requirements-cad-lock.txt","requirements-mcp.txt"):
        shutil.copy2(ROOT/name,DEST/name)
    rt=DEST/"runtime";rt.mkdir();python_archive=DOWNLOAD/"python-3.12.10-embed-amd64.zip";unzip(python_archive,rt)
    site=rt/"Lib/site-packages";site.mkdir(parents=True)
    subprocess.run([sys.executable,"-m","pip","--isolated","install","--no-index","--find-links",str(WHEELS),
        "--platform","win_amd64","--implementation","cp","--python-version","312","--abi","cp312",
        "--only-binary=:all:","--no-compile","--target",str(site),"-r",str(ROOT/"requirements-lock.txt"),"-r",str(ROOT/"requirements-cad-lock.txt"),
        "-r",str(ROOT/"requirements-mcp.txt"),"pip==26.3"],check=True)
    wheel=WHEELS/"gmsh-5.0.0-py2.py3-none-win_amd64.whl"
    if sha(wheel)!=EXPECTED_GMSH:raise ValueError("Gmsh checksum mismatch")
    with zipfile.ZipFile(wheel) as z:
        with z.open("gmsh-5.0.0.data/data/lib/gmsh-5.0.dll") as src,(site/"gmsh-5.0.dll").open("wb") as dst:shutil.copyfileobj(src,dst)
        prefix="gmsh-5.0.0.data/data/share/doc/gmsh/"
        for filename in z.namelist():
            if filename.startswith(prefix) and not filename.endswith("/"):
                dest=(DEST/"THIRD_PARTY/gmsh-notices"/filename[len(prefix):]).resolve()
                if not dest.is_relative_to((DEST/"THIRD_PARTY/gmsh-notices").resolve()):raise ValueError("Notice path escapes")
                dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(filename))
    (rt/"python312._pth").write_text("python312.zip\n.\nLib/site-packages\n..\nimport site\n",encoding="ascii")
    solver_archive=DOWNLOAD/"foehn-win.zip"
    if sha(solver_archive)!=EXPECTED_SOLVER:raise ValueError("FoehnCraft checksum mismatch")
    solver_tmp=DEST/".solver-stage";solver_tmp.mkdir();unzip(solver_archive,solver_tmp)
    source=next(solver_tmp.rglob("foehn.exe")).parent
    solver=DEST/".tools/foehncraft-2.3.0";solver.parent.mkdir();shutil.copytree(source,solver);shutil.rmtree(solver_tmp)
    info=[]
    for dist in distributions(path=[str(site)]):
        m=dist.metadata;info.append({"name":m["Name"],"version":dist.version,"license":m.get("License"),"license_expression":m.get("License-Expression"),"license_files":m.get_all("License-File") or []})
    (DEST/"THIRD_PARTY/runtime-wheel-inventory.json").write_text(json.dumps(sorted(info,key=lambda d:d["name"].lower()),indent=2))
    (DEST/"THIRD_PARTY/archives-sha256.json").write_text(json.dumps({"python_runtime":{"url":"https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip","sha256":sha(python_archive)},"solver":{"url":"https://github.com/chiefenne/Foehncraft/releases/tag/v2.3.0","sha256":sha(solver_archive)},"wheels":[{"name":p.name,"sha256":sha(p)} for p in sorted(WHEELS.glob("*.whl"))]},indent=2))
    icons=DEST/"icons";icons.mkdir()
    for module,color in {"workbench":"#ffda38","cad":"#74daca","mesh":"#ffb95d","flow":"#f2da68","post":"#a3d4fa"}.items():icon(color,icons/f"{module}.ico")
    for f in (ROOT/"ci/windows/offline").iterdir():shutil.copy2(f,DEST/f.name)
    print("Staged",len(info),"distributions. Runtime files",sum(1 for p in rt.rglob("*") if p.is_file()),flush=True)
if __name__=="__main__":main()
