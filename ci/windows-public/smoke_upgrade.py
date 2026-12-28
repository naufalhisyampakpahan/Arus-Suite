"""Test genuine Preview.2 -> Preview.3 upgrade and cleanup on clean Windows runner."""
import hashlib, os, subprocess, sys, tempfile
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    old,new=map(lambda s:Path(s).resolve(),sys.argv[1:3])
    assert sha(old)=="f94c8a2484f785b9388f44f147a017a3e37b84127ae14f69a2cf3b0df22a5ee3"
    with tempfile.TemporaryDirectory(prefix="Arus Upgrade QA ") as tmp:
        root=Path(tmp);app=root/"Arus Preview Upgrade";log=root/"upgrade.log"
        flags=["/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/DIR="+str(app)]
        subprocess.run([str(old),*flags],check=True,timeout=1200)
        py=app/"runtime/python.exe";solver=app/".tools/foehncraft-2.3.0/foehn.exe"
        fingerprint=[(x.stat().st_mtime_ns,sha(x)) for x in (py,solver)]
        residue=app/"runtime.pending";residue.mkdir();(residue/"previous-partial.tmp").write_text("interrupted")
        subprocess.run([str(new),*flags,"/LOG="+str(log)],check=True,timeout=1200)
        assert "verified and reusing installed runtime; no downloads" in log.read_text(encoding="utf-8",errors="replace")
        assert fingerprint==[(x.stat().st_mtime_ns,sha(x)) for x in (py,solver)]
        assert (app/"arus-install-owner.txt").is_file()
        assert not residue.exists(),"Upgrade left interrupted runtime"
        subprocess.run([str(py),"-m","arus.preflight"],check=True,timeout=90,cwd=app)
        # Simulate interrupted-old-setup residue; only program-owned pending is removed.
        pending=app/"runtime.pending";pending.mkdir();(pending/"partial.tmp").write_text("partial")
        uninstaller=next(app.glob("unins*.exe"))
        subprocess.run([str(uninstaller),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART"],check=True,timeout=240)
        for name in ("runtime","runtime.pending",".tools","arus","web","examples","Arus.exe"):
            assert not (app/name).exists(),f"upgrade uninstall left {name}"
        print("PASS: actual public preview.2 upgraded in place; runtime reused; interrupted residue removed")
if __name__=="__main__":main()
