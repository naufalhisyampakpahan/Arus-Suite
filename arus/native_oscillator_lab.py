"""Educational original body.run oscillator; no pressure loading or equipment design."""
from __future__ import annotations
import csv,hashlib,io,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def normalize(d):
    keys={"mass_kg","stiffness_n_m","damping_ratio","amplitude_mm","cycles","samples_per_cycle"}
    if not isinstance(d,dict) or set(d)!=keys:raise ValueError("Only bounded ideal oscillator parameters accepted")
    m,k,z,a,c,n=(d[x] for x in ("mass_kg","stiffness_n_m","damping_ratio","amplitude_mm","cycles","samples_per_cycle"))
    if not all(finite(x) for x in (m,k,z,a)) or not .1<=m<=10 or not 10<=k<=10000 or not 0<=z<=.8 or not .5<=a<=20 or type(c) is not int or not 1<=c<=3 or type(n) is not int or n not in (100,200,400):raise ValueError("Mass 0.1–10 kg, stiffness 10–10,000 N/m, damping ratio 0–0.8, amplitude 0.5–20 mm, one to three cycles, 100/200/400 samples per period")
    w=math.sqrt(k/m);period=2*math.pi/w;A=a*.001;dt=period/n;steps=c*n;end=dt*steps
    return {**d,"omega":w,"period":period,"damping":2*z*math.sqrt(k*m),"amplitude_m":A,"equilibrium_m":3*A,"stop_m":6*A,"step_s":dt,"steps":steps,"end_s":end}

def case_text(p):
    return f'''[run]
end_time = {p["end_s"]!r}
step = {p["step_s"]!r}
[[bodies]]
name = "educational_oscillator"
mass = {float(p["mass_kg"])!r}
lift = [0.0, {p["stop_m"]!r}]
start = {{ lift = {p["equilibrium_m"]+p["amplitude_m"]!r}, velocity = 0.0 }}
[bodies.load]
force = {p["stiffness_n_m"]*p["equilibrium_m"]!r}
[[bodies.springs]]
name = "s1"
type = "linear"
k = {float(p["stiffness_n_m"])!r}
preload = 0.0
[[bodies.springs]]
name = "damping"
type = "damper"
damping = {p["damping"]!r}
'''

def exact(p,t):
    z=p["damping_ratio"];w=p["omega"];wd=w*math.sqrt(1-z*z);A=p["amplitude_m"];e=math.exp(-z*w*t)
    return p["equilibrium_m"]+A*e*(math.cos(wd*t)+z*w/wd*math.sin(wd*t)),-A*e*w*w/wd*math.sin(wd*t)

