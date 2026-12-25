"""Controlled, independent CAD remeshing study; no claim of formal GCI."""
from pathlib import Path
import hashlib,json,math
from .core import atomic_write

def cad_plan(case,meta,data):
    if not meta or not meta.get("cad_valid") or not meta.get("mesh_ready"):
        raise ValueError("Generate a valid, assigned CAD mesh first")
    d=case.doc.unwrap()
    mesh=d.get("mesh",{})
    if mesh.get("file")!="fluid.msh" or mesh.get("format","gmsh")!="gmsh" or mesh.get("scale",1)!=1 or set(mesh)-{"file","format","renumber","scale","merge_nodes"}:
        raise ValueError("CAD study requires the original metre-based Gmsh mesh configuration")
    if not d.get("fluid") or not d.get("boundary") or d.get("time") or d.get("run",{}).get("restart") is not None:
        raise ValueError("Configure a fresh steady flow; transient and restart studies are not supported")
    v=d.get("verification",{})
    if v.get("levels") or v.get("time_steps"):raise ValueError("Disable native multi-level or time sweep before CAD study")
    # Do not silently rebase any externally referenced profile or file.
    def external(obj):
        if isinstance(obj,dict):
            return any((k in ("file","table","path","include","restart","directory") and isinstance(v,(str,list))) or external(v) for k,v in obj.items())
        return isinstance(obj,list) and any(external(v) for v in obj)
    if external({k:v for k,v in d.items() if k!="mesh"}):raise ValueError("CAD study does not migrate external case dependencies")
    sizes=data.get("sizes_mm",[])
    if not isinstance(sizes,list) or len(sizes)!=3:raise ValueError("Use exactly three target sizes")
    try:sizes=[float(x) for x in sizes]
    except (ValueError,TypeError):raise ValueError("Invalid target sizes")
    if not all(math.isfinite(x) and 1<=x<=250 for x in sizes) or not sizes[0]>sizes[1]>sizes[2]:raise ValueError("Choose decreasing target sizes between 1 and 250 mm")
    if sizes[0]/sizes[1]<1.1 or sizes[1]/sizes[2]<1.1:raise ValueError("Use size separation of at least 10% between grids")
    budget=data.get("budget",180000)
    if type(budget) is not int or not 1000<=budget<=250000:raise ValueError("Mesh budget 1000–250000 cells per level")
    algo=data.get("algorithm","hxt")
    if algo not in ("hxt","delaunay"):raise ValueError("Select HXT or Delaunay")
    vol=float(meta["volume_m3"])
    if not math.isfinite(vol) or vol<=0:raise ValueError("CAD volume must be positive")
    estimate=[math.ceil(vol/(x*.001)**3*9) for x in sizes]
    if estimate[-1]>budget:raise ValueError(f"Conservative finest estimate {estimate[-1]:,} exceeds budget {budget:,}")
    if meta.get("meshable") and (not meta.get("assignments") or meta.get("draft_assignments",meta["assignments"])!=meta["assignments"]):raise ValueError("Commit boundary assignment before study")
    return {"kind":"cad","sizes_mm":sizes,"estimated_cells":estimate,"budget":budget,"algorithm":algo,"cad_volume_m3":vol,"local_group":"none"}

def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def mesh_row(path,target_size,estimate_mb,cad_volume):
    p=Path(path);q=json.loads((p/'mesh'/'mesh_report.json').read_text(encoding='utf-8'))['quality']
    s=json.loads((p/'flow'/'result.json').read_text(encoding='utf-8'))
    if len(s.get('solves',[]))!=1:raise ValueError('Each mesh must have exactly one solver result')
    r=s['solves'][0]
    if r['cells']!=q['cells'] or r['cells']<1:raise ValueError('Solve and inspected mesh must match in cell count')
    volume=q['total_volume']
    if not math.isfinite(volume) or volume<=0 or q.get('negative_volumes') or q.get('inverted_faces'):raise ValueError('Invalid native mesh geometry')
    names={}
    for b in r.get('boundaries',[]):
        for k in ('mass_flow','mean_pressure'):
            x=b.get(k)
            if isinstance(x,(int,float)) and math.isfinite(x):names['boundaries.'+b['name']+'.'+k]=float(x)
        f=b.get('force',[])
        for i,a in enumerate(['x','y','z']):
            if i<len(f) and isinstance(f[i],(int,float)) and math.isfinite(f[i]):names['boundaries.'+b['name']+'.force_'+a]=float(f[i])
    pin=names.get('boundaries.inlet.mean_pressure');pout=names.get('boundaries.outlet.mean_pressure')
    if pin is not None and pout is not None:names['pressure_drop.inlet_to_outlet']=pin-pout
    return {'target_mm':target_size,'cells':r['cells'],'mesh_hash':r.get('mesh_hash'),'iterations':r.get('iterations'),'converged':bool(r.get('converged')) and s.get('exit_code')==0,
      'mass_imbalance':r.get('mass_imbalance'),'volume_m3':volume,'cad_volume_error_pct':abs(volume-cad_volume)/cad_volume*100,'effective_h_mm':(volume/r['cells'])**(1/3)*1000,
      'non_orthogonality_max':q['non_orthogonality']['max'],'skewness_max':q['skewness']['max'],'non_orthogonal_above_70':q.get('non_orthogonal_above_70',0),
      'skewness_above_0_9':q.get('skewness_above_0_9',0),'estimate_mb':estimate_mb,'quantities':names,
      'limitations':s.get('limitations',[]),'boundaries':[b[0] for b in q['boundaries']]}

def compare(rows,params,geometry_hash):
    if len(rows)!=3:raise ValueError('Comparison requires exactly three meshes')
    same=all(set(r['boundaries'])==set(rows[0]['boundaries']) for r in rows)
    if not same:raise ValueError('Boundary groups differ across meshes')
    count_increases=all(a['cells']<b['cells'] for a,b in zip(rows,rows[1:]))
    h_decreases=all(a['effective_h_mm']>b['effective_h_mm'] for a,b in zip(rows,rows[1:]))
    all_converged=all(r['converged'] for r in rows)
    # Geometry approximation can change between tetrahedral discretisations.
    # Do not state that a small relative change gives GCI or a universal certificate.
    common=set(rows[0]['quantities'])
    for r in rows[1:]:common &= set(r['quantities'])
    metrics=[]
    for name in sorted(common):
        a,b,c=[r['quantities'][name] for r in rows]
        scale=max(abs(a),abs(b),abs(c),1e-30)
        def fraction(old,new):
            if abs(new)<max(1e-14,scale*1e-9):return None
            return abs(new-old)/abs(new)
        metrics.append({'quantity':name,'values':[a,b,c],
                        'coarse_medium_abs':abs(b-a),'medium_fine_abs':abs(c-b),
                        'coarse_medium_relative':fraction(a,b),'medium_fine_relative':fraction(b,c),
                        'monotonic':(b-a)*(c-b)>0})
    return {'kind':'cad','geometry_hash':geometry_hash,'plan':params,'solves':rows,'quantities':metrics,'all_converged':all_converged,'count_increases':count_increases,'h_decreases':h_decreases,
            'valid_for_comparison':all_converged and count_increases and h_decreases and same,
            'h_ratios':[rows[0]['effective_h_mm']/rows[1]['effective_h_mm'],rows[1]['effective_h_mm']/rows[2]['effective_h_mm']],
            'limitations':['Independent unstructured grids; h is (mesh volume/cells)^(1/3). This is a sensitivity comparison, not formal GCI or proof of independence.','Curved CAD tessellation can change mesh volume and face area; inspect mesh quality and volume deviation.']}
