"""Native mesh controls and read-only native refinement study summaries."""
from pathlib import Path
import math,json
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy

def mesh_config(case,data):
    g=case.value('mesh','generate',default=None)
    if not g:raise ValueError('This editor is for generated meshes')
    extras=set(g)-{'type','dimension','lower','upper','cells','grading','refine','perturb','seed'}
    if data.get('refine_only') is True:
        if not extras or extras-{'zones','segments','split'} or g.get('type','hex')!='hex':
            raise ValueError('Aligned refinement is available only for supported zoned/segmented generated hex meshes')
        dim=int(g.get('dimension',3));n=g.get('cells')
        if dim not in (2,3) or not isinstance(n,list) or len(n)!=3 or any(type(x) is not int or not 1<=x<=512 for x in n):
            raise ValueError('Invalid original mesh counts')
        segments=g.get('segments',{})
        for axis,parts in segments.items():
            if axis not in 'xyz'[:dim] or not parts or any(type(p.get('cells')) is not int or p['cells']<1 for p in parts) or sum(p['cells'] for p in parts)!=n['xyz'.index(axis)]:
                raise ValueError('Segment counts differ from original configuration; use native TOML')
        refine=data.get('refine');budget=data.get('budget',180000)
        if type(refine) is not int or not 0<=refine<=4 or type(budget) is not int or not 64<=budget<=250000:
            raise ValueError('Invalid refinement or budget')
        estimate=math.prod(n[:dim])*2**(dim*refine)
        if estimate>budget:raise ValueError(f'Conservative estimate {estimate:,} cells exceeds {budget:,} budget')
        case.set(('mesh','generate','refine'),refine)
        return estimate
    if extras:raise ValueError('Advanced geometry: use aligned refinement or edit in TOML to preserve specialised settings')
    n=data.get('cells');dim=int(data.get('dimension',g.get('dimension',3)))
    if dim!=int(g.get('dimension',3)) or dim not in (2,3):raise ValueError('Retain the original mesh dimension')
    if not isinstance(n,list) or len(n)!=3 or any(type(x) is not int or not 1<=x<=512 for x in n):raise ValueError('Cell counts must be integers 1–512')
    if dim==2:n=[n[0],n[1],1]
    typ=data.get('type',g.get('type','hex'))
    if typ not in ('hex','tet'):raise ValueError('Choose hex or tetrahedral. Mixed mesh needs native validation; polyhedral viewer is unsupported.')
    refine=data.get('refine',0);budget=data.get('budget',180000)
    if type(refine) is not int or not 0<=refine<=4 or type(budget) is not int or not 64<=budget<=250000:raise ValueError('Invalid refinement or budget')
    # Base intervals; tetrahedra may split a hexahedron into up to six.
    estimate=math.prod(n[:dim])*2**(dim*refine)*({'hex':1,'tet':6,'mixed':6,'poly':6}[typ])
    if estimate>budget:raise ValueError(f'Conservative estimate {estimate:,} cells exceeds {budget:,} budget')
    grade=data.get('grading',{})
    if not isinstance(grade,dict) or set(grade)-set('xyz'):raise ValueError('Invalid grading axes')
    gr={}
    for axis,rec in grade.items():
        if dim==2 and axis=='z':continue
        ratio=float(rec['ratio'])
        if not math.isfinite(ratio) or not .05<=ratio<=20:raise ValueError('Grading ratio 0.05–20')
        gr[axis]={'ratio':ratio,'symmetric':bool(rec.get('symmetric',False))}
    for key,value in [('cells',n),('type',typ),('refine',refine),('grading',gr)]:
        case.set(('mesh','generate',key),value)
    return estimate