def run(exe,d,free):
    p=normalize(d)
    if free is None or free<128:raise ValueError("Requires at least 128 MiB available RAM")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    text=case_text(p);env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-oscillator-") as td:
        root=Path(td).resolve();case=root/"oscillator.toml";case.write_text(text,encoding="utf8");out=root/"out"
        args=[str(Path(exe).resolve()),"call","body.run","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(root)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:ret=subprocess.run(args,input=json.dumps({"case":str(case),"out":str(out)}).encode(),stdout=stdout,stderr=stderr,cwd=root,env=env,timeout=15)
            except subprocess.TimeoutExpired:raise ValueError("Native oscillator timed out; active project unchanged") from None
            if stdout.tell()>256*1024:raise ValueError("Native oscillator envelope too large")
            stdout.seek(0);n=_envelope(stdout.read(),"body.run",ret.returncode)
        if ret.returncode!=0 or n["status"]!="finished":raise ValueError("Native oscillator rejected: "+str(n.get("diagnostics"))[:1000])
        csvpath=out/"educational_oscillator.csv";resultpath=out/"result.json"
        if any(q.is_symlink() or not q.is_file() or not 0<q.stat().st_size<=1024**2 for q in (csvpath,resultpath)):raise ValueError("Native oscillator files missing or invalid")
        raw=csvpath.read_bytes();result_raw=resultpath.read_bytes()
    native=n["result"]
    if json.loads(result_raw)!=native or native.get("format")!="foehncraft.body-result" or native.get("version")!=1 or native.get("name")!="oscillator" or not isinstance(native.get("bodies"),list) or len(native["bodies"])!=1 or type(native.get("steps")) is not int or native["steps"] not in (p["steps"],p["steps"]+1):raise ValueError("Native oscillator result does not match requested case or steps")
    b=native["bodies"][0];end=b.get("end")
    if b.get("name")!="educational_oscillator" or b.get("seat")!=0 or b.get("stop")!=p["stop_m"] or b.get("spring_block") is not None or not isinstance(end,dict) or end.get("mode")!="free" or end.get("impacts")!=0 or b.get("events")!=[] or end.get("latched") is not False or not finite(b.get("ledger_defect_relative")) or b["ledger_defect_relative"]<0:raise ValueError("Native oscillator encountered an unexpected contact or invalid report")
    columns=["time","lift","velocity","acceleration","load","spring","damper","expression","friction","gravity","mode","impacts","kinetic","work_load","work_spring","work_damper","work_friction","impact_loss","ledger_defect"]
    reader=csv.DictReader(io.StringIO(raw.decode("utf8")))
    if reader.fieldnames!=columns:raise ValueError("Native oscillator CSV schema mismatch")
    rows=[];err_x=err_v=0.;last_t=-1.;E0=.5*p["stiffness_n_m"]*p["amplitude_m"]**2
    for row in reader:
        values={k:float(row[k]) for k in columns if k not in ("mode","impacts")}
        if not all(math.isfinite(x) for x in values.values()) or row["mode"]!="free" or row["impacts"]!="0" or values["time"]<last_t or not 0<values["lift"]<p["stop_m"]:raise ValueError("Native oscillator CSV contact, time or nonfinite guard failed")
        t=values["time"];x=values["lift"];v=values["velocity"];last_t=t
        xa,va=exact(p,t);err_x=max(err_x,abs(x-xa));err_v=max(err_v,abs(v-va));E=.5*p["mass_kg"]*v*v+.5*p["stiffness_n_m"]*(x-p["equilibrium_m"])**2
        rows.append({"time_s":t,"lift_m":x,"velocity_m_s":v,"analytic_lift_m":xa,"analytic_velocity_m_s":va,"energy_j":E})
    if len(rows)!=native["steps"]+1 or not math.isclose(last_t,p["end_s"],rel_tol=1e-8,abs_tol=1e-10) or not math.isclose(rows[-1]["lift_m"],end["lift"],rel_tol=1e-10,abs_tol=1e-12) or not math.isclose(rows[-1]["velocity_m_s"],end["velocity"],rel_tol=1e-9,abs_tol=1e-12):raise ValueError("Native oscillator CSV and result endpoint disagree")
    ex=err_x/p["amplitude_m"];ev=err_v/(p["amplitude_m"]*p["omega"])
    if ex>5e-4 or ev>5e-4:raise ValueError("Native oscillator deviates from analytic response beyond 0.05% amplitude/speed scale")
    if abs(rows[0]["energy_j"]-E0)>max(1e-12,E0*1e-8) or any(v["energy_j"]>E0*(1+2e-4)+1e-12 for v in rows):raise ValueError("Native oscillator energy exceeds initial ideal mechanical energy")
    return {"native_tool":"body.run","status":"finished","options":d,"natural_period_s":p["period"],"equilibrium_m":p["equilibrium_m"],"damping_n_s_m":p["damping"],"native":native,"rows":rows,"normalized_lift_error":ex,"normalized_velocity_error":ev,"initial_relative_energy_j":E0,"final_relative_energy_j":rows[-1]["energy_j"],"case_toml":text,"native_csv":raw.decode("utf8"),"native_csv_sha256":hashlib.sha256(raw).hexdigest(),"basis":"Ideal free mechanical response around constant bias equilibrium; no impacts, pressure, real equipment or safety design."}
