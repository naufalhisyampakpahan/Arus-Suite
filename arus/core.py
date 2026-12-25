"""Project storage, conservative TOML editing, and the genuine FoehnCraft CLI."""
from __future__ import annotations
import json, math, os, re, shutil, subprocess, sys, tempfile, time, uuid
from dataclasses import dataclass
from pathlib import Path
import tomlkit

VERSION="1.0.0"
ROOT=Path(__file__).resolve().parents[1]
PROJECT_SCHEMA=1

def find_solver():
    native = ROOT/".tools"/"foehncraft-2.3.0"/("foehn.exe" if os.name=="nt" else "foehn")
    names=[os.getenv("FOEHNCRAFT_EXE"),str(native),shutil.which("foehn"),shutil.which("foehn.exe")]
    if os.name=="nt":
        names.append(str(Path.home()/"Downloads/Compressed/foehncraft-2.3.0-windows-x86_64/foehncraft-2.3.0-windows-x86_64/foehn.exe"))
    names.extend(str(p) for p in (ROOT/".tools").glob("**/foehn.exe" if os.name=="nt" else "**/foehn") if p.is_file())
    return next((Path(n).resolve() for n in names if n and Path(n).is_file()),None)

def atomic_write(path:Path, text:str):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd, temp=tempfile.mkstemp(prefix=".arus-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as f:
            f.write(text);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)

@dataclass
class Project:
    folder:Path
    label:str
    case:Path
    language:str="id"
    quality:str="low"
    def persist(self):
        rel=os.path.relpath(self.case,self.folder)
        atomic_write(self.folder/"project.arus.json",json.dumps({"schema":PROJECT_SCHEMA,"name":self.label,"case":rel,"language":self.language,"quality":self.quality},indent=2))
    @classmethod
    def open(cls,file):
        file=Path(file).resolve(); d=json.loads(file.read_text(encoding="utf-8"))
        if d.get("schema")!=PROJECT_SCHEMA:raise ValueError("Unsupported project schema")
        p=(file.parent/d["case"]).resolve()
        if not p.is_file() or p.suffix.lower()!=".toml":raise ValueError("Case TOML is missing")
        return cls(file.parent,str(d["name"]),p,d.get("language","id") if d.get("language") in ("id","en") else "id",d.get("quality","low") if d.get("quality") in ("low","medium","high") else "low")
    @classmethod
    def create(cls,folder,name,template=None):
        folder=Path(folder).resolve()
        if (folder/"project.arus.json").exists():raise FileExistsError("Project already exists")
        folder.mkdir(parents=True,exist_ok=True)
        case=folder/"case.toml"
        if case.exists():raise FileExistsError("Case already exists")
        atomic_write(case,Path(template).read_text(encoding="utf-8") if template else block_case())
        p=cls(folder,name.strip() or folder.name,case);p.persist();return p
    @classmethod
    def import_case(cls,case,folder=None):
        case=Path(case).resolve()
        if not case.is_file() or case.suffix.lower()!=".toml":raise ValueError("Choose an existing TOML case")
        tomlkit.parse(case.read_text(encoding="utf-8-sig"))
        folder=Path(folder or case.parent).resolve()
        # Do not modify imported source. Persist only when asked explicitly.
        return cls(folder,case.stem,case)
    def run_folder(self,kind):
        out=self.folder/"runs"/(time.strftime("%Y%m%d-%H%M%S")+"-"+kind+"-"+uuid.uuid4().hex[:6])
        out.mkdir(parents=True,exist_ok=False)
        return out

