"""Offline-only workbench service. Never listens on a non-loopback address."""
from __future__ import annotations
import argparse, base64, csv, hashlib, html, json, mimetypes, os, secrets, shutil, signal, subprocess, sys, threading, time, uuid, webbrowser
from collections import deque
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from .core import *
from .viewer import quality_geometry,load_data,meta,geometry
from .post import PostSeries,probe
from .steam_table import steam_state,steam_saturation_table
from .solver_audit import result_audit,solve_audit
from .mesh_tools import mesh_config,plan as mesh_plan,quality_histogram,quality_selection,read_study
from .mesh_candidates import plan as candidate_plan,quality_row,eligibility,recommend
from .cad_study import cad_plan,mesh_row,compare as cad_compare,sha_file
from .cad import cad_available,worker_args,surface_preview,cad_case,import_surface,cad_python
from .cad_worker import dimensions,sketch_plane,hole_list,curve_profile,mesh_box_config
from .bundle import imported_zip,export_bundle,migrate_elbow_bundle
from .suite import MODULES,NAMES,module_url,native_open,SuiteLock
from .multiphase import vof_summary
from .heat_exchanger import summarize as exchanger_summary
from .cht import native_zones,apply_cht,interfaces as cht_interfaces
from .porous import apply_porous
from .rotation import apply_mrf
from .dispersed import apply_dispersed,two_fluid_summary
from .parameter_study import available as parameter_options,parameter_plan,row as parameter_row
from .flow_config import catalogue,material_at,apply_config,number as flow_number
from .capabilities import capabilities
from .native_inspector import engine_inventory,diagnostic_codes,resolve_case,estimate_case
from .result_pages import browse as native_result_browse
from .face_drafts import face_draft_action

TOKEN=secrets.token_urlsafe(24)
WEB=ROOT/"web"
MAX_BODY=25_000_000
def safe_name(name):
    if not name or Path(name).name!=name or name.startswith(".") or not re.fullmatch(r"[A-Za-z0-9_. -]{1,120}",name):raise ValueError("Invalid file name")
    return name

def available_mb():
    if sys.platform.startswith("linux"):
        try:
            s=Path("/proc/meminfo").read_text();return int(re.search(r"MemAvailable:\s+(\d+)",s)[1])/1024
        except:pass
    if os.name=="nt":
        try:
            import ctypes
            class M(ctypes.Structure):_fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ("total","avail","page","availpage","virtual","availvirtual","extended")]
            m=M();m.length=ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):return m.avail/1024**2
        except:pass
    return None

def validate_case(path,folder):
    c=Case(path)
    if not c.value("mesh","file",default=None) and not c.value("mesh","generate",default=None) and not c.value("mesh","block",default=None) and not c.value("mesh","annulus",default=None):raise ValueError("Case needs a mesh file or generated mesh")
    mesh_file=c.value("mesh","file",default=None)
    if mesh_file and not (Path(path).parent/mesh_file).is_file():raise ValueError(f"File mesh tidak ditemukan / Mesh file not found: {mesh_file}. Sertakan file tersebut bersama TOML / Include it with the TOML.")
    # Known file-bearing keys are constrained to the imported project's directory.
    base=Path(folder).resolve()
    def walk(o):
        if isinstance(o,dict):
            for k,v in o.items():
                if isinstance(v,str) and k in ("file","table","path","include","restart","directory"):
                    p=(Path(path).parent/v).resolve()
                    if not p.is_relative_to(base):raise ValueError(f"Referenced path leaves the local project: {k}")
                if k=="include" and isinstance(v,list):
                    for e in v:
                        if isinstance(e,str) and not (Path(path).parent/e).resolve().is_relative_to(base):raise ValueError("Include outside project")
                walk(v)
        elif isinstance(o,list):
            for a in o:walk(a)
    walk(c.doc.unwrap())

