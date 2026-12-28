"""Original same-thread journal replay lifecycle audit for bounded native sessions.

The native MCP transport at v2.3.0 returns SES002 between separate calls in
the tested process; a sequential journal replay keeps native thread-local state.
It reports call verdicts, not returned field arrays, so no numeric parity claim.
"""
from __future__ import annotations
import hashlib,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
STEADY='''# Isolated educational session fixture, original FoehnCraft.
case_format = "0.6"
[mesh.generate]
type = "hex"
dimension = 3
upper = [2.0, 0.5, 0.5]
cells = [12, 4, 4]
[fluid]
density = 1.2
viscosity = 0.001
[boundary.xmin]
type = "velocity-inlet"
normal_velocity = 0.1
[boundary.xmax]
type = "static-pressure-outlet"
pressure = 0.0
[boundary.ymin]
type = "wall"
[boundary.ymax]
type = "wall"
[boundary.zmin]
type = "wall"
[boundary.zmax]
type = "wall"
[solver]
algorithm = "simplec"
tolerance = 1e-5
max_iterations = 1500
[solver.momentum]
scheme = "upwind"
relaxation = 0.7
'''
TRANSIENT='''# Isolated educational thermal session fixture.
case_format = "0.6"
[mesh.generate]
type = "hex"
dimension = 3
upper = [0.2,0.04,0.04]
cells = [12,4,4]
[fluid]
material = "air"
temperature = 300.0
operating_pressure = 101325.0
[energy]
initial = 300.0
temperature_dependent = false
[boundary.xmin]
type = "velocity-inlet"
normal_velocity = 0.005
[boundary.xmin.energy]
temperature = 300.0
[boundary.xmax]
type = "static-pressure-outlet"
pressure = 0.0
[boundary.ymin]
type = "wall"
[boundary.ymax]
type = "wall"
[boundary.ymax.energy]
temperature = 330.0
[boundary.zmin]
type = "wall"
[boundary.zmax]
type = "wall"
[solver]
algorithm = "piso"
tolerance = 1e-5
max_iterations = 1500
[solver.momentum]
scheme = "upwind"
relaxation = 1.0
[time]
scheme = "bdf1"
time_step = 0.05
steps = 8
[output]
fields_every = 2
'''
def build(d):
    if not isinstance(d,dict) or set(d)!={"preset","batch_steps"} or d["preset"] not in ("steady","thermal_transient") or type(d["batch_steps"]) is not int or d["batch_steps"] not in (1,3,5):raise ValueError("Choose isolated steady/thermal transient and 1, 3 or 5 advances")
    transient=d["preset"]=="thermal_transient";case=TRANSIENT if transient else STEADY;n=d["batch_steps"]
    a={"session":"s1"};advance={**a,"n":n,**({"dt":.05} if transient else {})}
    calls=[
        ("session.list",{},None,"initial session inventory"),
        ("session.open",{"case":"session-case.toml","threads":1},None,"open isolated 192-cell CPU session"),
        ("session.info",a,None,"session state query"),
        ("session.advance",advance,None,"first bounded advance"),
        ("session.get",{**a,"fields":["temperature","pressure"] if transient else ["velocity_x","pressure"]},None,"requested field read"),
        ("session.snapshot",{**a,"name":"baseline"},None,"snapshot baseline"),
        ("session.set",{**a,"fields":{"velocity_x":[.005 if transient else .05]*192}},None,"bounded in-memory velocity edit"),
        ("session.get",{**a,"fields":["velocity_x"]},None,"read edited field"),
        ("session.set",{**a,"fields":{"velocity_x":[.05]}},"SES003","expected rejection of wrong field length"),
        ("session.restore",{**a,"name":"baseline"},None,"restore snapshot"),
        ("session.advance",advance,None,"repeat bounded advance"),
        ("session.snapshot",{**a,"name":"baseline","drop":True},None,"drop snapshot"),
        ("session.restore",{**a,"name":"baseline"},"SES004","expected rejection of dropped snapshot"),
        ("session.close",a,None,"close session"),
        ("session.info",a,"SES002","expected rejection of closed session"),
        ("session.list",{},None,"final inventory query"),
    ]
    header={"type":"header","format":"foehn.journal","format_version":1,"version":"2.3.0","commit":"unknown"}
    rows=[{"type":"call","seq":i,"via":"cli","tool":tool,"tool_version":1,"input":payload,"status":"error" if code else "finished","exit_code":1 if code else 0,"seconds":0} for i,(tool,payload,code,_) in enumerate(calls,1)]
    script="\n".join(json.dumps(q,allow_nan=False,separators=(",",":")) for q in [header,*rows])+"\n"
    return case,script,calls