def block_case(lengths=(2.0,.5,.5),cells=(24,8,8)):
    L=[float(x) for x in lengths];N=[int(x) for x in cells]
    if len(L)!=3 or len(N)!=3 or not all(math.isfinite(x) and x>0 for x in L):raise ValueError("Lengths must be three positive numbers")
    if not all(1<=x<=512 for x in N) or math.prod(N)>2_000_000:raise ValueError("Cell count outside safe preview limits (max 2,000,000)")
    return f'''# Generic laminar 3D rectangular channel; demonstration only.
case_format = "0.6"
[mesh.generate]
type = "hex"
dimension = 3
upper = {json.dumps(L)}
cells = {json.dumps(N)}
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
class Case:
    def __init__(self,path):
        self.path=Path(path).resolve();self.doc=tomlkit.parse(self.path.read_text(encoding="utf-8-sig"))
    def value(self,*keys,default=None):
        d=self.doc
        for k in keys:
            if not hasattr(d,"get") or k not in d:return default
            d=d[k]
        return d.unwrap() if hasattr(d,"unwrap") else d
    def set(self,keys,value):
        if not keys:raise ValueError("Empty TOML path")
        d=self.doc
        for k in keys[:-1]:
            if k not in d:d[k]=tomlkit.table()
            d=d[k]
            if not hasattr(d,"get"):raise ValueError(f"Not a table: {k}")
        d[keys[-1]]=value
    @property
    def boundaries(self):
        b=self.value("boundary",default={})
        return sorted(b) if isinstance(b,dict) else []
    def configure_boundary(self,name,updates):
        if name not in self.boundaries:raise ValueError("Select an existing boundary")
        current=self.doc["boundary"][name]
        typ=str(updates.get("type",current.get("type","wall")))
        allowed={"wall","velocity-inlet","mass-flow-inlet","static-pressure-inlet","total-pressure-inlet","static-pressure-outlet","total-pressure-outlet","convective-outlet","slip-wall","symmetry","wedge","periodic"}
        if typ not in allowed:raise ValueError("Unsupported listed boundary type")
        for key,value in updates.items():
            if key=="type" and typ!=str(current.get("type")):
                # Changing types with unknown options can silently invalidate data. Preserve until explicit new type is supported.
                raise ValueError("Change boundary types using advanced TOML editor; graphical edits preserve existing type")
            if key!="type" and key not in current:raise ValueError("Only existing boundary parameters are edited in this build")
            current[key]=value
    def save_copy(self,new=None):
        base=self.path.stem.split("-edited-",1)[0][:40]
        new=Path(new or self.path.with_name(base+"-edited-"+uuid.uuid4().hex[:8]+".toml")).resolve()
        if new==self.path:raise ValueError("Save a new revision, not the source")
        if new.parent!=self.path.parent:raise ValueError("Save revisions beside the source to preserve relative mesh paths")
        if new.exists():raise FileExistsError("Revision already exists")
        text=tomlkit.dumps(self.doc);tomlkit.parse(text);atomic_write(new,text);return new

def parse_typed(s,old):
    if isinstance(old,bool):
        if s.lower() not in ("true","false"):raise ValueError("Expected true/false")
        return s.lower()=="true"
    if isinstance(old,int):return int(s)
    if isinstance(old,float):
        x=float(s)
        if not math.isfinite(x):raise ValueError("Input must be finite")
        return x
    if isinstance(old,list):
        x=json.loads(s)
        if not isinstance(x,list) or len(x)!=len(old):raise ValueError("Expected same-length numeric vector")
        if not all(isinstance(i,(int,float)) and math.isfinite(i) for i in x):raise ValueError("Expected finite numbers")
        return x
    if isinstance(old,str):return s
    raise ValueError("This property is advanced TOML")

class Solver:
    def __init__(self,exe):self.exe=Path(exe).resolve()
    def command(self,kind,path,out=None,threads=2):
        if not self.exe.is_file():raise FileNotFoundError("Select the original FoehnCraft executable")
        path=Path(path).resolve()
        if kind=="check":return [str(self.exe),"flow",str(path),"--threads",str(int(threads)),"--check"]
        if kind=="mesh":return [str(self.exe),"mesh",str(path),"--out",str(out),"--vtu"]
        if kind=="flow":return [str(self.exe),"flow",str(path),"--threads",str(int(threads)),"--out",str(out)]
        raise ValueError("Invalid solver action")
    def execute(self,kind,path,out=None,threads=2,timeout=120):
        cmd=self.command(kind,path,out,threads)
        return subprocess.run(cmd,cwd=Path(path).resolve().parent,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)

def residuals(folder,limit=None):
    import csv
    from collections import deque
    p=Path(folder)/"residuals.csv"
    if not p.is_file():p=Path(folder)/"history.csv"
    if not p.is_file():return []
    # Stream native rows. GUI bounds retained memory rather than materializing full history.
    out=deque(maxlen=limit) if limit is not None else []
    try:
        with p.open(encoding="utf-8",errors="replace") as f:
            for row in csv.DictReader(l for l in f if l.strip() and not l.startswith("#")):
                if not all(k in row for k in ("momentum_x","continuity")) or not ("iteration" in row or "step" in row):continue
                try:
                    r={k:float(v) for k,v in row.items() if v not in (None,"") and k is not None};r.setdefault("iteration",r.get("step",0));out.append({k:v for k,v in r.items() if math.isfinite(v)})
                except (TypeError,ValueError):continue
    except (OSError,csv.Error):pass
    return list(out)

def read_summary(folder):
    path=Path(folder)/"result.json"
    if not path.is_file():return {}
    return json.loads(path.read_text(encoding="utf-8"))
def ram_estimate(text):
    match=re.search(r"host memory about\s+([\d.]+)\s*(KB|MB|GB)",text,re.I)
    if not match:return None
    return float(match.group(1))*{"KB":1/1024,"MB":1,"GB":1024}[match.group(2).upper()]