class Workbench:
    def __init__(self,root,exe):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.exe=Path(exe).resolve() if exe else find_solver()
        self.project=None;self.grid=None;self.grid_path=None;self.result=None;self.out=None;self.quality_report={};self.logs=deque(maxlen=1800);self.phase="idle";self.process=None;self.lock=threading.RLock();self.cancel=False;self.check_estimate=None
        self.post=None;self._post_key=None;self.study_task=None;self.study_process=None;self.study_cancel=False;self._inspection_cache=None;self.cad_ref=None;self.cad_status=cad_available();self._mesh_cache={};self.open_default()
    def open_default(self):
        p=self.root/"channel-demo"
        selection=self.root/"last-project.json"
        if selection.is_file():
            try:
                key=json.loads(selection.read_text(encoding="utf-8"))["id"];candidate=self.root/safe_name(key)
                if (candidate/"project.arus.json").is_file():p=candidate
            except Exception:pass
        if (p/"project.arus.json").is_file():self.project=Project.open(p/"project.arus.json")
        else:self.project=Project.create(p,"3D rectangular channel",ROOT/"examples/channel.toml")
        self.read_cad_selection();self.restore_latest()
    def case_digest(self):return hashlib.sha256(self.project.case.read_bytes()).hexdigest()
    def sketch_draft(self):
        p=self.project.folder/"sketch-draft.json"
        try:return json.loads(p.read_text(encoding="utf-8"))
        except (OSError,ValueError):return None
    def save_sketch(self,data):
        self.guard_idle()
        d=self.normalize_sketch(data)
        atomic_write(self.project.folder/"sketch-draft.json",json.dumps(d,indent=2))
    def normalize_sketch(self,data):
        mode=data.get("mode")
        if mode=="curve":
            if data.get("closed") is not True:raise ValueError("Save a closed curved sketch")
            profile=curve_profile(data);h=float(data.get("height",100));snap=float(data.get("snap",5))
            if not math.isfinite(h) or not 10<=h<=1000 or snap not in (0,1,2,5,10):raise ValueError("Invalid curve sketch dimensions")
            d={"mode":"curve",**profile,**sketch_plane(data),"height":h,"snap":snap,"closed":True}
            return d
        if mode not in ("polygon","rectangle","circle"):raise ValueError("Unsupported sketch tool")
        def point(v):
            if not isinstance(v,list) or len(v)!=2:raise ValueError("Invalid sketch position")
            xy=[float(x) for x in v]
            if not all(math.isfinite(x) and abs(x)<=1000 for x in xy):raise ValueError("Sketch position outside 1000 mm limit")
            return xy
        pts=data.get("points",[])
        if not isinstance(pts,list) or len(pts)>20:raise ValueError("Sketch limit: 20 vertices")
        center=data.get("center")
        r=float(data.get("radius",0));h=float(data.get("height",150));step=float(data.get("snap",5))
        if not all(math.isfinite(x) for x in (r,h,step)) or not 0<=r<=500 or not 10<=h<=1000 or step not in (0,1,2,5,10,20):raise ValueError("Invalid sketch dimensions")
        d={"mode":mode,"points":[point(v) for v in pts],"center":point(center) if center is not None else None,"radius":r,"height":h,"snap":step,"closed":bool(data.get("closed"))}
        if "plane" in data or "offset" in data:d.update(sketch_plane(data))
        if "holes" in data:d["holes"]=hole_list(data)
        if mode=="rectangle":
            for k in ("lockWidth","lockHeight"):
                if k in data:d[k]=bool(data[k])
        if "constraints" in data:
            raw=data["constraints"]
            if not isinstance(raw,list) or len(raw)>60:raise ValueError("Invalid polygon constraint list")
            if raw and (mode!="polygon" or not d["closed"] or len(d["points"])<3):raise ValueError("Axis constraints require a closed polygon")
            n=len(d["points"]);seen=set();constraints=[];axes={};lengths=[]
            for c in raw:
                if not isinstance(c,dict):raise ValueError("Invalid polygon constraint")
                kind=c.get("kind")
                if kind in ("horizontal","vertical"):
                    edge=c.get("edge")
                    if type(edge) is not int or not 0<=edge<n or set(c)!={"kind","edge"} or ("edge",edge) in seen:raise ValueError("Invalid or duplicate axis constraint")
                    axis=1 if kind=="horizontal" else 0
                    if abs(d["points"][edge][axis]-d["points"][(edge+1)%n][axis])>1e-7:raise ValueError("Axis constraint is not satisfied")
                    seen.add(("edge",edge));axes[edge]=axis;constraints.append({"kind":kind,"edge":edge})
                elif kind=="fixed":
                    vertex=c.get("vertex")
                    if type(vertex) is not int or not 0<=vertex<n or set(c)!={"kind","vertex","position"} or ("vertex",vertex) in seen:raise ValueError("Invalid or duplicate fixed vertex")
                    pos=point(c["position"])
                    if any(abs(a-b)>1e-7 for a,b in zip(pos,d["points"][vertex])):raise ValueError("Fixed vertex position is not satisfied")
                    seen.add(("vertex",vertex));constraints.append({"kind":kind,"vertex":vertex,"position":pos})
                elif kind=="length":
                    edge=c.get("edge");delta=c.get("delta")
                    if type(edge) is not int or not 0<=edge<n or set(c)!={"kind","edge","delta"} or ("length",edge) in seen:raise ValueError("Invalid or duplicate length constraint")
                    if type(delta) not in (int,float) or not math.isfinite(delta) or not .001<=abs(delta)<=2000:raise ValueError("Length must be 0.001–2000 mm")
                    seen.add(("length",edge));lengths.append((edge,delta));constraints.append({"kind":kind,"edge":edge,"delta":delta})
                else:raise ValueError("Unsupported polygon constraint")
            for edge,delta in lengths:
                if edge not in axes:raise ValueError("Length requires an H/V axis constraint")
                axis=1-axes[edge]
                if abs(d["points"][(edge+1)%n][axis]-d["points"][edge][axis]-delta)>1e-7:raise ValueError("Length constraint is not satisfied")
            # Validate affine cycle consistency independently of the browser.
            # Individual coordinate residuals alone can conceal an inconsistent
            # cycle when small residuals sum around a chain.
            if lengths:
                for axis in (0,1):
                    adj=[[] for _ in range(n)]
                    def join(edge,delta):
                        a,b=edge,(edge+1)%n
                        adj[a].append((b,delta));adj[b].append((a,-delta))
                    for edge,axis_zero in axes.items():
                        if axis_zero==axis:join(edge,0)
                    for edge,delta in lengths:
                        if axes[edge]!=axis:join(edge,delta)
                    offsets={};fixed={c["vertex"]:c["position"][axis] for c in constraints if c["kind"]=="fixed"}
                    for root in range(n):
                        if root in offsets:continue
                        offsets[root]=0;queue=[root];anchor=None
                        for a in queue:
                            if a in fixed:
                                av=fixed[a]-offsets[a]
                                if anchor is not None and abs(anchor-av)>1e-8:raise ValueError("Conflicting fixed coordinates")
                                anchor=av
                            for b,delta in adj[a]:
                                v=offsets[a]+delta
                                if b not in offsets:offsets[b]=v;queue.append(b)
                                elif abs(offsets[b]-v)>1e-8:raise ValueError("Conflicting length cycle")
            d["constraints"]=constraints
        if mode=="rectangle" and len(d["points"])>2:raise ValueError("Rectangle needs two corners")
        if mode=="circle" and len(d["points"])!=0:raise ValueError("Circle does not use polygon vertices")
        return d
    def mesh_digest(self):
        if self.cad_ref is not None and not self.cad_meta().get("mesh_ready"):return None
        c=Case(self.project.case);m=c.value("mesh",default={})
        if not m:return None
        raw=json.dumps(m,sort_keys=True,default=str).encode("utf-8")
        f=m.get("file") if isinstance(m,dict) else None
        if f:
            p=(self.project.case.parent/f).resolve()
            try:
                st=p.stat();key=(str(p),st.st_size,st.st_mtime_ns)
                h=self._mesh_cache.get(key)
                if h is None:
                    h=hashlib.sha256(p.read_bytes()).hexdigest();self._mesh_cache={key:h}
                raw+=h.encode("ascii")
            except OSError:return None
        return hashlib.sha256(raw).hexdigest()
    def revision(self):
        m=self.cad_meta() or {};raw=[self.project.folder.name,self.case_digest(),self.mesh_digest(),str(self.cad_ref),m.get("draft_assignments"),self.phase,str(self.out),self.project.language,self.project.quality]
        return hashlib.sha256(json.dumps(raw).encode()).hexdigest()
    def pipeline(self):
        c=Case(self.project.case);cad=self.cad_meta();mh=self.mesh_digest();casehash=self.case_digest();history=self.history()
        any_mesh=any(h.get("kind") in ("mesh","flow") and h.get("status")=="done" for h in history)
        any_result=any(h.get("kind")=="flow" and h.get("status") in ("done","diagnostic") for h in history)
        matches=[h for h in history if h.get("status") in ("done","diagnostic") and mh is not None and (h.get("mesh_hash")==mh if h.get("mesh_hash") is not None else h.get("case_hash")==casehash)]
        mesh_ok=any(h.get("kind") in ("mesh","flow") for h in matches)
        source_ok=mh is not None
        geo=bool(cad or c.value("mesh",default=None))
        phys=bool(c.value("fluid",default=None) and c.value("boundary",default=None))
        current_runs=[h for h in matches if h.get("kind")=="flow" and h.get("case_hash")==casehash]
        current_loaded=bool(self.out and any(h["id"]==self.out.name for h in current_runs))
        flow_ok=bool(self.result and current_loaded)
        result_ok=bool(flow_ok and self.grid is not None)
        converged=bool(flow_ok and self.phase!="diagnostic" and self.result.get("solves",[]) and self.result["solves"][-1].get("converged"))
        return {"cad":{"state":"ready" if geo else "missing"},"mesh":{"state":"ready" if mesh_ok else "stale" if any_mesh else "pending" if source_ok else "missing","source":source_ok},"flow":{"state":"ready" if flow_ok and converged else "warning" if flow_ok else "saved" if current_runs else "stale" if any_result else "pending" if phys and source_ok else "missing","configured":phys and source_ok},"post":{"state":"ready" if result_ok and converged else "warning" if flow_ok else "saved" if current_runs else "stale" if any_result else "missing"}}
    def history(self):
        result=[]
        for path in sorted((self.project.folder/"runs").glob("*/arus-run.json"),key=lambda q:q.stat().st_mtime,reverse=True):
            try:
                d=json.loads(path.read_text());d["id"]=path.parent.name;result.append(d)
            except (OSError,ValueError):continue
        return result[:100]
    def restore_latest(self):
        if self.cad_ref is not None and not self.cad_meta()['mesh_ready']:return
        for d in sorted(self.history(),key=lambda r:r.get("kind")!="flow"):
            if d.get("case_hash")!=self.case_digest() or (d.get("mesh_hash") is not None and d.get("mesh_hash")!=self.mesh_digest()) or d.get("status") not in ("done","diagnostic") or d.get("kind") not in ("flow","mesh"):continue
            try:self.restore(d["id"]);break
            except (OSError,ValueError):continue
    def restore(self,run_id):
        self.guard_idle();out=self.project.folder/"runs"/safe_name(run_id);d=json.loads((out/"arus-run.json").read_text())
        if d.get("case_hash")!=self.case_digest() or (d.get("mesh_hash") is not None and d.get("mesh_hash")!=self.mesh_digest()) or d.get("status") not in ("done","diagnostic"):raise ValueError("Run belongs to a different case revision or did not finish")
        self.post=None;self._post_key=None;self.grid=None;self.grid_path=None;self.result=None;self.quality_report={};self.logs.clear();self.out=out;self.check_estimate=d.get("estimate_mb")
        if d.get("kind")=="flow":
            self.result=read_summary(out);p=out/"fields.vtkhdf"
            if not p.is_file():
                cand=sorted(out.glob("fields_*.vtkhdf"));p=cand[-1] if cand else p
        elif d.get("kind")=="mesh":
            p=out/"mesh.vtkhdf";self.quality_report=json.loads((out/"mesh_report.json").read_text())
        else:raise ValueError("No result dataset in this run")
        if p.is_file():
            try:self.grid=load_data(p);self.grid_path=p
            except Exception as e:self.logs.append("Viewer limitation: "+str(e))
        self.phase=d["status"];self.logs.append("Restored run: "+run_id)
        if self.phase=="diagnostic":self.logs.append("DIAGNOSTIC ONLY: native solver checks failed; not an accepted solution.")
    def read_cad_selection(self):
        self.cad_ref=None
        p=self.project.folder/"cad-selection.json"
        if p.is_file():
            try:
                q=(self.project.folder/json.loads(p.read_text())["folder"]).resolve()
                if q.is_relative_to(self.project.folder.resolve()) and (q/"cad-meta.json").is_file():self.cad_ref=q
            except (OSError,ValueError,KeyError):pass
    def cad_meta(self):
        if self.cad_ref is None:return None
        d=json.loads((self.cad_ref/"cad-meta.json").read_text(encoding="utf-8"))
        if not d.get("edges") and (self.cad_ref/"edge-info.json").is_file():
            try:d.update(json.loads((self.cad_ref/"edge-info.json").read_text(encoding="utf-8")))
            except (OSError,ValueError):pass
        d["mesh_ready"]=self.project.case.parent==self.cad_ref and (self.cad_ref/"fluid.msh").is_file()
        if d.get("meshable"):
            draft=self.project.folder/"face-mapping.json"
            try:
                dd=json.loads(draft.read_text(encoding="utf-8"))
                if dd.get("geometry_hash")==d["geometry_hash"]:
                    d["draft_assignments"]=dd["assignments"];d["draft_confirmed"]=dd["fluid_confirmed"]
                    if dd["assignments"]!=d.get("assignments"):d["mesh_ready"]=False
            except (OSError,ValueError,KeyError):pass
        return d
    def save_face_map(self,d):
        self.guard_idle();m=self.cad_meta()
        if not m or not m.get("meshable"):raise ValueError("Import a meshing-capable STEP solid first")
        assign=d.get("assignments",{})
        if set(assign)!=set(str(f["id"]) for f in m["faces"]) or set(assign.values())-{"wall","inlet","outlet","symmetry"}:raise ValueError("Assign every face")
        if not d.get("fluid_confirmed") or not {"inlet","outlet"}.issubset(set(assign.values())):raise ValueError("Confirm fluid volume and select inlet/outlet")
        atomic_write(self.project.folder/"face-mapping.json",json.dumps({"geometry_hash":m["geometry_hash"],"assignments":assign,"fluid_confirmed":True},sort_keys=True))
        if assign!=m.get("assignments"):self.clear()

    def cad_download(self,name):
        if self.cad_ref is None or name not in ("fluid.step","fluid.stl","wall.step","wall.stl","fluid.msh","case.toml","cad-meta.json"):
            raise ValueError("Unknown CAD file")
        p=self.cad_ref/name
        if not p.is_file():raise ValueError("File has not been generated")
        return p.read_bytes()
    def cad_edges(self):
        self.guard_idle()
        if not self.cad_ref or not (self.cad_ref/"fluid.step").is_file():raise ValueError("Create or import a valid STEP solid first")
        m=self.cad_meta()
        if m.get("edges"):return m["edges"]
        if not self.cad_status:raise ValueError("CAD worker unavailable")
        cfg=self.cad_ref/"edge-input.json";atomic_write(cfg,"{}")
        r=subprocess.run(worker_args("edges",self.cad_ref,cfg),capture_output=True,text=True,timeout=45)
        if r.returncode:raise ValueError("Could not inspect CAD edges")
        return self.cad_meta().get("edges",[])
    def cad_workplanes(self):
        self.guard_idle()
        m=self.cad_meta()
        if not self.cad_status or not m or not m.get("cad_valid") or not (self.cad_ref/"fluid.step").is_file():
            raise ValueError("Create or import a valid single STEP solid first")
        p=self.cad_ref/"fluid.step";digest=hashlib.sha256(p.read_bytes()).hexdigest()
        cache=self.cad_ref/"workplanes.json"
        if cache.is_file():
            try:
                d=json.loads(cache.read_text(encoding="utf-8"))
                if d.get("face_hash")==digest:return d
            except (OSError,ValueError):pass
        cfg=self.cad_ref/"workplane-input.json";atomic_write(cfg,"{}")
        r=subprocess.run(worker_args("workplanes",self.cad_ref,cfg),capture_output=True,text=True,timeout=45)
        if r.returncode:raise ValueError("Could not inspect planar faces: "+r.stderr[-700:])
        return json.loads(cache.read_text(encoding="utf-8"))
    def face_drafts(self,d):
        with self.lock:
            self.guard_idle()
            return face_draft_action(self,d)
    def cad_history(self):
        root=self.project.folder/"geometry";rows=[]
        for p in sorted(root.glob("*/cad-meta.json"),key=lambda q:q.stat().st_mtime,reverse=True)[:80]:
            try:
                m=json.loads(p.read_text(encoding="utf-8"));rows.append({"id":str(p.parent.relative_to(self.project.folder)).replace(os.sep,"/"),"name":m.get("operation") or m.get("parameters",{}).get("shape","CAD"),"volume_m3":m.get("volume_m3"),"active":p.parent==self.cad_ref,"has_mesh":(p.parent/"fluid.msh").is_file(),"valid":bool(m.get("cad_valid"))})
            except (OSError,ValueError):pass
        return rows
    def select_cad_revision(self,revision):
        self.guard_idle();root=(self.project.folder/"geometry").resolve();p=(self.project.folder/revision).resolve()
        if not p.is_relative_to(root) or p.parent!=root or not (p/"cad-meta.json").is_file():raise ValueError("Unknown CAD revision")
        self.cad_ref=p;atomic_write(self.project.folder/"cad-selection.json",json.dumps({"folder":str(p.relative_to(self.project.folder))}))
        meta=json.loads((p/"cad-meta.json").read_text(encoding="utf-8"))
        if meta.get("meshable") and meta.get("assignments") and (p/"fluid.msh").is_file():
            atomic_write(self.project.folder/"face-mapping.json",json.dumps({"geometry_hash":meta["geometry_hash"],"assignments":meta["assignments"],"fluid_confirmed":True},sort_keys=True))
        if (p/"case.toml").is_file() and (p/"fluid.msh").is_file():
            candidates=sorted(p.glob("*-edited-*.toml"),key=lambda q:q.stat().st_mtime,reverse=True)+[p/"case.toml"]
            for c in candidates:
                try:validate_case(c,self.project.folder);self.project.case=c;self.project.persist();break
                except Exception:pass
        self.clear();self.restore_latest()
    def cad_start(self,kind,data):
        with self.lock:
            self.guard_idle();preserve_case=None
            if kind not in ("build","mesh","feature","replay"):raise ValueError("Unknown CAD action")
            if not self.cad_status:raise ValueError("Optional CadQuery/Gmsh worker unavailable. Install optional dependencies or set ARUS_CAD_PYTHON.")
            if kind=="build":
                data=dimensions(data)
                folder=self.project.folder/"geometry"/("cad-"+uuid.uuid4().hex[:8]);folder.mkdir(parents=True,exist_ok=False)
            elif kind=="feature":
                op=data.get("operation")
                if op not in ("hole","hole_pattern","cut","union","fillet","chamfer","revolve","face_extrude"):raise ValueError("Unsupported CAD feature")
                if op=="face_extrude":
                    planes=self.cad_workplanes();i=data.get("face_id")
                    if data.get("face_hash")!=planes["face_hash"]:raise ValueError("Stale face reference; reselect face on current STEP revision")
                    if type(i) is not int or not 1<=i<=len(planes["faces"]) or not planes["faces"][i-1]["planar"]:raise ValueError("Select a planar face")
                folder=self.project.folder/"geometry"/("feature-"+uuid.uuid4().hex[:8]);folder.mkdir(parents=True,exist_ok=False)
                if op!="revolve":
                    if self.cad_ref is None or not (self.cad_ref/"fluid.step").is_file() or not self.cad_meta().get("cad_valid"):raise ValueError("Create a valid STEP solid first")
                    if op in ("fillet","chamfer"):self.cad_edges()
                    shutil.copy2(self.cad_ref/"fluid.step",folder/"source.step");atomic_write(folder/"source-cad.json",json.dumps(self.cad_meta(),indent=2))
            elif kind=="replay":
                history=(self.cad_meta() or {}).get("parametric_history")
                if not history or not history.get("replayable") or len(history.get("steps",[]))>16:raise ValueError("Current model has no safe editable parametric history")
                if not isinstance(data.get("steps"),list) or [x.get("operation") for x in data["steps"]]!=[x.get("operation") for x in history["steps"]]:raise ValueError("Rebuild must preserve feature order and operation types")
                if not isinstance(data.get("base"),dict) or data["base"].get("shape")!=history["base"].get("shape"):raise ValueError("Rebuild must preserve base shape type")
                folder=self.project.folder/"geometry"/("rebuild-"+uuid.uuid4().hex[:8]);folder.mkdir(parents=True,exist_ok=False)
            else:
                if self.cad_ref is None:raise ValueError("Build CAD first")
                m=self.cad_meta()
                mesh_box_config(data,m)
                if m.get("preview_only") and not m.get("meshable"):raise ValueError("Imported surface needs a valid closed fluid solid and explicit boundary assignment before meshing.")
                if m.get("meshable"):
                    if not data.get("fluid_confirmed"):raise ValueError("Confirm solid is the fluid domain")
                    if set(data.get("assignments",{}))!=set(str(f["id"]) for f in m["faces"]):raise ValueError("Assign every imported face")
                if not self.exe:raise ValueError("Select FoehnCraft before mesh generation")
                # Remeshing the same fluid solid and unchanged groups must retain configured physics.
                if m.get("mesh_ready") and (not m.get("meshable") or data.get("assignments")==m.get("assignments")):
                    old_case=Case(self.project.case);raw=old_case.doc.unwrap()
                    if raw.get("mesh",{}).get("file")=="fluid.msh":
                        def has_dependencies(obj,skip_mesh=False):
                            if isinstance(obj,dict):
                                return any((k in ("file","table","path","include","restart","directory") and isinstance(v,(str,list))) or has_dependencies(v) for k,v in obj.items() if not (skip_mesh and k=="mesh"))
                            return isinstance(obj,list) and any(has_dependencies(v) for v in obj)
                        if has_dependencies(raw,True):raise ValueError("Remesh of a case with external dependencies needs explicit TOML migration; original case preserved")
                        preserve_case=self.project.case.read_text(encoding="utf-8-sig")
                # clone CAD to a new immutable revision; do not overwrite a successful mesh or case.
                folder=self.cad_ref.parent/("mesh-"+uuid.uuid4().hex[:8]);folder.mkdir(exist_ok=False)
                for name in ("fluid.step","fluid.stl","wall.step","wall.stl","cad-meta.json","face-preview.json","edge-info.json"):
                    old=self.cad_ref/name
                    if old.is_file():shutil.copy2(old,folder/name)
            config=folder/"cad-input.json" if kind in ("build","feature","replay") else folder/"mesh-input.json"
            atomic_write(config,json.dumps(data,indent=2))
            self.phase="running";self.cancel=False;self.logs.clear();self.check_estimate=None
            def invoke(cmd,cwd):
                with self.lock:
                    if self.cancel:raise RuntimeError("Cancelled")
                    self.logs.append("> "+subprocess.list2cmdline(cmd))
                    kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                    proc=subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw);self.process=proc
                with proc.stdout:
                    for line in proc.stdout:
                        with self.lock:self.logs.append(line.rstrip())
                code=proc.wait()
                if code or self.cancel:raise RuntimeError(f"CAD/mesh operation stopped or failed (exit {code})")
            def work():
                try:
                    invoke(worker_args(kind,folder,config),folder)
                    if kind in ("build","feature","replay"):
                        data=json.loads((folder/"cad-meta.json").read_text())
                        if not data.get("cad_valid"):raise ValueError("CAD validation failed")
                        with self.lock:
                            self.grid=None;self.grid_path=None;self.result=None;self.out=None;self.quality_report={}
                            self.cad_ref=folder;atomic_write(self.project.folder/"cad-selection.json",json.dumps({"folder":str(folder.relative_to(self.project.folder))}))
                            self.phase="done"
                    else:
                        m=json.loads((folder/"cad-meta.json").read_text(encoding="utf-8"))
                        if preserve_case is not None:
                            case=folder/"case.toml";atomic_write(case,preserve_case)
                        elif m.get("meshable"):
                            case=folder/"case.toml";atomic_write(case,'case_format = "0.6"\n[mesh]\nfile = "fluid.msh"\nformat = "gmsh"\n')
                        else:case=cad_case(folder)
                        validate_case(case,self.project.folder)
                        out=self.project.run_folder("mesh")
                        invoke([str(self.exe),"mesh",str(folder/"fluid.msh"),"--out",str(out),"--vtu"],folder)
                        g=load_data(out/"mesh.vtkhdf");q=json.loads((out/"mesh_report.json").read_text())
                        with self.lock:
                            self.project.case=case;self.project.persist();self.cad_ref=folder
                            if m.get("meshable"):atomic_write(self.project.folder/"face-mapping.json",json.dumps({"geometry_hash":m["geometry_hash"],"assignments":m["assignments"],"fluid_confirmed":True},sort_keys=True))
                            atomic_write(self.project.folder/"cad-selection.json",json.dumps({"folder":str(folder.relative_to(self.project.folder))}))
                            self.grid=g;self.grid_path=out/"mesh.vtkhdf";self.out=out;self.result=None;self.quality_report=q
                            atomic_write(out/"arus-run.json",json.dumps({"kind":"mesh","case":case.name,"case_hash":self.case_digest(),"mesh_hash":self.mesh_digest(),"status":"done","estimate_mb":None}))
                            self.phase="done"
                except Exception as e:
                    with self.lock:self.logs.append("ERROR: "+str(e));self.phase="cancelled" if self.cancel else "error"
                finally:self.process=None
            threading.Thread(target=work,daemon=True).start()
    def guard_idle(self):
        if self.phase=="running" or self.study_task is not None:raise ValueError("Wait for or stop the current run/study")
    def clear(self):
        self._inspection_cache=None;self.post=None;self._post_key=None;self.grid=None;self.grid_path=None;self.result=None;self.out=None;self.quality_report={};self.logs.clear();self.check_estimate=None;self.phase="idle"
    def project_list(self):
        return [{"id":p.parent.name,"name":json.loads(p.read_text()).get("name",p.parent.name)} for p in self.root.glob("*/project.arus.json") if p.is_file()]
    def change_project(self,d):
        with self.lock:
            self.guard_idle()
            action=d["action"]
            if action=="duplicate":
                if self.cad_ref is not None and not self.cad_meta().get("mesh_ready"):raise ValueError("Prepare the CAD mesh before duplicating this case")
                old=self.project;label=str(d.get("name") or old.label+" — Copy").strip()[:100]
                bundle=export_bundle(old.case)
                self.change_project({"action":"import","files":[{"name":"copy.zip","data":base64.b64encode(bundle).decode()}]})
                self.project.label=label;self.project.language=old.language;self.project.quality=old.quality;self.project.persist()
                return
            if action=="open":
                key=safe_name(d["id"]);self.project=Project.open(self.root/key/"project.arus.json")
            elif action=="new":
                key="project-"+uuid.uuid4().hex[:10];template=d.get("template","channel")
                if template not in ("channel","cavity","blank","elbow","heated-channel","heated-transient","poiseuille-verification","scalar-channel","species-channel","buoyant-cavity","vof-dam-break","cht-conduction","cht-channel","plate-exchanger","porous-channel","mrf-couette","two-fluid-column"):raise ValueError("Unknown template")
                if template=="elbow":
                    folder=self.root/key;cad=folder/"geometry"/"elbow-example"
                    shutil.copytree(ROOT/"examples/elbow",cad)
                    self.project=Project(folder,str(d.get("name","Elbow 90")),cad/"case.toml");self.project.persist()
                    atomic_write(folder/"cad-selection.json",json.dumps({"folder":"geometry/elbow-example"}))
                else:self.project=Project.create(self.root/key,str(d.get("name","New project")),ROOT/"examples"/(template+".toml") if template!="blank" else None)
            elif action=="import_multizone":
                if not self.cad_status or not self.exe:raise ValueError("Multi-zone STEP requires optional CAD/Gmsh and a selected native solver")
                files=d.get("files",[])
                if len(files)!=1 or Path(safe_name(files[0]["name"])).suffix.lower() not in (".step",".stp"):raise ValueError("Select exactly one multi-solid STEP")
                folder=self.root/("project-"+uuid.uuid4().hex[:10]);folder.mkdir()
                src=folder/"multizone-source.step";src.write_bytes(base64.b64decode(files[0]["data"],validate=True))
                if src.stat().st_size>17_500_000:raise ValueError("STEP exceeds import size limit")
                cfg={"size_mm":d["size_mm"],"budget":d["budget"],"algorithm":d["algorithm"]}
                atomic_write(folder/"multi-input.json",json.dumps(cfg))
                proc=subprocess.run([str(cad_python()),str(ROOT/"arus/multizone_worker.py"),str(folder)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
                if proc.returncode:raise ValueError("Multi-zone STEP: "+proc.stderr[-900:])
                meta=json.loads((folder/"multizone-meta.json").read_text(encoding="utf-8"))
                case=folder/"case.toml";atomic_write(case,'case_format = "0.6"\n[mesh]\nfile = "multizone.msh"\nformat = "gmsh"\n')
                check=folder/"build"/"multizone-check";check.mkdir(parents=True)
                p=subprocess.run([str(self.exe),"mesh",str(case),"--out",str(check),"--json","--quiet"],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=90)
                if p.returncode:raise ValueError("Native mesh validation failed: "+p.stdout[-500:])
                q=json.loads((check/"mesh_report.json").read_text(encoding="utf-8"))["quality"]
                native={z["name"]:z["cells"] for z in native_zones(check/"mesh.vtkhdf")}
                if native!={z["name"]:z["cells"] for z in meta["zones"]} or q["cells"]!=meta["cells"] or q["negative_volumes"] or q["inverted_faces"] or set(b[0] for b in q["boundaries"])!={b["name"] for b in meta["boundaries"]}:raise ValueError("Native zones/boundaries or mesh quality do not match the CAD mesh")
                if abs(q["total_volume"]/meta["volume_m3"]-1)>.1:raise ValueError("Native volume differs from STEP by more than 10%; refine before import")
                meta["native_volume_m3"]=q["total_volume"];meta["native_verified"]=True
                atomic_write(folder/"multizone-meta.json",json.dumps(meta,indent=2))
                self.project=Project.import_case(case,folder);self.project.label=Path(files[0]["name"]).stem;self.project.persist()
            elif action=="import":
                key="project-"+uuid.uuid4().hex[:10];folder=self.root/key;folder.mkdir()
                chosen=None;files=d.get("files",[])
                if not 1<=len(files)<=20:raise ValueError("Choose 1–20 case or mesh files")
                if len(files)==1 and files[0]["name"].lower().endswith(".zip"):
                    chosen=imported_zip(base64.b64decode(files[0]["data"],validate=True),folder)
                    validate_case(chosen,folder);migrate_elbow_bundle(chosen);self.project=Project.import_case(chosen,folder);self.project.persist()
                    meta_path=chosen.parent/"cad-meta.json"
                    if meta_path.is_file() and (chosen.parent/"fluid.step").is_file() and (chosen.parent/"fluid.stl").is_file() and (chosen.parent/"fluid.msh").is_file():
                        m=json.loads(meta_path.read_text(encoding="utf-8"));
                        if not m.get("meshable"):dimensions(m["parameters"])
                        if m.get("cad_valid"):atomic_write(folder/"cad-selection.json",json.dumps({"folder":str(chosen.parent.relative_to(folder))}))
                    atomic_write(self.root/"last-project.json",json.dumps({"id":self.project.folder.name}));self.clear();self.read_cad_selection();return
                allowed={".toml",".msh",".su2",".cgns",".vtu",".vtkhdf",".vtk",".stl",".step",".stp",".csv"}
                seen=set()
                for spec in files:
                    name=safe_name(spec["name"])
                    if name.lower() in seen:raise ValueError("Duplicate filename")
                    seen.add(name.lower())
                    p=folder/name
                    if p.suffix.lower() not in allowed:raise ValueError("Unsupported file extension")
                    data=base64.b64decode(spec["data"],validate=True);p.write_bytes(data)
                    if p.suffix.lower()==".toml" and chosen is None:chosen=p
                if chosen is None and len(files)==1:
                    ext=p.suffix.lower()
                    if ext in (".msh",".su2",".cgns",".vtu",".vtkhdf",".vtk"):
                        # No invented boundary conditions; mesh inspection only.
                        fmt={".msh":"gmsh",".su2":"su2",".cgns":"cgns",".vtu":"vtu",".vtkhdf":"vtkhdf",".vtk":"vtk"}[ext]
                        chosen=folder/"case.toml"
                        atomic_write(chosen,"case_format = \"0.6\"\n[mesh]\nfile = "+json.dumps(p.name)+"\nformat = "+json.dumps(fmt)+"\n")
                    elif ext in (".stl",".step",".stp"):
                        geo=folder/"geometry"/"imported";geo.mkdir(parents=True)
                        if ext==".stl":import_surface(p,geo,d.get("units","mm"))
                        else:
                            if not self.cad_status:raise ValueError("STEP requires optional CadQuery/Gmsh. STL or mesh can be previewed without CAD worker.")
                            shutil.copy2(p,geo/"source.step");shutil.copy2(p,geo/"fluid.step")
                            cfg=geo/"cad-input.json";atomic_write(cfg,"{}")
                            r=subprocess.run(worker_args("import-step",geo,cfg),capture_output=True,text=True,timeout=45)
                            if r.returncode:raise ValueError("STEP could not be imported: "+r.stderr[-600:])
                            surface_preview(geo)
                        self.project=Project.create(folder,p.stem)
                        atomic_write(folder/"cad-selection.json",json.dumps({"folder":"geometry/imported"}))
                        atomic_write(self.root/"last-project.json",json.dumps({"id":self.project.folder.name}));self.clear();self.read_cad_selection();return
                if chosen is None:raise ValueError("Pilih ZIP kasus atau TOML + mesh, atau satu model/mesh untuk pratinjau / Choose a case ZIP, TOML + mesh, or a single model/mesh for preview.")
                validate_case(chosen,folder)
                self.project=Project.import_case(chosen,folder);self.project.persist()
            else:raise ValueError("Unknown project action")
            atomic_write(self.root/"last-project.json",json.dumps({"id":self.project.folder.name}));self.clear();self.read_cad_selection();self.restore_latest()
    def set_exe(self,path):
        p=Path(path).expanduser().resolve()
        if not p.is_file() or p.name.lower() not in ("foehn","foehn.exe"):raise ValueError("Select a genuine FoehnCraft binary named foehn or foehn.exe")
        self.guard_idle()
        # User explicitly selects executable via local path; no downloads or shell.
        r=subprocess.run([str(p),"info"],capture_output=True,text=True,timeout=10)
        if r.returncode or "Foehncraft" not in r.stdout:raise ValueError("Could not identify FoehnCraft")
        self.exe=p;return r.stdout
    def edit(self,d):
        with self.lock:
            self.guard_idle();c=Case(self.project.case);action=d["action"]
            if action=="dimensions":
                if c.value("mesh","generate",default=None) is None:raise ValueError("Geometry imported: edit with CAD and remesh")
                if c.value("mesh","generate","zones",default=None):raise ValueError("Zone-aware geometry requires TOML or a new mesh; existing zones are preserved")
                if c.value("mesh","generate","dimension",default=3)!=3:raise ValueError("This dimension editor is for 3D generated boxes")
                L=[float(x) for x in d["lengths"]];N=[int(x) for x in d["cells"]];block_case(L,N) # validates
                c.set(("mesh","generate","upper"),L);c.set(("mesh","generate","cells"),N)
            elif action=="mesh_config":
                mesh_config(c,d)
            elif action=="configure_mesh":
                if c.value("fluid",default=None) or c.value("boundary",default=None):raise ValueError("Use existing case editor for an already configured case")
                names=[str(b[0]) for b in self.quality_report.get("quality",{}).get("boundaries",[])]
                if not names:raise ValueError("Preview the mesh first to discover the real boundary groups")
                rows=d.get("boundaries",{})
                if set(rows)!=set(names):raise ValueError("Assign every boundary group")
                density=float(d["density"]);viscosity=float(d["viscosity"])
                if not all(math.isfinite(x) and x>0 for x in (density,viscosity)):raise ValueError("Positive finite fluid properties required")
                c.doc["fluid"]={"density":density,"viscosity":viscosity}
                table={}
                for name,row in rows.items():
                    typ=row["type"]
                    if typ not in ("wall","symmetry","velocity-inlet","static-pressure-outlet"):raise ValueError("Select a type for every boundary")
                    item={"type":typ}
                    if typ in ("velocity-inlet","static-pressure-outlet"):
                        val=float(row["value"])
                        if not math.isfinite(val):raise ValueError("Finite boundary value required")
                        item["normal_velocity" if typ=="velocity-inlet" else "pressure"]=val
                    table[name]=item
                c.doc["boundary"]=table
                c.doc["solver"]={"algorithm":"simple","tolerance":1e-5,"max_iterations":1000,"momentum":{"scheme":"upwind","relaxation":0.6},"pressure":{"relaxation":0.3}}
            elif action in ("two_fluid_set","two_fluid_remove"):
                apply_dispersed(c,d)
            elif action in ("mrf_set","mrf_remove"):
                apply_mrf(c,d,self.zone_catalog())
            elif action in ("porous_set","porous_remove"):
                apply_porous(c,d,self.zone_catalog())
            elif action in ("cht_zone","cht_set","cht_remove"):
                apply_cht(c,d,self.zone_catalog())
            elif action in ("material","energy","boundary_type","thermal_boundary","numerics","time","scalar_set","scalar_remove","scalar_boundary","species_set","species_remove","buoyancy","transport_numerics","vof_set","vof_remove"):
                apply_config(c,d,self.exe)
            elif action=="physics":
                if "density" in d:
                    density=float(d["density"]);viscosity=float(d["viscosity"])
                    if not all(math.isfinite(x) and x>0 for x in (density,viscosity)):raise ValueError("Positive finite fluid properties required")
                    c.set(("fluid","density"),density);c.set(("fluid","viscosity"),viscosity)
                if d.get("boundary"):
                    name=d["boundary"];old=c.value("boundary",name,default={});updates={}
                    for k,v in d.get("values",{}).items():
                        if k not in old or k=="type":raise ValueError("Unsupported edited boundary property")
                        updates[k]=parse_typed(str(v),old[k])
                    c.configure_boundary(name,updates)
            elif action=="solve":
                it=int(d["iterations"]);tol=float(d["tolerance"])
                if not 1<=it<=1000000 or not math.isfinite(tol) or not 0<tol<1:raise ValueError("Invalid iterations or tolerance")
                c.set(("solver","max_iterations"),it);c.set(("solver","tolerance"),tol)
            elif action=="toml":
                c.doc=tomlkit.parse(str(d["text"]))
            else:raise ValueError("Unknown edit")
            old=self.project.case;rev=c.save_copy();validate_case(rev,self.project.folder)
            self.project.case=rev;self.project.persist();self.clear()
            self.logs.append("Case revision saved: "+rev.name)
            return rev.name
    def post_series(self):
        if self.grid is None or self.out is None or not self.result or self.phase not in ("done","diagnostic") or not self.result.get("solves") or not self.result["solves"][-1].get("transient"):
            self.post=None;self._post_key=None;return None
        key=(self.out,self.grid_path)
        if self._post_key!=key:
            try:self.post=PostSeries(self.out,self.grid,self.grid_path)
            except (OSError,ValueError,KeyError,TypeError) as e:
                self.post=None;self.logs.append("Time series unavailable: "+str(e))
            self._post_key=key
        return self.post
    def multizone_meta(self):
        f=self.project.case.parent/"multizone-meta.json"
        if not f.is_file():return None
        try:
            data=json.loads(f.read_text(encoding="utf-8"))
            mesh=self.project.case.parent/"multizone.msh"
            st=mesh.stat();key=(str(mesh.resolve()),st.st_size,st.st_mtime_ns);digest=self._mesh_cache.get(key)
            if digest is None:digest=sha_file(mesh);self._mesh_cache={key:digest}
            if data.get("mesh_sha256")!=digest:return None
            return data
        except (OSError,ValueError,KeyError):return None
    def zone_catalog(self):
        # Only current active mesh or a history preview with matching mesh digest.
        p=self.grid_path
        if p and p.is_file():return native_zones(p)
        source=self.inspection_source()
        return native_zones(source/"mesh.vtkhdf") if source else []
    def resolve_input(self,d):
        self.guard_idle()
        return resolve_case(self.exe,self.project.case,self.project.folder,d)
    def estimate_input(self,d):
        self.guard_idle()
        if self.cad_ref is not None and not self.cad_meta().get("mesh_ready"):
            raise ValueError("Generate and validate current CAD mesh before estimating resources")
        before=self.revision()
        r=estimate_case(self.exe,self.project.case,self.project.folder,d)
        if before!=self.revision():raise ValueError("Project changed during resource preview; refresh and retry")
        free=available_mb()
        r.update(revision_token=before,project_id=self.project.folder.name,server_available_ram_mib=free,
                 server_free_disk_bytes=shutil.disk_usage(self.project.folder).free)
        return r
    def native_result_page(self,d):
        self.guard_idle()
        before=self.revision()
        if self.phase not in ("done","diagnostic") or self.out is None or not self.result:
            raise ValueError("Solve or restore a completed flow run for the active case first")
        root=self.project.folder/"runs";run=self.out
        if root.is_symlink() or run.parent!=root or run.resolve()!=run or not run.is_dir():
            raise ValueError("Selected run is outside current project")
        manifest=run/"arus-run.json"
        if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size>65536:
            raise ValueError("Invalid selected run manifest")
        m=json.loads(manifest.read_text(encoding="utf-8"))
        if m.get("kind")!="flow" or m.get("status")!=self.phase or m.get("case_hash")!=self.case_digest() or m.get("mesh_hash")!=self.mesh_digest():
            raise ValueError("Run belongs to a different case or mesh revision; solve or restore the matching run")
        r=native_result_browse(self.exe,run,d)
        if before!=self.revision():raise ValueError("Project changed during result inspection")
        r.update(project_id=self.project.folder.name,run_id=run.name,revision_token=before,run_status=self.phase)
        return r
    def steam_properties(self,d):
        return steam_state(self.exe,d)
    def steam_table(self,d):
        return steam_saturation_table(self.exe,d)
    def solution_audit(self,detailed=True):
        if self.phase not in ("done","diagnostic"):return None
        return result_audit(self.result,detailed)
    def snapshot(self):
        with self.lock:
            c=Case(self.project.case);d=c.doc.unwrap()
            rr=residuals(self.out,2500) if self.out and self.out.exists() else []
            try:post=self.post_series();timeline=post.frames if post else []
            except (OSError,ValueError,KeyError):timeline=[]
            return {"revision_token":self.revision(),"sketch":self.sketch_draft(),"pipeline":self.pipeline(),"project":{"id":self.project.folder.name,"name":self.project.label,"case":self.project.case.name,"language":self.project.language,"quality":self.project.quality},"projects":self.project_list(),"cad_available":self.cad_status,"cad":self.cad_meta(),"history":self.history(),"case_hash":self.case_digest(),"case":d,"case_text":c.path.read_text(encoding="utf-8-sig"),"solver":str(self.exe) if self.exe else None,"phase":self.phase,"logs":list(self.logs)[-300:],"estimate_mb":self.check_estimate,"available_mb":available_mb(),"mesh":meta(self.grid) if self.grid is not None else None,"quality_report":self.quality_report,"inspection":self.inspection()[0],"summary":self.result,"solution_audit":self.solution_audit(False),"mesh_zones":self.zone_catalog(),"multizone_meta":self.multizone_meta(),"vof_summary":vof_summary(self.out) if self.out and self.phase=="done" and d.get("vof") else None,"exchanger_summary":exchanger_summary(d,self.result) if self.phase=="done" else None,"two_fluid_summary":two_fluid_summary(self.out) if self.out and self.phase=="done" and d.get("two_fluid") else None,"residuals":rr,"timeline":timeline,"study":self.study_snapshot(),"parameter_options":parameter_options(c),"files":self.out.name if self.out else None}
    def study_snapshot(self):
        root=self.project.folder/"studies"
        for p in sorted(root.glob("*/study.json"),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                m=json.loads(p.read_text(encoding="utf-8"))
                if m.get("case_hash")!=self.case_digest():continue
                if m["status"]=="running" and self.study_task!=p.parent:m["status"]="interrupted"
                if m.get("kind") in ("cad","mesh_candidates"):
                    if not self.cad_ref or m.get("source_mesh_hash")!=self.mesh_digest() or not (self.cad_ref/"fluid.step").is_file() or m.get("geometry_hash")!=sha_file(self.cad_ref/"fluid.step"):continue
                    m["result"]=json.loads((p.parent/"comparison.json").read_text(encoding="utf-8")) if m["status"]=="done" else None
                elif m.get("kind")=="parameter":
                    if m.get("source_mesh_hash")!=self.mesh_digest():continue
                    m["result"]=json.loads((p.parent/"comparison.json").read_text(encoding="utf-8")) if m["status"]=="done" else None
                else:m["result"]=read_study(p.parent,m) if m["status"]=="done" else None
                return m
            except (OSError,ValueError,KeyError):continue
        return None
    def start_study(self,d):
        self.guard_idle()
        if not self.exe:raise ValueError("Select FoehnCraft first")
        case=self.project.case;validate_case(case,self.project.folder)
        params=mesh_plan(Case(case),d.get("levels"),d.get("budget",180000))
        threads=d.get("threads",2)
        if type(threads) is not int or not 1<=threads<=max(1,os.cpu_count() or 2):raise ValueError("Invalid CPU threads")
        out=self.project.folder/"studies"/("mesh-"+uuid.uuid4().hex[:10]);out.mkdir(parents=True)
        m={"id":out.name,"case_hash":self.case_digest(),"status":"running","plan":params,"message":"Native FoehnCraft check","estimate_mb":None}
        self.study_task=out;self.study_cancel=False;atomic_write(out/"study.json",json.dumps(m))
        common=[str(self.exe),"flow",str(case),"--threads",str(threads),"--levels",",".join(map(str,params["levels"]))]
        def invoke(cmd,name):
            with self.lock:
                if self.study_cancel:raise RuntimeError("Cancelled")
                kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                self.study_process=subprocess.Popen(cmd,cwd=case.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw)
                proc=self.study_process
            with proc.stdout, (out/name).open("w",encoding="utf-8") as log:
                for line in proc.stdout:
                    log.write(line)
                code=proc.wait()
            if self.study_cancel:raise RuntimeError("Cancelled")
            if code:raise RuntimeError("Native solver exit "+str(code)+"; inspect study logs")
        def work():
            try:
                invoke(common+["--check"],"check.log")
                t=(out/"check.log").read_text(encoding="utf-8")
                estimate_match=re.search(r"estimate:\s+(\d+) cells \(levels \[([^]]+)\]\)",t)
                if not estimate_match or [int(n.strip()) for n in estimate_match[2].split(",")]!=params["cells"]:raise ValueError("Native check does not match the proposed refinement counts")
                est=ram_estimate(t);avail=available_mb()
                if est is None:raise ValueError("Native study memory estimate not available")
                if est is not None and avail and est>max(100,avail*.7):raise ValueError("Estimated memory exceeds safe headroom")
                disk=re.search(r"output about\s+([\d.]+)\s*(KB|MB|GB)",t,re.I)
                if disk:
                    need=float(disk[1])*{"KB":1/1024,"MB":1,"GB":1024}[disk[2].upper()]
                    if shutil.disk_usage(out).free/1024**2<max(50,need*2):raise ValueError("Insufficient storage for native results")
                m.update(estimate_mb=est,message="Native refinement sweep running");atomic_write(out/"study.json",json.dumps(m))
                invoke(common+["--out",str(out)],"solver.log")
                r=read_study(out,m)
                if not r or len(r["solves"])!=3:raise ValueError("Native result did not contain three solved grids")
                if [s["cells"] for s in r["solves"]]!=params["cells"]:raise ValueError("Actual grid sizes differ from planned counts")
                m.update(status="done",message="Native sweep completed; check convergence and GCI per quantity.")
            except Exception as e:m.update(status="cancelled" if self.study_cancel else "error",message=str(e))
            finally:
                with self.lock:atomic_write(out/"study.json",json.dumps(m));self.study_process=None;self.study_task=None
        threading.Thread(target=work,daemon=True).start()
    def start_parameter_study(self,d):
        self.guard_idle()
        if not self.exe:raise ValueError("Select FoehnCraft first")
        case=self.project.case;validate_case(case,self.project.folder)
        plan=parameter_plan(Case(case),d);threads=d.get("threads",2)
        if type(threads) is not int or not 1<=threads<=max(1,os.cpu_count() or 2):raise ValueError("Invalid CPU thread count")
        baseline_hash=self.case_digest();mesh_hash=self.mesh_digest()
        out=self.project.folder/"studies"/("parameter-"+uuid.uuid4().hex[:10]);out.mkdir(parents=True)
        m={"id":out.name,"kind":"parameter","case_hash":baseline_hash,"source_mesh_hash":mesh_hash,"status":"running","plan":plan,"message":"Preparing native parameter study","estimate_mb":None,"completed":[]}
        atomic_write(out/"original-case.toml",case.read_text(encoding="utf-8-sig"))
        (out/"source-case.zip").write_bytes(export_bundle(case))
        self.study_task=out;self.study_cancel=False;atomic_write(out/"study.json",json.dumps(m))
        def publish(**updates):
            m.update(updates);atomic_write(out/"study.json",json.dumps(m))
        def invoke(cmd,log):
            with self.lock:
                if self.study_cancel:raise RuntimeError("Cancelled")
                kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                proc=subprocess.Popen(cmd,cwd=case.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw);self.study_process=proc
            with proc.stdout,log.open("w",encoding="utf-8") as f:
                for line in proc.stdout:f.write(line)
                code=proc.wait()
            if self.study_cancel:raise RuntimeError("Cancelled")
            return code
        def work():
            rows=[]
            try:
                for i,value in enumerate(plan["values"],1):
                    if self.case_digest()!=baseline_hash or self.mesh_digest()!=mesh_hash:raise ValueError("Active input or mesh changed; study not comparable")
                    stage=out/f"point-{i}";stage.mkdir();override=f"{plan['parameter']}={value:.17g}"
                    cmd=[str(self.exe),"flow",str(case),"--threads",str(threads),"--set",override]
                    publish(message=f"Point {i}/{len(plan['values'])}: native precheck")
                    if invoke(cmd+["--check"],stage/"check.log"):raise ValueError("Native precheck failed; inspect point check log")
                    text=(stage/"check.log").read_text(encoding="utf-8");mem=ram_estimate(text);avail=available_mb()
                    if mem is None or (avail and mem>avail*.7):raise ValueError("Native memory estimate unavailable or above 70% of free RAM")
                    if shutil.disk_usage(stage).free<100*1024**2:raise ValueError("Insufficient free disk")
                    publish(message=f"Point {i}/{len(plan['values'])}: solving {override}",estimate_mb=mem)
                    tic=time.perf_counter();code=invoke(cmd+["--out",str(stage),"--no-vtkhdf"],stage/"solve.log");secs=time.perf_counter()-tic
                    result=read_summary(stage)
                    if not result.get("solves"):raise ValueError("Native result missing; inspect point solve log")
                    row=parameter_row(result,value,secs,mem);rows.append(row)
                    publish(completed=rows)
                    if code or not row["converged"]:raise ValueError("Native point did not converge; partial results retained, not a valid comparison")
                    if len(rows)>1 and row["mesh_hash"]!=rows[0]["mesh_hash"]:raise ValueError("Mesh changed between parameter points")
                atomic_write(out/"comparison.json",json.dumps({"rows":rows,"parameter":plan,"same_mesh":True},indent=2,allow_nan=False))
                publish(status="done",message="All native parameter points converged; same mesh")
            except Exception as e:publish(status="cancelled" if self.study_cancel else "error",message=str(e))
            finally:
                with self.lock:self.study_process=None;self.study_task=None
        threading.Thread(target=work,daemon=True).start()
    def start_cad_study(self,d):
        self.guard_idle()
        if not self.exe or not self.cad_status:raise ValueError("Confirm native solver and optional CAD worker are installed")
        case=self.project.case;validate_case(case,self.project.folder)
        c=Case(case);meta=self.cad_meta();params=cad_plan(c,meta,d)
        threads=d.get("threads",2)
        if type(threads) is not int or not 1<=threads<=max(1,os.cpu_count() or 2):raise ValueError("Invalid CPU threads")
        geometry_hash=sha_file(self.cad_ref/"fluid.step")
        source_mesh_hash=self.mesh_digest()
        source_text=case.read_text(encoding="utf-8-sig");source=self.cad_ref
        out=self.project.folder/"studies"/("cad-"+uuid.uuid4().hex[:10]);out.mkdir(parents=True)
        m={"id":out.name,"kind":"cad","case_hash":self.case_digest(),"geometry_hash":geometry_hash,"source_mesh_hash":source_mesh_hash,"status":"running","plan":params,"message":"Preparing geometry study","estimate_mb":None,"completed":[]}
        atomic_write(out/"original-case.toml",source_text)
        shutil.copy2(source/"fluid.step",out/"fluid.step");shutil.copy2(source/"cad-meta.json",out/"cad-meta.json")
        self.study_task=out;self.study_cancel=False;atomic_write(out/"study.json",json.dumps(m))
        def publish(**updates):
            m.update(updates);atomic_write(out/"study.json",json.dumps(m))
        def invoke(cmd,cwd,logpath):
            with self.lock:
                if self.study_cancel:raise RuntimeError("Cancelled")
                kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                proc=subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw);self.study_process=proc
            with proc.stdout, logpath.open("w",encoding="utf-8") as log:
                for line in proc.stdout:log.write(line)
                code=proc.wait()
            if self.study_cancel:raise RuntimeError("Cancelled")
            if code:raise RuntimeError(f"Native stage failed (exit {code}); see {logpath.name} in study folder")
        def work():
            rows=[]
            try:
                for i,size in enumerate(params["sizes_mm"]):
                    if self.study_cancel:raise RuntimeError("Cancelled")
                    stage=out/("grid-"+str(i+1));stage.mkdir();(stage/"mesh").mkdir();(stage/"flow").mkdir()
                    shutil.copy2(out/"fluid.step",stage/"fluid.step");shutil.copy2(out/"cad-meta.json",stage/"cad-meta.json")
                    if sha_file(stage/"fluid.step")!=geometry_hash:raise ValueError("Geometry changed")
                    args={"mesh_size":size,"max_cells":params["budget"],"algorithm":params["algorithm"],"local_group":"none"}
                    if meta.get("meshable"):args.update(assignments=meta["assignments"],fluid_confirmed=True)
                    cfg=stage/"mesh-input.json";atomic_write(cfg,json.dumps(args))
                    publish(message=f"Grid {i+1}/3: CAD mesh {size:g} mm")
                    invoke(worker_args("mesh",stage,cfg),stage,stage/"cad.log")
                    native_meta=json.loads((stage/"cad-meta.json").read_text(encoding="utf-8"))
                    if native_meta["mesh_cells"]>params["budget"]:raise ValueError("Actual mesh exceeds cell budget")
                    casefile=stage/"case.toml";atomic_write(casefile,source_text);validate_case(casefile,self.project.folder)
                    if sha_file(casefile)!=sha_file(out/"original-case.toml"):raise ValueError("Physics changed between grids")
                    publish(message=f"Grid {i+1}/3: checking native mesh")
                    invoke([str(self.exe),"mesh",str(stage/"fluid.msh"),"--out",str(stage/"mesh"),"--vtu"],stage,stage/"mesh.log")
                    q=json.loads((stage/"mesh"/"mesh_report.json").read_text(encoding="utf-8"))["quality"]
                    if q["cells"]!=native_meta["mesh_cells"] or q["cells"]>params["budget"] or q["negative_volumes"] or q["inverted_faces"]:raise ValueError("Mesh validation failed")
                    if set(b[0] for b in q["boundaries"])!=set(c.doc["boundary"].keys()):raise ValueError("Native boundary groups do not match configured case exactly")
                    common=[str(self.exe),"flow",str(casefile),"--threads",str(threads)]
                    invoke(common+["--check"],stage,stage/"check.log")
                    t=(stage/"check.log").read_text(encoding="utf-8")
                    est=ram_estimate(t);avail=available_mb()
                    if est is None:raise ValueError("No native memory estimate")
                    if avail and est>max(100,avail*.7):raise ValueError("Native memory estimate exceeds safe headroom")
                    disk=re.search(r"output about\s+([\d.]+)\s*(KB|MB|GB)",t,re.I)
                    if disk:
                        need=float(disk[1])*{"KB":1/1024,"MB":1,"GB":1024}[disk[2].upper()]
                        if shutil.disk_usage(stage).free/1024**2<max(50,need*2):raise ValueError("Not enough free disk for study")
                    publish(message=f"Grid {i+1}/3: solving {q['cells']:,} cells",estimate_mb=est)
                    invoke(common+["--out",str(stage/"flow")],stage,stage/"solve.log")
                    row=mesh_row(stage,size,est,params["cad_volume_m3"]);rows.append(row)
                    publish(completed=[{k:r[k] for k in ("target_mm","cells","iterations","converged","mass_imbalance")} for r in rows])
                result=cad_compare(rows,params,geometry_hash);atomic_write(out/"comparison.json",json.dumps(result,indent=2,allow_nan=False))
                publish(status="done",message="Three independent CAD solves completed; inspect sensitivity and mesh quality.")
            except Exception as e:publish(status="cancelled" if self.study_cancel else "error",message=str(e))
            finally:
                with self.lock:self.study_process=None;self.study_task=None
        threading.Thread(target=work,daemon=True).start()

    def start_mesh_candidates(self,d):
        self.guard_idle()
        if not self.exe or not self.cad_status:raise ValueError("Native solver and CAD/Gmsh worker required")
        source=self.cad_ref;meta0=self.cad_meta();c=Case(self.project.case)
        params=candidate_plan(c,meta0,d.get("budget"))
        # Conservative storage guard for three serialized mesh+preview candidates, not a measured RAM guarantee.
        required_disk=max(100*1024**2,int(params["budget"])*3*1400+50*1024**2)
        if shutil.disk_usage(self.project.folder).free<required_disk:raise ValueError("Insufficient free disk for three comparison candidates; lower the budget")
        old_report,_=self.inspection()
        if not old_report:raise ValueError("Generate native mesh preview before comparing")
        baseline=quality_row(old_report["quality"],params["cad_volume_m3"])
        if baseline["cells"]!=meta0.get("mesh_cells") or baseline["negative_volumes"] or baseline["inverted_faces"] or baseline["min_volume"]<=0:
            raise ValueError("Active mesh is not a valid comparable native baseline")
        geometry_hash=sha_file(source/"fluid.step");mesh_hash=self.mesh_digest();casehash=self.case_digest()
        out=self.project.folder/"studies"/("candidates-"+uuid.uuid4().hex[:10]);out.mkdir(parents=True)
        m={"id":out.name,"kind":"mesh_candidates","case_hash":casehash,"source_mesh_hash":mesh_hash,"geometry_hash":geometry_hash,
           "status":"running","plan":params,"message":"Preparing candidate comparison","completed":[]}
        atomic_write(out/"original-case.toml",self.project.case.read_text(encoding="utf-8-sig"))
        shutil.copy2(source/"fluid.step",out/"fluid.step");shutil.copy2(source/"cad-meta.json",out/"cad-meta.json")
        atomic_write(out/"baseline.json",json.dumps(baseline,indent=2))
        self.study_task=out;self.study_cancel=False;atomic_write(out/"study.json",json.dumps(m))
        def publish(**changes):
            m.update(changes);atomic_write(out/"study.json",json.dumps(m,allow_nan=False))
        def invoke(cmd,cwd,path):
            with self.lock:
                if self.study_cancel:raise RuntimeError("Cancelled")
                kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                proc=subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw);self.study_process=proc
            with proc.stdout,path.open("w",encoding="utf-8") as f:
                for line in proc.stdout:f.write(line)
                code=proc.wait()
            if self.study_cancel:raise RuntimeError("Cancelled")
            if code:raise RuntimeError(f"Native stage failed ({code}): {path.name}")
        def work():
            rows=[]
            try:
                for i,entry in enumerate(params["candidates"],1):
                    cid=entry["id"];stage=out/cid;stage.mkdir();(stage/"mesh").mkdir()
                    row={"id":cid,"algorithm":entry["args"]["algorithm"],"optimizer":entry["args"]["optimizer"],"eligible":False}
                    try:
                        publish(message=f"Candidate {i}/3: {cid}")
                        if shutil.disk_usage(out).free<max(50*1024**2,params["budget"]*1400):raise ValueError("Insufficient free disk for next candidate")
                        shutil.copy2(out/"fluid.step",stage/"fluid.step");shutil.copy2(out/"cad-meta.json",stage/"cad-meta.json")
                        cfg=stage/"mesh-input.json";atomic_write(cfg,json.dumps(entry["args"],indent=2))
                        invoke(worker_args("mesh",stage,cfg),stage,stage/"cad.log")
                        invoke([str(self.exe),"mesh",str(stage/"fluid.msh"),"--out",str(stage/"mesh"),"--vtu"],stage,stage/"mesh.log")
                        n=json.loads((stage/"cad-meta.json").read_text(encoding="utf-8"))
                        q=json.loads((stage/"mesh/mesh_report.json").read_text(encoding="utf-8"))["quality"]
                        row.update(quality_row(q,params["cad_volume_m3"]))
                        if row["cells"]!=n["mesh_cells"] or row["cells"]>params["budget"] or sha_file(stage/"fluid.step")!=geometry_hash:
                            raise ValueError("Candidate identity or cell budget mismatch")
                        row["eligible"],row["reasons"],row["improved"]=eligibility(baseline,row)
                        row["file_sha256"]=sha_file(stage/"fluid.msh")
                        row["report_sha256"]=sha_file(stage/"mesh/mesh_report.json")
                        row["preview_sha256"]=sha_file(stage/"mesh/mesh.vtkhdf")
                        row["meta_sha256"]=sha_file(stage/"cad-meta.json")
                    except Exception as e:
                        if self.study_cancel:raise
                        row.update(eligible=False,reasons=[str(e)],error=True)
                    rows.append(row);publish(completed=rows)
                result={"baseline":baseline,"candidates":rows,"recommended":recommend(rows),"geometry_hash":geometry_hash,
                        "basis":"same STEP, target size and local controls; native mesh quality, not convergence or physical validation"}
                atomic_write(out/"comparison.json",json.dumps(result,indent=2,allow_nan=False))
                publish(status="done",message="Native candidates compared; active mesh and results unchanged")
            except Exception as e:publish(status="cancelled" if self.study_cancel else "error",message=str(e))
            finally:
                with self.lock:self.study_task=None;self.study_process=None
        threading.Thread(target=work,daemon=True).start()

    def apply_mesh_candidate(self,d):
        self.guard_idle();m=self.study_snapshot()
        if not m or m.get("kind")!="mesh_candidates" or m.get("status")!="done" or m["id"]!=d.get("study_id"):
            raise ValueError("No current completed mesh comparison; refresh candidates")
        result=m["result"];cid=d.get("candidate_id")
        if not cid or cid!=result.get("recommended"):raise ValueError("Only the recommended non-worse candidate can be applied")
        row=next((x for x in result["candidates"] if x["id"]==cid and x.get("eligible")),None)
        if not row:raise ValueError("Candidate is not eligible")
        source=self.cad_ref;current_case=self.project.case
        stage=self.project.folder/"studies"/safe_name(m["id"])/safe_name(cid)
        for name,key in (("fluid.msh","file_sha256"),("mesh/mesh_report.json","report_sha256"),("mesh/mesh.vtkhdf","preview_sha256"),("cad-meta.json","meta_sha256")):
            if sha_file(stage/name)!=row[key]:raise ValueError("Candidate artifact changed; compare again")
        if sha_file(stage/"fluid.step")!=m["geometry_hash"]:raise ValueError("Candidate geometry changed")
        current_plan=candidate_plan(Case(current_case),self.cad_meta(),m["plan"]["budget"])
        baseline=quality_row(self.inspection()[0]["quality"],current_plan["cad_volume_m3"])
        q=json.loads((stage/"mesh/mesh_report.json").read_text(encoding="utf-8"))
        if not eligibility(baseline,quality_row(q["quality"],current_plan["cad_volume_m3"]))[0]:raise ValueError("Candidate no longer passes the quality gate")
        g=load_data(stage/"mesh/mesh.vtkhdf")
        if g.GetNumberOfCells()!=row["cells"]:raise ValueError("Candidate preview cell count mismatch")
        folder=source.parent/("mesh-"+uuid.uuid4().hex[:8]);folder.mkdir()
        out=self.project.run_folder("mesh")
        # Install only already verified artifacts; do not regenerate, and preserve previous revision/results.
        for name in ("fluid.step","fluid.stl","wall.step","wall.stl","face-preview.json","edge-info.json"):
            if (source/name).is_file():shutil.copy2(source/name,folder/name)
        for name in ("fluid.msh","cad-meta.json","mesh-input.json"):shutil.copy2(stage/name,folder/name)
        case=folder/"case.toml";shutil.copy2(current_case,case);validate_case(case,self.project.folder)
        if sha_file(case)!=self.case_digest():raise ValueError("Candidate case changed")
        for name in ("mesh.vtkhdf","mesh_report.json"):shutil.copy2(stage/"mesh"/name,out/name)
        if sha_file(folder/"fluid.msh")!=row["file_sha256"]:raise ValueError("Candidate copy mismatch")
        self.project.case=case;self.cad_ref=folder
        try:
            atomic_write(out/"arus-run.json",json.dumps({"kind":"mesh","case":case.name,"case_hash":self.case_digest(),"mesh_hash":self.mesh_digest(),"status":"done","estimate_mb":None,"candidate_study":m["id"],"candidate_id":cid}))
            self.project.persist()
            atomic_write(self.project.folder/"cad-selection.json",json.dumps({"folder":str(folder.relative_to(self.project.folder))}))
        except Exception:
            self.project.case=current_case;self.cad_ref=source
            self.project.persist();atomic_write(self.project.folder/"cad-selection.json",json.dumps({"folder":str(source.relative_to(self.project.folder))}))
            raise
        # Face map is identical (same STEP + assignment), previous data remains in history.
        self.clear();self.grid=g;self.grid_path=out/"mesh.vtkhdf";self.out=out;self.quality_report=q;self.phase="done"

    def study_archive(self):
        import io,zipfile
        m=self.study_snapshot()
        if not m or m.get("kind") not in ("cad","parameter") or m["status"]!="done":raise ValueError("Complete the current CAD or parameter study first")
        root=(self.project.folder/"studies"/safe_name(m["id"])).resolve()
        if not root.is_relative_to(self.project.folder.resolve()):raise ValueError("Invalid study folder")
        if m.get("kind")=="parameter":
            names=["study.json","comparison.json","original-case.toml","source-case.zip"]
            for i in range(1,len(m["plan"]["values"])+1):
                names += [f"point-{i}/{name}" for name in ("check.log","solve.log","result.json","flow.md","case.resolved.toml","boundaries.csv")]
        else:
            names=["study.json","comparison.json","original-case.toml","fluid.step","cad-meta.json"]
            for i in range(1,4):
                names += [f"grid-{i}/{name}" for name in ("case.toml","fluid.msh","cad-meta.json","mesh-input.json","mesh/mesh_report.json","flow/result.json","flow/flow.md","flow/case.resolved.toml")]
        files=[root/n for n in names if (root/n).is_file()]
        if any(not f.resolve().is_relative_to(root) for f in files):raise ValueError("Study contains an external file")
        if sum(f.stat().st_size for f in files)>60*1024**2:raise ValueError("Study bundle exceeds 60 MB; use local study folders")
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:z.write(f,f.relative_to(root).as_posix())
        return stream.getvalue()
    def study_field(self,index):
        m=self.study_snapshot()
        if type(index) is not int or not 1<=index<=3 or not m or m.get("kind")!="cad" or m["status"]!="done":raise ValueError("Choose a completed grid")
        root=(self.project.folder/"studies"/safe_name(m["id"])).resolve()
        p=(root/f"grid-{index}"/"flow"/"fields.vtkhdf").resolve()
        if not p.is_relative_to(root) or not root.is_relative_to(self.project.folder.resolve()) or not p.is_file():raise ValueError("Native field file unavailable")
        if p.stat().st_size>60*1024**2:raise ValueError("Field exceeds 60 MB download; use the local study folder")
        return p.read_bytes()
    def stop_study(self):
        if self.study_task is None:return
        self.study_cancel=True;p=self.study_process
        if p and p.poll() is None:
            try:
                if os.name=="nt":p.send_signal(signal.CTRL_BREAK_EVENT)
                else:os.killpg(p.pid,signal.SIGINT)
            except Exception:p.terminate()
    def inspection_source(self):
        digest=self.mesh_digest()
        if digest is None:return None
        for h in self.history():
            if h["kind"]=="mesh" and h.get("status")=="done" and h.get("mesh_hash")==digest:
                p=self.project.folder/"runs"/h["id"]
                if (p/"mesh.vtkhdf").is_file() and (p/"mesh_report.json").is_file():return p
        return None
    def inspection(self,load=False):
        p=self.inspection_source()
        if p is None:return None,None
        report=json.loads((p/"mesh_report.json").read_text(encoding="utf-8"))
        if not load:return report,None
        if self.grid_path and self.grid_path.resolve()==(p/"mesh.vtkhdf").resolve() and self.grid is not None:return report,self.grid
        if not self._inspection_cache or self._inspection_cache[0]!=p:self._inspection_cache=(p,load_data(p/"mesh.vtkhdf"))
        return report,self._inspection_cache[1]
    def mesh_filter_count(self,d):
        report,g=self.inspection(True)
        if g is None:raise ValueError("Generate a native mesh preview first")
        return quality_selection(g,d)[1]
    def mesh_hist(self,d):
        report,g=self.inspection(True)
        if g is None:raise ValueError("Generate a native mesh preview first")
        return quality_histogram(g,d["field"])
    def start(self,kind,threads):
        with self.lock:
            self.guard_idle()
            if kind not in ("check","mesh","flow"):raise ValueError("Unknown operation")
            if self.cad_ref is not None and not self.cad_meta()["mesh_ready"]:raise ValueError("Mesh the newly built CAD solid before using the solver")
            if kind in ("check","flow") and (not Case(self.project.case).value("fluid",default=None) or not Case(self.project.case).value("boundary",default=None)):raise ValueError("Mesh-only case: configure fluid and boundary conditions first / Atur fluida dan kondisi batas terlebih dahulu.")
            if not self.exe:raise ValueError("Choose FoehnCraft executable")
            if not 1<=int(threads)<=max(1,(os.cpu_count() or 2)):raise ValueError("Invalid thread count")
            validate_case(self.project.case,self.project.folder)
            self.phase="running";self.cancel=False;self.logs.clear();self.check_estimate=None
            out=self.project.run_folder(kind);self.post=None;self._post_key=None;self.out=out;self.result=None;self.grid=None;self.grid_path=None;self.quality_report={}
            s=Solver(self.exe);case=self.project.case
            manifest={"kind":kind,"case":case.name,"case_hash":self.case_digest(),"mesh_hash":self.mesh_digest(),"status":"running","estimate_mb":None};atomic_write(out/"arus-run.json",json.dumps(manifest,indent=2))
            def invoke(a):
                preview=None
                target=case
                if a=="mesh":
                    c=Case(case);mesh_doc=tomlkit.document()
                    if "case_format" in c.doc:mesh_doc["case_format"]=c.doc["case_format"]
                    mesh_doc["mesh"]=c.doc["mesh"]
                    if "partition" in c.doc:mesh_doc["partition"]=c.doc["partition"]
                    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",suffix=".toml",prefix=".arus-mesh-",dir=case.parent,delete=False) as f:
                        f.write(tomlkit.dumps(mesh_doc));preview=Path(f.name);target=preview
                cmd=s.command(a,target,out,threads)
                with self.lock:
                    if self.cancel:
                        if preview:preview.unlink(missing_ok=True)
                        return 130,""
                    self.logs.append("> "+subprocess.list2cmdline(cmd))
                    kw={"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {"start_new_session":True}
                    proc=subprocess.Popen(cmd,cwd=case.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",**kw);self.process=proc
                lines=[]
                try:
                    with proc.stdout:
                        for line in proc.stdout:
                            lines.append(line)
                            with self.lock:self.logs.append(line.rstrip())
                            if len(lines)>3000:lines=lines[-2000:]
                    return proc.wait(),"".join(lines)
                finally:
                    if preview:preview.unlink(missing_ok=True)
            def work():
                try:
                    if kind in ("check","flow"):
                        code,txt=invoke("check");self.check_estimate=ram_estimate(txt)
                        if code!=0:raise RuntimeError("Solver case check failed")
                        if self.cancel:raise RuntimeError("Cancelled")
                        if kind=="flow":
                            a=available_mb()
                            if a and self.check_estimate and self.check_estimate>max(100,a*.7):raise RuntimeError(f"Estimated solver memory exceeds safe headroom: {self.check_estimate:.0f} MB")
                            code,_=invoke("flow")
                    else:code,_=invoke("mesh")
                    # FoehnCraft exit 2 can mean failed acceptance checks even when it
                    # wrote genuine fields and a complete result. Never call this success.
                    diagnostic=False
                    if code!=0:
                        if kind!="flow" or code!=2 or self.cancel:raise RuntimeError(f"Solver exit code {code}")
                        candidate=read_summary(out)
                        if (candidate.get("format")!="foehncraft.result" or candidate.get("status")!="failed-checks"
                           or candidate.get("exit_code")!=2 or not candidate.get("solves")):
                            raise RuntimeError(f"Solver exit code {code}; no completed native diagnostic summary")
                        diagnostic=True
                        self.logs.append("DIAGNOSTIC ONLY: native solver acceptance checks failed; fields, if present, are for troubleshooting.")
                    if kind=="mesh":
                        self.grid_path=out/"mesh.vtkhdf";self.grid=load_data(self.grid_path)
                        self.quality_report=json.loads((out/"mesh_report.json").read_text())
                    if kind=="flow":
                        self.result=read_summary(out)
                        p=out/"fields.vtkhdf"
                        if not p.exists():
                            candidates=sorted(out.glob("fields_*.vtkhdf"))
                            if candidates:p=candidates[-1]
                        if p.exists():
                            self.grid_path=p
                            try:self.grid=load_data(p)
                            except Exception as e:self.logs.append("Viewer limitation: "+str(e))
                    terminal_phase=("diagnostic" if diagnostic else "done") if not self.cancel else "cancelled"
                except Exception as e:
                    self.logs.append("ERROR: "+str(e));terminal_phase="cancelled" if self.cancel else "error"
                finally:
                    with self.lock:
                        # Publish terminal state only after the durable history manifest.
                        # Otherwise a fast Windows poll can see done before pipeline/read-report is ready.
                        if self.cancel:terminal_phase="cancelled"
                        manifest.update(status=terminal_phase,estimate_mb=self.check_estimate)
                        try:atomic_write(out/"arus-run.json",json.dumps(manifest,indent=2))
                        except OSError as e:self.logs.append("ERROR: Could not save run manifest: "+str(e));terminal_phase="error"
                        self.process=None;self.phase=terminal_phase
            threading.Thread(target=work,daemon=True).start()
    def stop(self):
        with self.lock:
            if self.phase=="running":
                self.cancel=True;p=self.process
                if p and p.poll() is None:
                    try:
                        if os.name=="nt":p.send_signal(signal.CTRL_BREAK_EVENT)
                        else:os.killpg(p.pid,signal.SIGINT)
                    except Exception:p.terminate()
                self.logs.append("Stop requested; checkpoint depends on solver")
    def view(self,q):
        with self.lock:
            if q.get("mesh_inspection"):
                report,g=self.inspection(True)
                if g is None:raise ValueError("Generate a native mesh preview first")
                if q.get("quality_filter") is not None:
                    return quality_geometry(g,q["quality_filter"],q.get("mode","surface"),q.get("axis","z"),float(q.get("position",.5)),q.get("quality","low"))
                return geometry(g,q.get("field") or None,q.get("mode","surface"),q.get("axis","z"),float(q.get("position",.5)),q.get("quality","low"),False)
            if self.grid is None:raise ValueError("No preview data. Mesh or solve first.")
            post=self.post_series();index=q.get("frame")
            g=self.grid;extent=None;entry=None;field=q.get("field") or None
            if index is not None:
                if not post or not post.frames:raise ValueError("No saved transient frames")
                g=post.grid(index);entry=post.frames[index]
                if field and q.get("global_range",True):extent=post.scalar_range(field)
            if field=="volume_fraction":extent=(0.,1.)
            v=geometry(g,field,q.get("mode","surface"),q.get("axis","z"),float(q.get("position",.5)),q.get("quality","low"),bool(q.get("streams",False)),extent)
            v["frame"]=entry;return v
    def sample(self,q):
        if not self.result or self.grid is None or self.pipeline()["post"]["state"]!="ready":raise ValueError("Load the current solved result first")
        p=self.post_series();i=q.get("frame")
        if i is not None and not p:raise ValueError("No native time series")
        g=p.grid(i) if i is not None else self.grid
        return {"samples":probe(g,q["field"],q["start"],q.get("end"),q.get("count",1)),"frame":p.frames[i] if i is not None else None,"method":"containing-cell constant"}
    def report(self):
        if not self.result or self.pipeline()["flow"]["state"] not in ("ready","warning"):raise ValueError("Run the current case first")
        r=self.result
        porous={n:v for n,v in Case(self.project.case).doc.unwrap().get("regions",{}).items() if v.get("kind")=="porous"}
        s=r.get("solves",[])
        text="<meta charset='utf-8'><title>Arus Studio report</title><h1>Arus Studio — CFD report</h1>"
        text+=f"<p>{html.escape(self.project.label)} | FoehnCraft original solver</p>"
        if self.phase=="diagnostic" or r.get("status")=="failed-checks":
            text+="<h2 style='color:#a22'>DIAGNOSTIC ONLY — native acceptance checks failed; do not use as a validated solution.</h2>"
            text+="<pre>"+html.escape(json.dumps(r.get("diagnostics",[]),indent=2))+"</pre>"
        for a in s:
            text+="<h2>Solution</h2><pre>"+html.escape(json.dumps({k:a.get(k) for k in ('cells','iterations','converged','residuals','mass_imbalance')},indent=2))+"</pre>"
            text+="<h2>Native solver audit — mass rate and relative mass residual are distinct</h2><pre>"+html.escape(json.dumps(solve_audit(a),indent=2))+"</pre>"
            if a.get("scalars"):text+="<h2>Native scalar / species transport</h2><pre>"+html.escape(json.dumps(a["scalars"],indent=2))+"</pre>"
            transport_ledger=[x for x in a.get("balance",{}).get("last",{}).get("ledger",[]) if x.get("quantity","").startswith(("species ","element "))]
            if transport_ledger:text+="<h2>Native species and elemental balance</h2><pre>"+html.escape(json.dumps(transport_ledger,indent=2))+"</pre>"
            hx=exchanger_summary(Case(self.project.case).doc.unwrap(),{"solves":[a]})
            if hx:text+="<h2>Plate &amp; frame counterflow performance</h2><p>Idealized smooth representative passage pair, not a rated industrial exchanger.</p><pre>"+html.escape(json.dumps(hx,indent=2))+"</pre>"
            if cht_interfaces(a):text+="<h2>Native conjugate heat transfer interfaces</h2><pre>"+html.escape(json.dumps(cht_interfaces(a),indent=2))+"</pre>"
            if porous:text+="<h2>Native porous regions and boundary pressures (Pa)</h2><pre>"+html.escape(json.dumps({"regions":porous,"boundaries":a.get("boundaries",[])},indent=2))+"</pre>"
            if a.get("rotors"):text+="<h2>Native rotating-frame results (MRF)</h2><pre>"+html.escape(json.dumps(a["rotors"],indent=2))+"</pre>"
            if a.get("errors"):text+="<h2>Native analytic verification</h2><pre>"+html.escape(json.dumps(a["errors"],indent=2))+"</pre>"
            if a.get("reference"):text+="<h2>Native reference comparison</h2><pre>"+html.escape(json.dumps({k:v for k,v in a["reference"].items() if k not in ("u","v")},indent=2))+"</pre>"
            if a.get("balance",{}).get("first_law"):text+="<h2>First-law energy balance (solver output)</h2><pre>"+html.escape(json.dumps(a["balance"]["first_law"],indent=2))+"</pre>"
        v=vof_summary(self.out) if self.out else None
        if v:text+="<h2>Native VOF diagnostics (vof.csv)</h2><pre>"+html.escape(json.dumps(v,indent=2))+"</pre>"
        v2=two_fluid_summary(self.out) if self.out else None
        if v2:text+="<h2>Native dispersed two-fluid diagnostics</h2><pre>"+html.escape(json.dumps(v2,indent=2))+"</pre>"
        text+="<h2>Limitations</h2><pre>"+html.escape(json.dumps(r.get("limitations",[]),indent=2))+"</pre><p>Numerical result; not validation of a physical system.</p>"
        return text.encode("utf-8")

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def allowed(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}" and self.headers.get("Origin",f"http://127.0.0.1:{self.server.server_port}")==f"http://127.0.0.1:{self.server.server_port}"
    def send_bytes(self,b,typ,status=200,download=None):
        self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if download:self.send_header("Content-Disposition",f'attachment; filename="{download}"')
        try:self.end_headers();self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError):pass
    def reply(self,x,status=200):self.send_bytes(json.dumps(x,ensure_ascii=False,allow_nan=False).encode(),"application/json; charset=utf-8",status)
    def do_GET(self):
        try:
            if not self.allowed():raise PermissionError("Local service only")
            p=urlparse(self.path).path
            if p=="/":
                self.send_bytes((WEB/"index.html").read_text(encoding="utf-8").replace("__ARUS_TOKEN__",TOKEN).encode(),"text/html; charset=utf-8");return
            if p=="/api/health":
                self.reply({"suite":"arus","id":getattr(self.server,"instance_id","test")});return
            if p=="/api/capabilities":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                return self.reply(capabilities(self.server.app.exe))
            if p in ("/api/native/inventory","/api/native/diagnostics"):
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                with self.server.app.lock:
                    exe=self.server.app.exe
                    return self.reply(engine_inventory(exe) if p.endswith("inventory") else diagnostic_codes(exe))
            if p=="/api/state":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                self.reply(self.server.app.snapshot());return
            if p.startswith(("/api/bundle","/api/cad/file/","/api/report","/api/study/archive","/api/study/field","/api/vof/csv","/api/twofluid/csv")):
                expected=self.headers.get("X-Arus-Revision")
                if expected and expected!=self.server.app.revision():return self.reply({"error":"Project changed in another module. Refresh first."},409)
            if p=="/api/bundle":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                self.server.app.guard_idle();
                if self.server.app.cad_ref is not None and self.server.app.cad_meta().get("preview_only"):raise ValueError("Export imported geometry through STL/STEP, not case ZIP.")
                self.send_bytes(export_bundle(self.server.app.project.case),"application/zip",download="Arus-Case-Bundle.zip");return
            if p.startswith("/api/cad/file/"):
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                name=p.rsplit("/",1)[-1];self.send_bytes(self.server.app.cad_download(name),"application/octet-stream",download=name);return
            if p=="/api/study/field":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                index=int(parse_qs(urlparse(self.path).query).get("grid",["0"])[0])
                with self.server.app.lock:self.send_bytes(self.server.app.study_field(index),"application/octet-stream",download=f"Arus-grid-{index}-fields.vtkhdf")
                return
            if p=="/api/study/archive":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                with self.server.app.lock:self.send_bytes(self.server.app.study_archive(),"application/zip",download="Arus-CAD-study.zip")
                return
            if p=="/api/twofluid/csv":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                a=self.server.app
                with a.lock:
                    if self.headers.get("X-Arus-Revision")!=a.revision():raise ValueError("Refresh the current project before downloading")
                    if a.phase!="done" or not a.result or not a.out or not Case(a.project.case).doc.get("two_fluid"):raise ValueError("No current two-fluid run")
                    f=a.out/"two_fluid.csv"
                    if not f.is_file() or f.stat().st_size>60*1024**2:raise ValueError("Native two-fluid CSV unavailable or exceeds download size")
                    b=f.read_bytes()
                self.send_bytes(b,"text/csv; charset=utf-8",download="Arus-two-fluid-native.csv");return
            if p=="/api/vof/csv":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                a=self.server.app
                with a.lock:
                    if self.headers.get("X-Arus-Revision")!=a.revision():raise ValueError("Refresh the current project before downloading")
                    if a.phase!="done" or not a.result or not a.out or not Case(a.project.case).doc.get("vof"):raise ValueError("No current VOF run")
                    f=a.out/"vof.csv"
                    if not f.is_file() or f.stat().st_size>60*1024**2:raise ValueError("Native VOF CSV unavailable or exceeds download size")
                    b=f.read_bytes()
                self.send_bytes(b,"text/csv; charset=utf-8",download="Arus-VOF-native.csv");return
            if p=="/api/report":
                if self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
                self.send_bytes(self.server.app.report(),"text/html; charset=utf-8",download="Arus-CFD-Report.html");return
            path=(WEB/p.lstrip("/")).resolve()
            if not path.is_relative_to(WEB) or not path.is_file():self.reply({"error":"Not found"},404);return
            typ=mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            if path.suffix.lower() in (".js",".css",".html"):typ+="; charset=utf-8"
            self.send_bytes(path.read_bytes(),typ)
        except PermissionError as e:self.reply({"error":str(e)},403)
        except Exception as e:self.reply({"error":str(e)},400)
    def do_POST(self):
        try:
            if not self.allowed() or self.headers.get("X-Arus-Token")!=TOKEN:raise PermissionError("Local token required")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=MAX_BODY:raise ValueError("Request too large or empty")
            d=json.loads(self.rfile.read(n));p=urlparse(self.path).path;a=self.server.app
            if getattr(self.server,"closing",False):return self.reply({"error":"Arus engine is stopping."},409)
            if p=="/api/launch":
                module=d.get("module");url=module_url(self.server.server_port,module)
                native=bool(getattr(self.server,"native_windows",False) and native_open(self.server.server_port,module,a.root))
                return self.reply({"url":url,"native":native})
            with a.lock:
                if getattr(self.server,"closing",False):return self.reply({"error":"Arus engine is stopping."},409)
                expected=self.headers.get("X-Arus-Revision")
                if p in ("/api/native/resolve","/api/native/estimate","/api/native/result-page","/api/cad/face-drafts") and not expected:return self.reply({"error":"Read current project revision before native inspection or face draft access."},409)
                if expected and expected!=a.revision():return self.reply({"error":"Project changed in another module. Refresh current state before saving."},409)
                return self.dispatch(d,p,a)
        except PermissionError as e:self.reply({"error":str(e)},403)
        except Exception as e:self.reply({"error":str(e)},400)
    def dispatch(self,d,p,a):
            if p=="/api/shutdown":
                a.guard_idle();self.server.closing=True
                self.reply({"ok":True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
            elif p=="/api/project":a.change_project(d)
            elif p=="/api/settings":
                if d.get("language") in ("id","en"):a.project.language=d["language"]
                if d.get("quality") in ("low","medium","high"):a.project.quality=d["quality"]
                a.project.persist()
            elif p=="/api/solver":return self.reply({"info":a.set_exe(d["path"])})
            elif p=="/api/edit":return self.reply({"revision":a.edit(d)})
            elif p=="/api/run":a.start(d["kind"],int(d.get("threads",2)))
            elif p=="/api/stop":a.stop()
            elif p=="/api/sketch":a.save_sketch(d)
            elif p=="/api/native/resolve":return self.reply(a.resolve_input(d))
            elif p=="/api/native/estimate":return self.reply(a.estimate_input(d))
            elif p=="/api/native/result-page":return self.reply(a.native_result_page(d))
            elif p=="/api/flow/catalog":return self.reply(catalogue(a.exe))
            elif p=="/api/flow/steam":return self.reply(a.steam_properties(d))
            elif p=="/api/flow/steam-table":return self.reply(a.steam_table(d))
            elif p=="/api/flow/material":return self.reply(material_at(a.exe,d.get("name"),flow_number(d,"temperature",10,5000,293.15),flow_number(d,"pressure",1,1e9,101325)))
            elif p=="/api/faces":a.save_face_map(d)
            elif p=="/api/cad/edges":return self.reply({"edges":a.cad_edges()})
            elif p=="/api/cad/workplanes":
                data=a.cad_workplanes()
                if d.get("metadata_only") is True:data={"face_hash":data["face_hash"],"faces":[{k:v for k,v in f.items() if k!="outline_uv_mm"} for f in data["faces"]]}
                return self.reply(data)
            elif p=="/api/cad/face-drafts":return self.reply(a.face_drafts(d))
            elif p=="/api/cad/history":return self.reply({"revisions":a.cad_history()})
            elif p=="/api/cad/select":a.select_cad_revision(d["revision"])
            elif p=="/api/cad":a.cad_start(d["kind"],d.get("parameters",{}))
            elif p=="/api/cad/view":
                if a.cad_ref is None:raise ValueError("No CAD selected")
                return self.reply(surface_preview(a.cad_ref,d.get("solid","fluid")))
            elif p=="/api/history":
                with a.lock:a.restore(d["id"])
            elif p=="/api/view":return self.reply(a.view(d))
            elif p=="/api/post/probe":return self.reply(a.sample(d))
            elif p=="/api/result/audit":return self.reply(a.solution_audit())
            elif p=="/api/mesh/histogram":return self.reply(a.mesh_hist(d))
            elif p=="/api/mesh/filter":return self.reply(a.mesh_filter_count(d))
            elif p=="/api/study/start":a.start_study(d)
            elif p=="/api/study/cad":a.start_cad_study(d)
            elif p=="/api/study/mesh-candidates":a.start_mesh_candidates(d)
            elif p=="/api/study/apply-mesh-candidate":a.apply_mesh_candidate(d)
            elif p=="/api/study/parameter":a.start_parameter_study(d)
            elif p=="/api/study/stop":a.stop_study()
            else:return self.reply({"error":"Not found"},404)
            self.reply({"ok":True})

def main():
    p=argparse.ArgumentParser();p.add_argument("--solver");p.add_argument("--data",default=str(ROOT/"projects"));p.add_argument("--port",type=int,default=0);p.add_argument("--module",choices=MODULES,default="workbench");p.add_argument("--no-browser",action="store_true");a=p.parse_args()
    lock=SuiteLock(a.data)
    try:
        if not lock.owned:
            port=lock.existing();url=module_url(port,a.module);print("Arus shared engine: "+url,flush=True)
            if not a.no_browser and not native_open(port,a.module,a.data):webbrowser.open_new(url)
            return
        srv=ThreadingHTTPServer(("127.0.0.1",a.port),Handler);srv.instance_id=secrets.token_hex(16);srv.native_windows=not a.no_browser and os.name=="nt"
        srv.app=Workbench(a.data,a.solver);lock.publish(srv.server_port,srv.instance_id)
        url=module_url(srv.server_port,a.module);print(NAMES[a.module]+": "+url,flush=True)
        if not a.no_browser and not native_open(srv.server_port,a.module,a.data):webbrowser.open_new(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:srv.app.stop()
        finally:srv.server_close()
    finally:lock.close()
if __name__=="__main__":main()