def plan(case,levels,budget):
    d=case.doc.unwrap();g=d.get('mesh',{}).get('generate')
    if not g or g.get('type','hex')!='hex' or not d.get('fluid') or not d.get('boundary'):raise ValueError('Native sweep needs configured generated hex CFD case')
    if d.get('time') or 'restart' in d.get('run',{}):raise ValueError('Use a fresh steady case, not transient/restart')
    if set(g)-{'type','dimension','lower','upper','cells','grading','refine','perturb','seed'}:raise ValueError('Native sweep GUI supports regular generated hex only; advanced study via TOML')
    if not isinstance(levels,list) or len(levels)!=3 or any(type(x) is not int or not 0<=x<=4 for x in levels) or sorted(set(levels))!=levels:raise ValueError('Choose three increasing integer refinement levels (0–4)')
    if type(budget) is not int or not 64<=budget<=250000:raise ValueError('Cell budget: 64–250000')
    dim=int(g.get('dimension',3));n=g.get('cells',[8,8,8])
    if dim not in (2,3) or len(n)!=3 or any(type(x) is not int or x<1 for x in n):raise ValueError('Invalid base geometry')
    counts=[math.prod(n[:dim])*2**(dim*l) for l in levels]
    if counts[-1]>budget:raise ValueError(f'Finest {counts[-1]:,} cells exceed budget {budget:,}; coarsen the base grid')
    return {'levels':levels,'cells':counts,'budget':budget,'dimension':dim}

def quality_histogram(grid,field,bins=12):
    if field not in ('volume','non_orthogonality','skewness','aspect_ratio','volume_ratio','closure'):raise ValueError('Unknown mesh quality field')
    a=grid.GetCellData().GetArray(field)
    if not a:raise ValueError('Run actual mesh preview to obtain quality values')
    x=vtk_to_numpy(a).reshape(-1);x=x[np.isfinite(x)]
    if not x.size:raise ValueError('No finite mesh quality values')
    lo,hi=float(x.min()),float(x.max())
    if math.isclose(lo,hi,rel_tol=1e-10,abs_tol=1e-13):
        out=[{'lower':lo,'upper':hi,'count':int(len(x))}]
    else:
        counts,edges=np.histogram(x,bins=bins)
        out=[{'lower':float(edges[i]),'upper':float(edges[i+1]),'count':int(v)} for i,v in enumerate(counts)]
    return {'field':field,'min':lo,'mean':float(x.mean()),'max':hi,'cells':int(len(x)),'bins':out,'basis':'native per-cell mesh quality'}

def quality_selection(grid,config):
    """Return exact native cell indices and read-only count metadata."""
    if not isinstance(config,dict) or set(config)!={'field','operator','threshold'}:
        raise ValueError('Quality filter needs field, operator and threshold')
    field,op,t=config['field'],config['operator'],config['threshold']
    if field not in ('volume','non_orthogonality','skewness','aspect_ratio','volume_ratio','closure'):
        raise ValueError('Unknown mesh quality field')
    if op not in ('ge','le') or type(t) not in (int,float) or not math.isfinite(t):
        raise ValueError('Choose ≥ or ≤ and a finite threshold')
    a=grid.GetCellData().GetArray(field)
    total=grid.GetNumberOfCells()
    if not a or a.GetNumberOfComponents()!=1 or a.GetNumberOfTuples()!=total:
        raise ValueError('Native per-cell quality array unavailable: '+field)
    values=vtk_to_numpy(a);finite=np.isfinite(values)
    ids=np.flatnonzero(finite & ((values>=t) if op=='ge' else (values<=t))).astype(np.int64)
    return ids,{'field':field,'operator':op,'threshold':t,'matched_cells':int(len(ids)),
                'total_cells':total,'nonfinite_cells':int(total-finite.sum()),
                'basis':'native owned cell array, inclusive threshold'}

def read_study(folder,manifest):
    p=Path(folder)/'result.json'
    if not p.is_file():return None
    d=json.loads(p.read_text(encoding='utf-8'));ss=d.get('solves',[])
    result=[{k:s.get(k) for k in ('mesh','mesh_hash','cells','iterations','converged','mass_imbalance')} for s in ss]
    return {'solves':result,'uncertainty':d.get('uncertainty',[]),'orders':d.get('orders',[]),'limitations':d.get('limitations',[]),'exit_code':d.get('exit_code'),'valid_for_comparison':len(ss)==3 and all(s.get('converged') for s in ss) and d.get('exit_code')==0}
