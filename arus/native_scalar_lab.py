"""Original native manufactured scalar verification, isolated bounded civil teaching case."""
from __future__ import annotations
import hashlib,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
PRESETS={"light":[0,1,2],"standard":[1,2,3]}
PROBLEMS={"diffusion":(1.0,[0.0,0.0,0.0]),"advection":(.2,[1.0,.2,.1])}
SCHEMES=("central","upwind")
BACKENDS=("cpu","cpu-serial")
def text(problem,scheme,target):
    diffusion,velocity=PROBLEMS[problem]
    expected=(.5,1.5) if target=="scheme" and scheme=="upwind" and problem=="advection" else (1.5,2.5)
    s=f'''case_format = "0.7"
[mesh.generate]
type = "hex"
dimension = 3
cells = [4,4,4]
lower = [0.0,0.0,0.0]
upper = [1.0,1.0,1.0]
[problem]
diffusivity = {diffusion}
velocity = {json.dumps(velocity)}
manufactured = {{}}
'''
    for face in ("xmin","xmax","ymin","ymax","zmin","zmax"):s+=f'[problem.boundary.{face}]\ntype = "fixed-value"\nprofile = "manufactured"\n'
    s+=f'[solver]\nscheme = "{scheme}"\n[verification]\nexpected_order = {json.dumps(expected)}\n'
    return s,list(expected)
def numeric(x):return type(x) in (int,float) and math.isfinite(x)
def nonneg(x):return numeric(x) and x>=0
def strict_json(raw):
    def bad(_):raise ValueError("Nonfinite native scalar JSON")
    return json.loads(raw,parse_constant=bad)
def one(exe,problem,scheme,target,levels,backend,threads):
    case_text,expected=text(problem,scheme,target);env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-scalar-") as t:
        root=Path(t).resolve();case=root/"scalar-unit-box.toml";case.write_text(case_text,encoding="utf-8");out=root/"out"
        payload={"case":str(case),"levels":levels,"backends":[backend],"threads":threads,"out":str(out)}
        args=[str(Path(exe).resolve()),"call","study.scalar","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(root)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:r=subprocess.run(args,input=json.dumps(payload).encode(),stdout=stdout,stderr=stderr,cwd=root,env=env,timeout=25)
            except subprocess.TimeoutExpired:raise ValueError("Native scalar study timed out; active case untouched") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native scalar envelope exceeds 2 MiB")
            stdout.seek(0);raw=stdout.read()
        if r.returncode==2:
            n=strict_json(raw)
            if not isinstance(n,dict) or n.get("format")!="foehn.tool-result" or n.get("version")!=1 or n.get("tool")!="study.scalar" or n.get("tool_version")!=1 or n.get("status")!="failed-checks" or n.get("exit_code")!=2 or not isinstance(n.get("result"),dict) or not isinstance(n.get("diagnostics"),list) or not isinstance(n.get("limitations"),list):raise ValueError("Unexpected native scalar failed-checks envelope")
        else:n=_envelope(raw,"study.scalar",r.returncode)
        if r.returncode not in (0,2):raise ValueError("Native study rejected: "+str(n.get("diagnostics"))[:1200])
        result=n["result"];report=out/"scalar.md";data=out/"scalar.json"
        if Path(result.get("report","")).resolve()!=report or any(p.is_symlink() or p.resolve()!=p or not p.is_file() or p.stat().st_size>2*1024**2 for p in (report,data)):raise ValueError("Native scalar report missing or invalid")
        j=strict_json(data.read_bytes());md=report.read_text(encoding="utf-8")
    if not isinstance(j,dict) or j.get("failures")!=result.get("failures") or j.get("orders")!=result.get("orders") or not isinstance(j.get("failures"),list) or any(not isinstance(v,str) for v in j["failures"]) or bool(j["failures"])!=(r.returncode==2) or not nonneg(j.get("seconds")):raise ValueError("Native scalar verdict, errors and report disagree")
    rows=j.get("solves");orders=j["orders"]
    if not isinstance(rows,list) or len(rows)!=len(levels) or not isinstance(j.get("meshes"),list) or len(j["meshes"])!=len(levels) or not isinstance(orders,list) or len(orders)!=len(levels)-1 or any(not numeric(v) for v in orders):raise ValueError("Native scalar study matrix mismatch")
    for lev,row in zip(levels,rows):
        m=row.get("mms");outcome=row.get("outcome")
        if row.get("backend")!=backend or row.get("cells")!=64*8**lev or row.get("variant")!="" or not isinstance(m,dict) or m.get("cells")!=row["cells"] or not numeric(m.get("h")) or not math.isclose(m["h"],.25/2**lev,rel_tol=1e-10) or any(not nonneg(m.get(k)) for k in ("l2","linf","max_nonorth_deg")) or m["l2"]<=0 or not isinstance(outcome,dict) or type(outcome.get("converged")) is not bool or m.get("converged")!=outcome["converged"] or type(outcome.get("outer")) is not int or outcome["outer"]<=0 or not isinstance(outcome.get("residuals"),list) or len(outcome["residuals"])!=outcome["outer"] or any(not nonneg(x) for x in outcome["residuals"]):raise ValueError("Native scalar study row differs from requested mesh or malformed")
    computed=[math.log(a["mms"]["l2"]/b["mms"]["l2"])/math.log(a["mms"]["h"]/b["mms"]["h"]) for a,b in zip(rows,rows[1:])]
    if any(not math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9) for a,b in zip(computed,orders)):raise ValueError("Native observed order differs from independent L2 slope")
    return {"scheme":scheme,"status":n["status"],"exit_code":n["exit_code"],"expected_order":expected,"native":j,"case_toml":case_text,"case_sha256":hashlib.sha256(case_text.encode()).hexdigest(),"report_markdown":md,"independent_orders":computed}
def study(exe,d,free):
    if not isinstance(d,dict) or set(d)!={"preset","problem","schemes","backend","threads","target"}:raise ValueError("Choose only manufactured scalar verification options")
    preset,problem,schemes,backend,threads,target=(d[k] for k in ("preset","problem","schemes","backend","threads","target"))
    if not isinstance(preset,str) or not isinstance(problem,str) or preset not in PRESETS or problem not in PROBLEMS or backend not in BACKENDS or target not in ("scheme","second_order") or not isinstance(schemes,list) or not 1<=len(schemes)<=2 or any(s not in SCHEMES for s in schemes) or len(set(schemes))!=len(schemes) or type(threads) is not int or not 1<=threads<=4 or backend=="cpu-serial" and threads!=1:raise ValueError("Invalid bounded scalar benchmark options")
    if free is None or free<(512 if preset=="standard" else 256):raise ValueError("Requires 512 MiB available RAM for standard, 256 MiB for light")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    reports=[one(exe,problem,s,target,PRESETS[preset],backend,threads) for s in schemes]
    return {"native_tool":"study.scalar","options":{**d,"levels":PRESETS[preset]},"reports":reports,"status":"finished" if all(r["exit_code"]==0 for r in reports) else "failed-checks","available_ram_mib":free,"basis":"original native manufactured steady scalar on unit-box hex grids; numeric verification, not physical validation"}
