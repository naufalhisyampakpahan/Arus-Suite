"""Install and exercise the compiled Windows GUI launcher and uninstall safely."""
from pathlib import Path
import base64, hashlib, json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error
def main():
    setup=Path(sys.argv[1]).resolve()
    assert setup.open("rb").read(2)==b"MZ"
    with tempfile.TemporaryDirectory(prefix="Arus Setup QA ") as path:
        base=Path(path);install=base/"Arus App";data=base/"Persistent projects";log=base/"setup.log"
        shell_env=os.environ.copy()
        for k in ("PYTHONPATH","PYTHONHOME","FOEHNCRAFT_EXE","ARUS_CAD_PYTHON"):shell_env.pop(k,None)
        def run(args,timeout=1200):
            return subprocess.run([str(a) for a in args],check=True,timeout=timeout,env=shell_env)
        try:
            run([setup,"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/DIR="+str(install),"/TASKS=desktopicon","/LOG="+str(log)])
        except Exception:
            if log.exists():print(log.read_text(encoding="utf-8",errors="replace")[-9000:])
            raise
        exe=install/"Arus.exe";assert exe.is_file() and exe.open("rb").read(2)==b"MZ"
        assert (install/"runtime/python.exe").is_file()
        assert not (install/"runtime.pending").exists()
        fixtures=install/"arus/native_bench_fixtures/examples/cases/bench"
        for name,digest in {
            "suite_channel_sst.toml":"aabbdd7caf03b60ea481e783450c3ffb571076aa8aaaeefa194ac4e63a737838",
            "suite_cavity_transient.toml":"59ca761fc8a6442267558cb9d32cc0fd91551087c976620880e4cbe3ccd2768b"
        }.items():
            assert hashlib.sha256((fixtures/name).read_bytes()).hexdigest()==digest, name
        print("PASS: exact upstream fixture hashes in installed EXE.")
        run([install/"runtime/python.exe","-c","import sys,pathlib,numpy,vtk,h5py,tomlkit; root=pathlib.Path(sys.executable).resolve().parent; assert sys.flags.isolated; assert all(pathlib.Path(m.__file__).resolve().is_relative_to(root) for m in (numpy,vtk,h5py,tomlkit)); print('Relocated isolated runtime validated')"])
        assert "ARUS SUITE 2.50 GUIDED QA PREVIEW" in (install/"web/app.js").read_text(encoding="utf-8")
        assert (install/".tools/foehncraft-2.3.0/foehn.exe").is_file()
        run([install/"runtime/python.exe","-m","arus.preflight"])
        # Verify shortcut is genuine and points to installed EXE.
        ps='$p=(New-Object -ComObject WScript.Shell).SpecialFolders.Item("Desktop"); $l=Join-Path $p "Arus Suite 2.50 Preview.lnk"; if (!(Test-Path $l)) {throw "Desktop shortcut missing"}; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($l); [Console]::Write($s.TargetPath)'
        encoded=base64.b64encode(ps.encode("utf-16le")).decode("ascii")
        target=subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",encoded],env=shell_env,text=True,timeout=30).strip()
        print("Shortcut target:",repr(target),"expected:",repr(str(exe)),flush=True)
        assert target and Path(target).exists() and os.path.samefile(target,exe),"Shortcut does not resolve to installed EXE"
        process=subprocess.Popen([str(exe),"--wait","--no-browser","--data",str(data)],env=shell_env)
        try:
            deadline=time.monotonic()+100
            while not (data/".suite-instance.json").exists():
                if process.poll() is not None or time.monotonic()>deadline:raise RuntimeError("Installed launcher failed")
                time.sleep(.3)
            instance=json.loads((data/".suite-instance.json").read_text());url=f"http://127.0.0.1:{instance['port']}"
            op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def call(endpoint,body=None,token=None,revision=None):
                h={"X-Arus-Token":token,"Content-Type":"application/json"} if token else {}
                if revision is not None:h["X-Arus-Revision"]=revision
                with op.open(urllib.request.Request(url+endpoint,data=json.dumps(body).encode() if body is not None else None,headers=h),timeout=40) as r:return r.read()
            assert json.loads(call("/api/health"))["id"]==instance["id"]
            t=re.search(r'<meta\s+name="arus-token"\s+content="([^"]+)"',call("/").decode()).group(1)
            # Unauthorized shutdown must fail.
            try:call("/api/shutdown",{})
            except urllib.error.HTTPError as e:assert e.code==403
            else:raise AssertionError("Unauthenticated shutdown accepted")
            snap=json.loads(call("/api/state",token=t))
            assert Path(snap["solver"]).resolve().is_relative_to(install.resolve())
            assert snap["cad_available"],"CAD missing after online setup"
            call("/api/project",{"action":"new","template":"plate-exchanger","name":"Installed EXE plate exchanger"},t)
            call("/api/run",{"kind":"flow","threads":2},t)
            deadline=time.monotonic()+120
            while True:
                snap=json.loads(call("/api/state",token=t))
                if snap["phase"]=="done":break
                if snap["phase"] in ("error","failed","cancelled") or time.monotonic()>deadline:raise RuntimeError(str(snap["logs"][-20:]))
                time.sleep(.4)
            hx=snap["exchanger_summary"]
            assert hx["converged"] and abs(hx["duty_w"]-97.0453)<1 and hx["imbalance_fraction"]<.001,hx
            # Exercise the real native benchmark endpoint on the installed files.
            rev=snap["revision_token"]
            bench=json.loads(call("/api/native/bench",{"preset":"light","cases":["channel"],"threads":1,"iterations":5,"budget_mib":256},t,rev))
            assert [row["status"] for row in bench["reports"]]==["no_reference","no_reference"],bench
            assert bench["reports"][0]["native"]["metrics"]["mcell_iterations_per_s"]>0,bench
            assert bench["revision_token"]==rev
            cavity=json.loads(call("/api/native/bench",{"preset":"standard","cases":["cavity"],"threads":1,"iterations":5,"budget_mib":32},t,rev))
            assert cavity["reports"][0]["status"]=="out_of_memory" and len(cavity["unattempted"])==1,cavity
            assert cavity["revision_token"]==rev
            print("PASS: native CPU benchmark and bounded-memory rejection on installed EXE.")
            # Regression for portable Python's isolated ._pth: exercise actual CAD subprocesses
            # through the installed engine, not just imports or package detection.
            call("/api/project",{"action":"new","template":"blank","name":"Installed EXE CAD portable worker"},t)
            def wait_cad():
                deadline=time.monotonic()+120
                while True:
                    state=json.loads(call("/api/state",token=t))
                    if state["phase"]=="done":return state
                    if state["phase"] in ("error","failed","cancelled") or time.monotonic()>deadline:
                        raise RuntimeError(str(state["logs"][-25:]))
                    time.sleep(.25)
            call("/api/cad",{"kind":"build","parameters":{"shape":"box","length":100,"width":80,"height":50}},t)
            cad=wait_cad()
            assert cad["cad"]["cad_valid"] and abs(cad["cad"]["volume_m3"]-.0004)<1e-10,cad["cad"]
            assert cad["cad_readiness"]["kernel_verified"] and not cad["cad_readiness"]["problem"],cad["cad_readiness"]
            folder=data/cad["project"]["id"]
            sel=json.loads((folder/"cad-selection.json").read_text(encoding="utf-8"))["folder"]
            step=(folder/sel/"fluid.step").resolve()
            assert step.is_relative_to(folder.resolve())
            step_sha=hashlib.sha256(step.read_bytes()).hexdigest()
            call("/api/cad",{"kind":"map-boundaries","parameters":{"geometry_hash":step_sha}},t)
            cad=wait_cad(); assert cad["cad"]["meshable"] and len(cad["cad"]["faces"])==6,cad["cad"]
            call("/api/cad",{"kind":"mesh","parameters":{"mesh_size":20,"max_cells":10000,"fluid_confirmed":True,"assignments":cad["cad"]["draft_assignments"]}},t)
            mesh=wait_cad(); assert mesh["cad_readiness"]["status"]=="verified" and mesh["cad_readiness"]["mesh_verified"],mesh["cad_readiness"]
            assert 0<mesh["cad"]["mesh_cells"]<=10000,mesh["cad"]
            print("PASS: actual isolated installed CAD worker build, map and native mesh:",mesh["cad"]["mesh_cells"],"cells")
            # Reopen using real launcher; the same shared engine stays alive.
            run([exe,"--wait","--no-browser","--module","mesh","--data",data])
            assert json.loads(call("/api/health"))["id"]==instance["id"]
            run([exe,"--wait","--no-browser","--stop","--data",data])
            assert process.wait(timeout=30)==0
            assert not (data/".suite-instance.json").exists()
            print("PASS: actual compiled setup + EXE + desktop shortcut + native heat exchanger + shared engine + secure shutdown.")
            run([install/"runtime/python.exe","-c","import cadquery,gmsh,mcp;gmsh.initialize();gmsh.finalize();print('Automatically installed CAD and MCP validated')"])
            saved=list(data.glob("*/project.arus.json"));assert saved
            before={p.relative_to(data).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in data.rglob("*") if p.is_file()}
            runtime_exe=install/"runtime/python.exe"
            runtime_before=(runtime_exe.stat().st_mtime_ns,hashlib.sha256(runtime_exe.read_bytes()).hexdigest())
            repairlog=base/"repair.log"
            run([setup,"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/DIR="+str(install),"/TASKS=desktopicon","/LOG="+str(repairlog)])
            assert "verified and reusing installed runtime; no downloads" in repairlog.read_text(encoding="utf-8",errors="replace")
            assert runtime_before==(runtime_exe.stat().st_mtime_ns,hashlib.sha256(runtime_exe.read_bytes()).hexdigest()),"Healthy runtime replaced during repair"
            assert before=={p.relative_to(data).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in data.rglob("*") if p.is_file()},"Repair changed project data"
            print("PASS: in-place repair without download and byte-identical project data")
            uninstaller=next(install.glob("unins*.exe"));run([uninstaller,"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART"],timeout=180)
            assert all(p.exists() for p in saved),"Uninstall removed project data"
            deadline=time.monotonic()+40
            while exe.exists() and time.monotonic()<deadline:time.sleep(.4)
            assert not exe.exists(),"Uninstaller left Arus.exe"
            for name in ("runtime","runtime.pending",".tools","arus","web","examples"):
                assert not (install/name).exists(),f"Uninstall left program directory {name}"
            assert before=={p.relative_to(data).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in data.rglob("*") if p.is_file()},"Uninstall changed project data"
            print("PASS: program/runtime/pending/cache removal; project bytes intact")
            # Unregistered occupied directory refusal, independent of any network.
            foreign=base/"Unrelated folder";foreign.mkdir();sentinel=foreign/"keep.txt";sentinel.write_text("user-owned data")
            refused=subprocess.run([str(setup),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/DIR="+str(foreign)],env=shell_env,timeout=90)
            assert refused.returncode!=0 and sentinel.read_text()=="user-owned data" and list(foreign.iterdir())==[sentinel]
            print("PASS: refused non-Arus occupied directory without touching it")
            print("PASS: automatically installed CAD/MCP, uninstall and independent project preservation.")
        finally:
            if process.poll() is None:subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],capture_output=True);process.wait(timeout=30)
            # Logs from the private QA runner only; no user projects or system state.
            logs=Path(os.environ["LOCALAPPDATA"])/"Arus Suite Data"/"logs"
            if logs.exists():
                for p in sorted(logs.glob("arus-*.log")):
                    print("LAUNCHER LOG",p.name,p.read_text(encoding="utf-8",errors="replace")[-4000:])
if __name__=="__main__":main()
