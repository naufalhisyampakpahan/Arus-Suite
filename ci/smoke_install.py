"""Clean archive smoke via public launcher and local HTTP API."""
import json, os, re, subprocess, tempfile, time, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    with tempfile.TemporaryDirectory() as temp:
        data=Path(temp)/"isolated projects"
        env=os.environ.copy()
        for key in ("FOEHNCRAFT_EXE","PYTHONPATH","PYTHONHOME","ARUS_CAD_PYTHON"):
            env.pop(key,None)
        cmd=["cmd","/d","/c","Launch-Arus.bat"] if os.name=="nt" else ["sh","launch.sh"]
        cmd+=["--no-browser","--data",str(data)]
        with (Path(temp)/"launcher.log").open("w+",encoding="utf-8") as log:
            process=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+95
                while not (data/".suite-instance.json").exists():
                    if process.poll() is not None or time.monotonic()>deadline:raise RuntimeError("Launcher failed")
                    time.sleep(.4)
                port=json.loads((data/".suite-instance.json").read_text())["port"]
                base=f"http://127.0.0.1:{port}"
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                def get(path,token=None,body=None):
                    headers={"X-Arus-Token":token,"Content-Type":"application/json"} if token else {}
                    r=opener.open(urllib.request.Request(base+path,headers=headers,data=json.dumps(body).encode() if body is not None else None),timeout=45)
                    return r.read()
                assert json.loads(get("/api/health"))["suite"]=="arus"
                html=get("/").decode()
                # Index embeds the per-process token as the arus-token meta value.
                match=re.search(r'<meta\s+name="arus-token"\s+content="([^"]+)"',html)
                if not match:raise ValueError("No launch token")
                token=match.group(1)
                snapshot=json.loads(get("/api/state",token))
                assert Path(snapshot["solver"]).resolve().is_relative_to((ROOT/".tools").resolve()),snapshot["solver"]
                get("/api/project",token,{"action":"new","template":"plate-exchanger","name":"Clean install heat exchanger"})
                get("/api/run",token,{"kind":"flow","threads":2})
                deadline=time.monotonic()+150
                while True:
                    snap=json.loads(get("/api/state",token))
                    if snap["phase"]=="done":break
                    if snap["phase"] in ("failed","error","stopped") or time.monotonic()>deadline:raise RuntimeError(str(snap["logs"][-20:]))
                    time.sleep(.5)
                assert snap["exchanger_summary"]["converged"]
                assert abs(snap["exchanger_summary"]["duty_w"]-97.0453)<1.
                print("PASS: clean archive, isolated Python environment, pinned solver discovery, launcher, HTTP and native heat exchanger")
            finally:
                if process.poll() is None:
                    if os.name=="nt":subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],capture_output=True)
                    else:process.terminate()
                    try:process.wait(timeout=15)
                    except subprocess.TimeoutExpired:process.kill();process.wait()
                log.seek(0);print(log.read()[-4000:])
if __name__=="__main__":main()