def run(exe,d,free):
    case,script,calls=build(d)
    if free is None or free<256:raise ValueError("Requires at least 256 MiB available RAM")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-session-audit-") as td:
        root=Path(td).resolve();inp=root/"input";out=root/"output";inp.mkdir();out.mkdir();(inp/"session-case.toml").write_text(case,encoding="utf8");p=inp/"session-script.jsonl";p.write_text(script,encoding="utf8")
        args=[str(Path(exe).resolve()),"call","journal.replay","--json","--quiet","--input","-","--read-root",str(inp),"--write-root",str(out)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:ret=subprocess.run(args,input=json.dumps({"script":str(p),"keep_going":True}).encode(),stdout=stdout,stderr=stderr,cwd=inp,env=env,timeout=20)
            except subprocess.TimeoutExpired:raise ValueError("Native session lifecycle audit timed out; active project unchanged") from None
            if stdout.tell()>512*1024:raise ValueError("Native session replay envelope too large")
            stdout.seek(0);n=_envelope(stdout.read(),"journal.replay",ret.returncode)
        if ret.returncode!=0 or n["status"]!="finished":raise ValueError("Native session lifecycle replay differs from expected outcomes: "+str(n.get("diagnostics"))[:1200])
        if any(out.iterdir()) or (inp/"session-case.toml").read_text()!=case or p.read_text()!=script:raise ValueError("Native session replay unexpectedly modified isolated files")
        result=n["result"]
        if result.get("format")!="foehn.replay" or result.get("script")!=str(p) or result.get("replayed")!=len(calls) or result.get("skipped")!=0 or result.get("different")!=0 or not isinstance(result.get("calls"),list) or len(result["calls"])!=len(calls):raise ValueError("Native replay lifecycle count/identity mismatch")
    rows=[]
    for i,((tool,_,code,label),r) in enumerate(zip(calls,result["calls"]),1):
        status="error" if code else "finished";exit_code=1 if code else 0;diag=r.get("diagnostic")
        if r.get("seq")!=i or r.get("tool")!=tool or r.get("recorded_status")!=status or r.get("status")!=status or r.get("recorded_exit_code")!=exit_code or r.get("exit_code")!=exit_code or r.get("same") is not True or type(r.get("seconds")) not in (int,float) or not math.isfinite(r["seconds"]) or r["seconds"]<0:raise ValueError("Native lifecycle call differs at step "+str(i))
        if code:
            if not isinstance(diag,dict) or diag.get("code")!=code or diag.get("severity")!="error" or not isinstance(diag.get("message"),str):raise ValueError("Unexpected native session diagnostic at step "+str(i))
        elif diag is not None:raise ValueError("Unexpected native diagnostic at step "+str(i))
        rows.append({"seq":i,"tool":tool,"description":label,"expected":status,"actual":r["status"],"exit_code":r["exit_code"],"seconds":r["seconds"],"diagnostic":diag})
    return {"native_tool":"journal.replay","status":"finished","options":d,"cells":192,"calls":rows,"verified_calls":len(rows),"expected_rejections":sum(x["diagnostic"] is not None for x in rows),"different":0,"case_toml":case,"journal_jsonl":script,"case_sha256":hashlib.sha256(case.encode()).hexdigest(),"journal_sha256":hashlib.sha256(script.encode()).hexdigest(),"basis":"Same-thread native journal lifecycle audit, expected exit statuses and diagnostic codes only; session.get field arrays are not returned by replay, no numeric equality claim or persistent live session."}
