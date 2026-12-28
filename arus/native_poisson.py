"""Bounded original FoehnCraft manufactured Poisson pressure-solver benchmark."""
from __future__ import annotations
import hashlib,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
PRESETS={"light":[0,1,2],"standard":[1,2,3]}
SOLVERS=("amg","amg-double","jacobi")
BACKENDS=("cpu","cpu-serial")
def case_text(ratio):
    # Standalone manufactured unit box; no active project source/geometry.
    text='''case_format = "0.7"
[mesh.generate]
type = "hex"
dimension = 3
cells = [4, 4, 4]
lower = [0.0, 0.0, 0.0]
upper = [1.0, 1.0, 1.0]
[problem]
diffusivity = 1.0
velocity = [0.0, 0.0, 0.0]
manufactured = {}
'''
    for face in ("xmin","xmax","ymin","ymax","zmin","zmax"):
        text+=f'[problem.boundary.{face}]\ntype = "fixed-value"\nprofile = "manufactured"\n'
    return text+f'''[linear]
tolerance = 1e-10
[linear.amg]
smoother = "chebyshev"
degree = 2
precision = "mixed"
[study]
max_iteration_ratio = {ratio!r}
'''
def _finite(v):
    return type(v) in (int,float) and math.isfinite(v) and v>=0
def _bounded_list(v,allowed):
    return isinstance(v,list) and 1<=len(v)<=len(allowed) and all(isinstance(s,str) and s in allowed for s in v) and len(set(v))==len(v)
def _json(raw):
    def bad(_):raise ValueError("Non-finite native Poisson result")
    return json.loads(raw,parse_constant=bad)
def run_poisson(exe,d,available_mb):
    if not isinstance(d,dict) or set(d)!={"preset","solvers","backends","threads","repeat","max_iteration_ratio"}:raise ValueError("Choose bounded Poisson benchmark options only")
    preset=d["preset"];solvers=d["solvers"];backends=d["backends"];threads=d["threads"];repeat=d["repeat"];ratio=d["max_iteration_ratio"]
    if preset not in PRESETS or not _bounded_list(solvers,SOLVERS) or not _bounded_list(backends,BACKENDS):raise ValueError("Choose known CPU solver, backend and mesh preset")
    if type(threads)is not int or not 1<=threads<=4 or type(repeat)is not int or not 1<=repeat<=3 or type(ratio) not in (int,float) or not math.isfinite(ratio) or not 1<=ratio<=10:raise ValueError("Threads 1–4, repetitions 1–3, ratio threshold 1–10")
    if available_mb is None or available_mb<(512 if preset=="standard" else 256):raise ValueError("Poisson benchmark needs measured available RAM: 512 MiB standard or 256 MiB light")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft executable first")
    levels=PRESETS[preset];text=case_text(float(ratio));env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-poisson-") as t:
        scratch=Path(t).resolve();case=scratch/"poisson-unit-box.toml";case.write_text(text,encoding="utf-8");out=scratch/"out"
        payload={"case":str(case),"out":str(out),"threads":threads,"repeat":repeat,"levels":levels,"solvers":solvers,"backends":backends}
        args=[str(Path(exe).resolve()),"call","study.poisson","--json","--quiet","--input","-","--read-root",str(scratch),"--write-root",str(scratch)]
        with tempfile.TemporaryFile(dir=scratch) as stdout,tempfile.TemporaryFile(dir=scratch) as stderr:
            try:r=subprocess.run(args,input=json.dumps(payload).encode(),stdout=stdout,stderr=stderr,cwd=scratch,env=env,timeout=25)
            except subprocess.TimeoutExpired:raise ValueError("Native Poisson benchmark timed out; active case untouched") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native Poisson envelope exceeds 2 MiB")
            stdout.seek(0);raw=stdout.read()
        if r.returncode==2:
            n=_json(raw)
            if not isinstance(n,dict) or n.get("format")!="foehn.tool-result" or n.get("version")!=1 or n.get("tool")!="study.poisson" or n.get("tool_version")!=1 or n.get("status")!="failed-checks" or n.get("exit_code")!=2 or not isinstance(n.get("result"),dict) or not isinstance(n.get("diagnostics"),list) or not isinstance(n.get("limitations"),list):
                raise ValueError("Unexpected native failed-checks envelope")
        else:n=_envelope(raw,"study.poisson",r.returncode)
        if r.returncode not in (0,2):raise ValueError("Native Poisson action rejected: "+str(n.get("diagnostics"))[:1500])
        result=n["result"];report=out/"poisson.md";data=out/"poisson.json"
        if Path(result.get("report","")).resolve()!=report or any(p.is_symlink() or p.resolve()!=p or not p.is_file() or p.stat().st_size>2*1024**2 for p in (report,data)):
            raise ValueError("Native Poisson report missing or invalid")
        djson=_json(data.read_bytes());md=report.read_text(encoding="utf-8")
    if not isinstance(djson,dict) or djson.get("failures")!=result.get("failures") or djson.get("iteration_ratios")!=result.get("iteration_ratios") or not isinstance(result.get("failures"),list) or not all(isinstance(x,str) for x in result["failures"]) or bool(result["failures"])!=(r.returncode==2):
        raise ValueError("Native Poisson verdict and report disagree")
    solves=djson.get("solves");meshes=djson.get("meshes")
    if not isinstance(solves,list) or len(solves)!=len(levels)*len(solvers)*len(backends) or not isinstance(meshes,list) or len(meshes)!=len(levels) or not all(isinstance(v,str) for v in meshes) or not _finite(djson.get("seconds")):
        raise ValueError("Native Poisson report matrix mismatch")
    want={(l,s,b) for l in levels for s in solvers for b in backends};seen=set()
    for row in solves:
        if not isinstance(row,dict):raise ValueError("Malformed native Poisson row")
        key=(row.get("level"),row.get("solver"),row.get("backend"))
        if key not in want or key in seen or type(row["level"]) is not int or row.get("cells")!=64*8**row["level"] or type(row.get("iterations")) is not int or row["iterations"]<0 or not all(_finite(row.get(k)) for k in ("true_residual","setup_seconds","solve_seconds","ns_per_cell_iteration","diff_to_reference")) or row.get("bitwise_to_first_backend") not in (True,False,None):
            raise ValueError("Native Poisson row differs from bounded benchmark request")
        seen.add(key)
        h=row.get("hierarchy")
        if h is not None and (not isinstance(h,dict) or not isinstance(h.get("rows"),list) or len(h["rows"])>20 or not all(type(v)is int and v>0 for v in h["rows"]) or not _finite(h.get("operator_complexity"))):
            raise ValueError("Invalid native AMG hierarchy")
    ratios=result.get("iteration_ratios")
    if not isinstance(ratios,list) or any(not isinstance(x,list) or len(x)!=2 or x[0] not in solvers or not _finite(x[1]) for x in ratios):raise ValueError("Invalid native iteration ratio")
    return {"native_tool":"study.poisson","status":n["status"],"exit_code":n["exit_code"],"options":{"preset":preset,"levels":levels,"solvers":solvers,"backends":backends,"threads":threads,"repeat":repeat,"max_iteration_ratio":ratio},"native":djson,"report_markdown":md,"case_sha256":hashlib.sha256(text.encode()).hexdigest(),"case_toml":text,"server_available_ram_mib":available_mb,"basis":"actual original native manufactured unit-box pressure-solver benchmark; timings measured on executing computer, not active project or physical CFD validation"}
