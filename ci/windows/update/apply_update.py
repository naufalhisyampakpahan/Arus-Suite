"""Private, version-checked Arus source-only updater. No dependency downloads."""
from __future__ import annotations
from pathlib import Path,PurePosixPath
import hashlib,json,os,re,shutil,sys,tempfile,time

HERE=Path(__file__).resolve().parent
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
KNOWN_MARKERS=('ARUS SUITE 1.2 PREVIEW', 'ARUS SUITE 1.3 CAD PREVIEW', 'ARUS SUITE 1.4 CAD PREVIEW', 'ARUS SUITE 1.5 CAPABILITY PREVIEW', 'ARUS SUITE 1.6 SKETCH PREVIEW', 'ARUS SUITE 1.7 CONSTRAINT PREVIEW', 'ARUS SUITE 1.8 MESH PREVIEW', 'ARUS SUITE 1.9 QUALITY PREVIEW', 'ARUS SUITE 2.0 FACE PREVIEW', 'ARUS SUITE 2.1 AUDIT PREVIEW', 'ARUS SUITE 2.2 MESH PREVIEW', 'ARUS SUITE 2.3 IF97 PREVIEW', 'ARUS SUITE 2.4 DIMENSION PREVIEW', 'ARUS SUITE 2.5 INSPECTOR PREVIEW', 'ARUS SUITE 2.6 RESOURCE PREVIEW', 'ARUS SUITE 2.7 FACE DRAFT PREVIEW', 'ARUS SUITE 2.8 RESULT PAGE PREVIEW', 'ARUS SUITE 2.9 EDGE PICK PREVIEW', 'ARUS SUITE 2.10 MULTI-REGION PREVIEW', 'ARUS SUITE 2.11 NATIVE DERIVED PREVIEW', 'ARUS SUITE 2.12 PIPE SWEEP PREVIEW', 'ARUS SUITE 2.13 PIPE WALL PREVIEW', 'ARUS SUITE 2.14 LAZY CAD PREVIEW', 'ARUS SUITE 2.15 MULTI-STATION LOFT PREVIEW', 'ARUS SUITE 2.16 FACE MESH PREVIEW', 'ARUS SUITE 2.17 NATIVE DATUM PREVIEW', 'ARUS SUITE 2.18 CASE MIGRATION PREVIEW', 'ARUS SUITE 2.19 MIXED LOFT PREVIEW', 'ARUS SUITE 2.20 EXPRESSION PREVIEW', 'ARUS SUITE 2.21 NATIVE SCHEMA PREVIEW', 'ARUS SUITE 2.22 ELLIPTIC LOFT PREVIEW', 'ARUS SUITE 2.23 NATIVE DATASET PREVIEW', 'ARUS SUITE 2.24 POLYGON HOLES PREVIEW', 'ARUS SUITE 2.25 POISSON LAB PREVIEW', 'ARUS SUITE 2.26 SKETCH PATTERN PREVIEW', 'ARUS SUITE 2.27 VELOCITY VECTORS PREVIEW', 'ARUS SUITE 2.28 CORNER SKETCH PREVIEW', 'ARUS SUITE 2.29 RUN COMPARISON PREVIEW', 'ARUS SUITE 2.30 RIGID CAD PREVIEW', 'ARUS SUITE 2.31 SKETCH OFFSET PREVIEW', 'ARUS SUITE 2.32 STL AUDIT PREVIEW', 'ARUS SUITE 2.33 SCALAR VERIFICATION PREVIEW', 'ARUS SUITE 2.34 CPU BENCH PREVIEW', 'ARUS SUITE 2.35 SHELL CAVITY PREVIEW', 'ARUS SUITE 2.36 MESH SEGMENTS PREVIEW', 'ARUS SUITE 2.37 WALL AUDIT PREVIEW', 'ARUS SUITE 2.38 ADVANCED DATUM PREVIEW', 'ARUS SUITE 2.39 MIRROR CAD PREVIEW', 'ARUS SUITE 2.40 CIRCULAR PATTERN PREVIEW', 'ARUS SUITE 2.41 WATER MIE PREVIEW', 'ARUS SUITE 2.42 SPRING LAB PREVIEW', 'ARUS SUITE 2.43 OSCILLATOR LAB PREVIEW', 'ARUS SUITE 2.44 SKETCH TOPOLOGY PREVIEW', 'ARUS SUITE 2.45 SESSION AUDIT PREVIEW', 'ARUS SUITE 2.46 MESH HOTSPOTS PREVIEW', 'ARUS SUITE 2.47 NAMED BOUNDARIES PREVIEW', 'ARUS SUITE 2.48 ADVANCED MAPPING PREVIEW', 'ARUS SUITE 2.49 GUIDED FLOW PREVIEW', 'ARUS SUITE 2.50 GUIDED QA PREVIEW')

