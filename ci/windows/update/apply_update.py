"""Private source-only Arus 1.2–2.7 -> 2.8 updater. No dependency downloads."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,os,shutil,sys,tempfile,time

HERE=Path(__file__).resolve().parent
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify_payload(payload,manifest):
    for rel,expected in manifest.items():
        p=(payload/rel).resolve()
        if not p.is_relative_to(payload.resolve()) or not p.is_file() or p.is_symlink() or digest(p)!=expected:
            raise ValueError("Update file missing or integrity check failed: "+rel)
    found={p.relative_to(payload).as_posix() for p in payload.rglob("*") if p.is_file()}
    if found!=set(manifest):raise ValueError("Unexpected update payload files")
    if set(Path(k).parts[0] for k in manifest)!={"arus","web"}:raise ValueError("Update scope is limited to Arus app source and web UI")
def apply_files(root,payload,manifest):
    root=root.resolve();verify_payload(payload,manifest)
    old=(root/"web/app.js").read_text(encoding="utf-8")
    if not any(v in old for v in ("ARUS SUITE 1.2 PREVIEW","ARUS SUITE 1.3 CAD PREVIEW","ARUS SUITE 1.4 CAD PREVIEW","ARUS SUITE 1.5 CAPABILITY PREVIEW","ARUS SUITE 1.6 SKETCH PREVIEW","ARUS SUITE 1.7 CONSTRAINT PREVIEW","ARUS SUITE 1.8 MESH PREVIEW","ARUS SUITE 1.9 QUALITY PREVIEW","ARUS SUITE 2.0 FACE PREVIEW","ARUS SUITE 2.1 AUDIT PREVIEW","ARUS SUITE 2.2 MESH PREVIEW","ARUS SUITE 2.3 IF97 PREVIEW","ARUS SUITE 2.4 DIMENSION PREVIEW","ARUS SUITE 2.5 INSPECTOR PREVIEW","ARUS SUITE 2.6 RESOURCE PREVIEW","ARUS SUITE 2.7 FACE DRAFT PREVIEW")):raise ValueError("This update only applies to the complete Arus 1.2 offline preview or its 1.3/1.4/1.5/1.6/1.7/1.8/1.9/2.0/2.1/2.2/2.3/2.4/2.5/2.6/2.7 update. Other versions are not modified.")
    backup=root/("source-backup-before-2.8-"+str(time.time_ns()));backup.mkdir()
    moved=[];replacement=[]
    with tempfile.TemporaryDirectory(dir=root,prefix="arus-update-") as temp:
        stage=Path(temp)
        for name in ("arus","web"):shutil.copytree(payload/name,stage/name)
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
