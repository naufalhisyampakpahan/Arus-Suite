"""Portable local case bundles (safe ZIP import/export, no executable contents)."""
from __future__ import annotations
import io,json,re,stat,zipfile,shutil,math
from pathlib import Path,PurePosixPath
from .core import *
SUFFIX={".toml",".msh",".su2",".cgns",".vtu",".vtkhdf",".vtk",".stl",".step",".stp",".csv",".json"}
MAX_EXPANDED=60_000_000
def relative_name(name):
    if "\\" in name or ":" in name:raise ValueError("Unsupported ZIP path")
    p=PurePosixPath(name)
    if p.is_absolute() or not p.parts or any(x in ("..",".","") or x.startswith(".") or x.endswith((" ",".")) or x.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))} for x in p.parts) or len(p.parts)>12:raise ValueError("Unsafe ZIP member path")
    return p
def imported_zip(data,folder):
    folder=Path(folder).resolve()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos=z.infolist()
        if len(infos)>200 or sum(x.file_size for x in infos)>MAX_EXPANDED:raise ValueError("ZIP exceeds safe import size")
        seen=set()
        for i in infos:
            if i.is_dir():continue
            rel=relative_name(i.filename)
            if stat.S_IFMT(i.external_attr>>16)==stat.S_IFLNK:raise ValueError("ZIP symlinks are not imported")
            if rel.suffix.lower() not in SUFFIX or rel.name in ("result.json","case.resolved.toml","mesh_report.json") or any(x in ("flow-result","mesh-check","runs","build") for x in rel.parts):continue
            k=str(rel).lower()
            if k in seen:raise ValueError("Duplicate ZIP member")
            seen.add(k)
            p=folder.joinpath(*rel.parts);p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(z.read(i))
    manifests=list(folder.rglob("manifest.arus.json"))
    if len(manifests)==1:
        d=json.loads(manifests[0].read_text());p=PurePosixPath(d.get("case",""));rel=relative_name(str(p));chosen=manifests[0].parent.joinpath(*rel.parts).resolve()
        if not chosen.is_relative_to(folder) or chosen.suffix.lower()!=".toml" or not chosen.is_file():raise ValueError("Invalid bundle case manifest")
        return chosen
    candidates=[]
    for p in folder.rglob("*.toml"):
        try:
            c=Case(p)
            if c.value("mesh",default=None) and c.value("fluid",default=None) and c.value("boundary",default=None):candidates.append(p)
        except Exception:pass
    if not candidates:raise ValueError("ZIP does not contain a FoehnCraft flow case")
    depth=min(len(p.relative_to(folder).parts) for p in candidates)
    candidates=[p for p in candidates if len(p.relative_to(folder).parts)==depth]
    if len(candidates)!=1:raise ValueError("Multiple possible cases. Export a single Arus bundle, or import one TOML with its mesh.")
    return candidates[0]
def migrate_elbow_bundle(case):
    """Normalize the explicitly identified v0.2 Arus Elbow export, without solving or altering mesh."""
    root=Path(case).parent
    expected={"fluid.step":"Elbow-Fluid.step","fluid.stl":"Elbow-Fluid.stl","wall.step":"Elbow-Pipe-Wall.step","wall.stl":"Elbow-Pipe-Wall.stl","fluid.msh":"Elbow-Fluid.msh"}
    if Path(case).name!="Elbow-Flow.toml" or (root/"cad-meta.json").exists() or not all((root/n).is_file() for n in [*expected.values(),"geometry.json"]):return
    d=json.loads((root/"geometry.json").read_text())
    try:
        diameter=float(d["diameter_inner_mm"]);radius=float(d["centerline_bend_radius_mm"]);length=float(d["straight_length_each_mm"]);wall=float(d["wall_thickness_mm"])
        volume=math.pi*(diameter/2)**2*(2*length+math.pi*radius/2)*1e-9
        if d["bend_degrees"]!=90 or not math.isclose(volume,float(d["fluid_volume_m3"]),rel_tol=1e-6) or min(diameter,radius,length,wall)<=0:return
        if Case(case).value("mesh","file")!="Elbow-Fluid.msh":return
    except (ValueError,KeyError,TypeError):return
    for dst,src in expected.items():shutil.copyfile(root/src,root/dst)
    from .cad import surface_preview
    try:bounds=surface_preview(root)["bounds"];surface_preview(root,"wall")
    except ValueError:return
    m={"parameters":{"shape":"elbow","diameter":diameter,"radius":radius,"inlet_length":length,"outlet_length":length,"wall":wall},"volume_m3":volume,"caps_mm":{"inlet":[0,0],"outlet":[1,length+radius]},"bounds_m":bounds,"cad_valid":True,"cad_units":"mm","mesh_units":"m","wall_available":True,"mesh_cells":int(d["mesh_cells"]),"mesh_size_mm":17,"imported_legacy":True}
    atomic_write(root/"cad-meta.json",json.dumps(m,indent=2))
def export_bundle(case):
    case=Path(case).resolve();root=case.parent;data=io.BytesIO();size=0;count=0
    with zipfile.ZipFile(data,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.arus.json",json.dumps({"schema":1,"case":case.name,"software":"Arus Studio"},indent=2))
        for p in root.rglob("*"):
            if not p.is_file() or p.is_symlink() or p.suffix.lower() not in SUFFIX:continue
            rel=p.relative_to(root)
            if any(x.startswith(".") or x in ("runs","geometry","flow-result","mesh-check","build","studies") for x in rel.parts):continue
            if rel.name in ("project.arus.json","cad-selection.json","manifest.arus.json","cad-input.json","mesh-input.json"):continue
            if not p.resolve().is_relative_to(root):continue
            size+=p.stat().st_size;count+=1
            if size>MAX_EXPANDED or count>100:raise ValueError("Case bundle too large; export selected data separately")
            z.write(p,rel.as_posix())
    return data.getvalue()