def marker(text):
    hits=[(i,m) for i,m in enumerate(KNOWN_MARKERS) if m in text]
    if len(hits)!=1:raise ValueError("This update only applies to a recognized Arus offline preview; ambiguous/unknown version")
    return hits[0]

def verify_payload(payload,manifest):
    if not isinstance(manifest,dict) or not 1<=len(manifest)<=512:raise ValueError("Invalid update manifest size")
    if payload.is_symlink() or not payload.is_dir():raise ValueError("Invalid payload directory")
    total=0
    for rel,expected in manifest.items():
        if not isinstance(rel,str) or "\\" in rel or ":" in rel or not isinstance(expected,str) or not re.fullmatch(r"[0-9a-f]{64}",expected):raise ValueError("Invalid update path or SHA256")
        q=PurePosixPath(rel)
        if q.is_absolute() or q.as_posix()!=rel or len(q.parts)<2 or ".." in q.parts or q.parts[0] not in ("arus","web"):raise ValueError("Update scope is limited to Arus app source and web UI")
        p=payload.joinpath(*q.parts)
        if any(x.is_symlink() for x in [p,*p.parents] if x!=payload.parent and x.is_relative_to(payload)):raise ValueError("Update payload contains a symlink")
        if not p.is_file() or p.stat().st_size>6*1024**2 or digest(p)!=expected:raise ValueError("Update file missing or integrity check failed: "+rel)
        total+=p.stat().st_size
    if total>20*1024**2:raise ValueError("Update payload exceeds 20 MiB")
    all_paths=list(payload.rglob("*"))
    if any(p.is_symlink() for p in all_paths):raise ValueError("Update payload contains a symlink")
    found={p.relative_to(payload).as_posix() for p in all_paths if p.is_file()}
    if found!=set(manifest):raise ValueError("Unexpected update payload files")
    if set(PurePosixPath(k).parts[0] for k in manifest)!={"arus","web"} or "web/app.js" not in manifest:raise ValueError("Update scope is limited to Arus app source and web UI")

def apply_files(root,payload,manifest):
    root=root.resolve();verify_payload(payload,manifest)
    if any((root/name).is_symlink() or not (root/name).is_dir() for name in ("arus","web")):raise ValueError("Installed source folders are not regular directories")
    old_i,old_marker=marker((root/"web/app.js").read_text(encoding="utf-8"));new_i,new_marker=marker((payload/"web/app.js").read_text(encoding="utf-8"))
    if new_i<=old_i:raise ValueError("This update only applies to an earlier supported Arus version; no downgrade or duplicate update")
    version=re.search(r"\d+\.\d+",new_marker)[0]
    backup=root/("source-backup-before-"+version+"-"+str(time.time_ns()));backup.mkdir()
    moved=[];replacement=[]
    with tempfile.TemporaryDirectory(dir=root,prefix="arus-update-") as temp:
        stage=Path(temp)
        for name in ("arus","web"):shutil.copytree(payload/name,stage/name)
        verify_payload(stage,manifest)
        try:
            for name in ("arus","web"):
                os.replace(root/name,backup/name);moved.append(name)
                os.replace(stage/name,root/name);replacement.append(name)
        except Exception:
            for name in reversed(replacement):os.replace(root/name,stage/name)
            for name in reversed(moved):os.replace(backup/name,root/name)
            raise
    return backup
def main():
    if os.name!="nt" or len(sys.argv)!=2:raise SystemExit("Run Apply-Update.cmd on Windows after installing the complete Arus 1.2 preview.")
    root=Path(sys.argv[1]).resolve()
    if not (root/"runtime/python.exe").is_file() or not (root/"BACA-DULU-OFFLINE.txt").is_file():raise SystemExit("Folder is not the installed complete Arus preview.")
    if not Path(sys.executable).resolve().is_relative_to((root/"runtime").resolve()):raise SystemExit("Wrong Python runtime.")
    payload=HERE/"payload";manifest=json.loads((HERE/"manifest.json").read_text())
    verify_payload(payload,manifest)
    from arus.suite import SuiteLock
    from arus.desktop import stop
    data=Path(os.environ["LOCALAPPDATA"])/"Arus Suite 1.2 Preview Data"/"projects"
    # Safe graceful shutdown only; solver rejects shutdown while a run/study is active.
    lock=SuiteLock(data)
    if not lock.owned:
        lock.close();stop(data,True);lock=SuiteLock(data)
    if not lock.owned:raise RuntimeError("Arus workspace is busy; update did not change any source files.")
    try:
        backup=apply_files(root,payload,manifest);print("Update completed. Previous application source preserved in",backup.name)
        print("Open the existing Arus shortcut. Projects and native solver are unchanged.")
    finally:lock.close()
if __name__=="__main__":
    try:main()
    except Exception as ex:
        print("UPDATE STOPPED:",ex)
        sys.exit(1)
