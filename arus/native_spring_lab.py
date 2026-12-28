"""Educational native spring-law curve; no pressure/structural safety design."""
from __future__ import annotations
import csv,hashlib,io,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
def numeric(v):return type(v) in (int,float) and math.isfinite(v)
def normalize(d):
    keys={"law","k1_n_m","k2_n_m","preload_n","travel_mm","knee_mm","points"}
    if not isinstance(d,dict) or set(d)!=keys or d["law"] not in ("linear","progressive","series","parallel"):raise ValueError("Choose a bounded educational spring law")
    law=d["law"];k1,k2,p,t,knee,n=(d[k] for k in ("k1_n_m","k2_n_m","preload_n","travel_mm","knee_mm","points"))
    if not all(numeric(v) for v in (k1,k2,p,t,knee)) or not 10<=k1<=100000 or not 10<=k2<=100000 or not 0<=p<=1000 or not 1<=t<=100 or not 0<=knee<=100 or type(n) is not int or not 5<=n<=101:raise ValueError("Spring stiffness 10–100000 N/m, preload 0–1000 N, travel 1–100 mm, 5–101 points")
    if law=="progressive" and not 0<knee<t:raise ValueError("Progressive knee must be strictly inside travel")
    if law in ("series","parallel") and p!=0:raise ValueError("Educational series and parallel use zero preload for both linear springs")
    return {**d,"travel_m":t*.001,"knee_m":knee*.001}
def case_text(p):
    law=p["law"];k1=p["k1_n_m"];k2=p["k2_n_m"];pre=p["preload_n"];t=p["travel_m"]
    s=f'''[run]
end_time = 0.01
step = 0.0001
[[bodies]]
name = "educational_spring"
mass = 1.0
lift = [0.0, {t!r}]
[[bodies.springs]]
name = "s1"
'''
    if law=="progressive":
        s+=f'type = "progressive"\npreload = {float(pre)!r}\nrates = [{float(k1)!r}, {float(k2)!r}]\nknees = [{p["knee_m"]!r}]\n'
    else:
        s+=f'type = "linear"\nk = {float(k1)!r}\npreload = {float(pre)!r}\n'
    if law in ("series","parallel"):
        s+=f'[[bodies.springs]]\nname = "s2"\ntype = "linear"\nk = {float(k2)!r}\npreload = 0.0\n[bodies.spring_law]\n{law} = ["s1", "s2"]\n'
    return s
def theory(p,x):
    law=p["law"];k1=p["k1_n_m"];k2=p["k2_n_m"];pre=p["preload_n"];knee=p["knee_m"]
    if law=="progressive":
        force=pre+k1*min(x,knee)+k2*max(0,x-knee)
        # Native numerical stiffness uses central difference around an internal knee.
        k=(k1+k2)/2 if abs(x-knee)<1e-12 else k1 if x<knee else k2
        return force,k
    k=k1 if law=="linear" else k1+k2 if law=="parallel" else 1/(1/k1+1/k2)
    return pre+k*x,k

def run(exe,d,free):
    p=normalize(d)
    if free is None or free<128:raise ValueError("Requires at least 128 MiB available RAM")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    s=case_text(p);env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-spring-") as td:
        root=Path(td).resolve();case=root/"spring.toml";case.write_text(s,encoding="utf8");out=root/"curve.csv"
        payload={"case":str(case),"body":"educational_spring","points":p["points"],"csv":str(out)}
        args=[str(Path(exe).resolve()),"call","body.springcurve","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(root)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:ret=subprocess.run(args,input=json.dumps(payload,allow_nan=False).encode(),stdout=stdout,stderr=stderr,cwd=root,env=env,timeout=12)
            except subprocess.TimeoutExpired:raise ValueError("Native spring curve timed out; active project unchanged") from None
            if stdout.tell()>256*1024:raise ValueError("Native spring envelope too large")
            stdout.seek(0);n=_envelope(stdout.read(),"body.springcurve",ret.returncode)
        if ret.returncode!=0 or n["status"]!="finished":raise ValueError("Native spring curve rejected: "+str(n.get("diagnostics"))[:1000])
        if out.is_symlink() or not out.is_file() or not 0<out.stat().st_size<256*1024:raise ValueError("Native spring CSV missing or invalid")
        raw=out.read_bytes()
    native=n["result"];rows=native.get("points")
    if native.get("body")!="educational_spring" or native.get("seat")!=0 or native.get("stop")!=p["travel_m"] or native.get("block") is not None or not numeric(native.get("preload")) or not math.isclose(native["preload"],p["preload_n"],abs_tol=1e-8) or not isinstance(rows,list) or len(rows)!=p["points"]:raise ValueError("Native spring curve identity or point count mismatch")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if reader.fieldnames!=["lift","force","stiffness"]:raise ValueError("Native spring CSV columns differ")
    native_csv=list(reader)
    if len(native_csv)!=len(rows):raise ValueError("Native spring CSV count mismatch")
    max_err=0;checks=[]
    for i,(row,csvrow) in enumerate(zip(rows,native_csv)):
        if not isinstance(row,dict) or set(row)!={"lift","force","stiffness"} or not all(numeric(x) for x in row.values()) or row["stiffness"]<0:raise ValueError("Malformed native spring point")
        x=p["travel_m"]*i/(p["points"]-1);f,k=theory(p,x);actual=row["force"]
        if not math.isclose(row["lift"],x,abs_tol=1e-12) or not math.isclose(actual,f,rel_tol=1e-8,abs_tol=1e-7):raise ValueError("Native spring force differs from independent educational formula")
        # Native stiffness is numerical; very near knee or travel ends its
        # central probe blends neighbouring rates, whereas force is exact.
        near=p["law"]=="progressive" and abs(x-p["knee_m"])<1e-6
        if not near and not math.isclose(row["stiffness"],k,rel_tol=2e-4,abs_tol=.01):raise ValueError("Native spring stiffness differs from independent slope")
        if near and not min(p["k1_n_m"],p["k2_n_m"])*.999<=row["stiffness"]<=max(p["k1_n_m"],p["k2_n_m"])*1.001:raise ValueError("Native progressive knee stiffness not between adjacent rates")
        for key in reader.fieldnames:
            v=float(csvrow[key])
            if not math.isfinite(v) or not math.isclose(v,row[key],rel_tol=2e-8,abs_tol=1e-10):raise ValueError("Native spring CSV differs from envelope")
        max_err=max(max_err,abs(actual-f));checks.append({"lift_m":x,"force_n":f,"theoretical_stiffness_n_m":k,"native_stiffness_n_m":row["stiffness"],"near_knee":near})
    return {"native_tool":"body.springcurve","status":"finished","options":d,"native":native,"theory":checks,"max_force_error_n":max_err,"case_toml":s,"native_csv":raw.decode("utf8"),"native_csv_sha256":hashlib.sha256(raw).hexdigest(),"basis":"Educational quasi-static ideal spring law; no pressure relief sizing, equipment certification or dynamic simulation."}
