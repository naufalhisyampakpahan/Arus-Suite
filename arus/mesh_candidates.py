"""Bounded same-STEP mesh candidate comparison; no solver validity claims."""
import math
from .cad_worker import mesh_box_config,mesh_boxes_config,mesh_face_rule

def _number(v):
    if type(v) not in (int,float) or not math.isfinite(v):raise ValueError('Missing or nonfinite native quality metric')
    return v

def plan(case,meta,budget=None):
    if not meta or not meta.get('cad_valid') or not meta.get('mesh_ready'):raise ValueError('Generate and confirm a CAD mesh first')
    d=case.doc.unwrap();mesh=d.get('mesh',{})
    if mesh.get('file')!='fluid.msh' or mesh.get('format','gmsh')!='gmsh' or mesh.get('scale',1)!=1 or set(mesh)-{'file','format','renumber','scale'}:
        raise ValueError('Compare only original metre-scale CAD Gmsh meshes')
    def external(o):
        if isinstance(o,dict):return any((k in ('file','table','path','include','restart','directory') and isinstance(v,(str,list))) or external(v) for k,v in o.items())
        return isinstance(o,list) and any(external(v) for v in o)
    if external({k:v for k,v in d.items() if k!='mesh'}):raise ValueError('Case contains external dependencies or restart; migration is not supported')
    c=meta.get('mesh_controls')
    if not c or not meta.get('mesh_size_mm'):raise ValueError('Regenerate once with saved CAD mesh controls')
    if meta.get('meshable') and (not meta.get('assignments') or meta.get('draft_assignments',meta['assignments'])!=meta['assignments']):raise ValueError('Commit boundary assignments before comparison')
    budget=c.get('max_cells') if budget is None else budget
    if type(budget) is not int or not 1000<=budget<=250000 or budget<meta.get('mesh_cells',0):raise ValueError('Cell budget must be 1000–250000 and cover the active mesh')
    size=_number(meta['mesh_size_mm'])
    if not 1<=size<=250:raise ValueError('Mesh size outside supported range')
    alg=c.get('algorithm');opt=c.get('optimizer','standard')
    if alg not in ('hxt','delaunay') or opt not in ('standard','relocate','netgen'):raise ValueError('Unsupported saved mesher settings')
    base={'mesh_size':size,'algorithm':alg,'optimizer':opt,'max_cells':budget,
          'local_group':c.get('local_group','none'),'local_ratio':c.get('local_ratio',1),'local_distance_mm':c.get('local_distance_mm',0)}
    if c.get('local_boxes'):base['local_boxes']=mesh_boxes_config({'local_boxes':c['local_boxes']},meta)
    elif c.get('local_box'):base['local_box']=mesh_box_config({'local_box':c['local_box']},meta)
    if c.get('local_faces'):base['local_faces']=mesh_face_rule({'local_faces':c['local_faces']},meta)
    if meta.get('meshable'):base.update(assignments=meta['assignments'],fluid_confirmed=True)
    alt='delaunay' if alg=='hxt' else 'hxt'
    combos=[(alt,'standard'),(alg,'netgen'),(alt,'netgen'),(alg,'relocate'),(alt,'relocate'),(alg,'standard')]
    combos=[(a,o) for a,o in combos if (a,o)!=(alg,opt)][:3]
    return {'baseline':base,'candidates':[{'id':a+'-'+o,'args':{**base,'algorithm':a,'optimizer':o}} for a,o in combos],
            'cad_volume_m3':_number(meta['volume_m3']),'budget':budget}

def quality_row(q,cad_volume):
    area={}
    for row in q['boundaries']:
        name,count,a=row[:3]
        if not isinstance(name,str) or name in area or _number(a)<=0 or _number(count)<=0:raise ValueError('Invalid native boundary group')
        area[name]=a
    volume=_number(q['total_volume'])
    if cad_volume<=0:raise ValueError('Invalid CAD volume')
    return {'cells':_number(q['cells']),'faces':_number(q['faces']),'negative_volumes':_number(q['negative_volumes']),
            'inverted_faces':_number(q['inverted_faces']),'volume_m3':volume,'volume_error_relative':abs(volume-cad_volume)/cad_volume,
            'min_volume':_number(q['volume']['min']),'boundary_areas':area,
            'skewness_max':_number(q['skewness']['max']),'skewness_mean':_number(q['skewness']['mean']),
            'skewness_above_0_9':_number(q['skewness_above_0_9']),
            'non_orthogonality_max':_number(q['non_orthogonality']['max']),'non_orthogonality_mean':_number(q['non_orthogonality']['mean']),
            'non_orthogonal_above_70':_number(q['non_orthogonal_above_70'])}

QUALITY_KEYS=('skewness_max','skewness_mean','skewness_above_0_9','non_orthogonality_max','non_orthogonality_mean','non_orthogonal_above_70')

def eligibility(base,cand):
    reasons=[];improved=[]
    try:
        if _number(cand['negative_volumes']) or _number(cand['inverted_faces']) or _number(cand['min_volume'])<=0 or _number(cand['cells'])<=0:reasons.append('Invalid native mesh')
        if cand['cells']>max(base['cells']*1.25,base['cells']+32):reasons.append('Cell cost increases beyond 25% guard')
        if set(base['boundary_areas'])!=set(cand['boundary_areas']):reasons.append('Boundary groups changed')
        elif any(abs(cand['boundary_areas'][k]-v)>max(abs(v)*.005,1e-14) for k,v in base['boundary_areas'].items()):reasons.append('Boundary area changed >0.5%')
        if _number(cand['volume_error_relative'])>_number(base['volume_error_relative'])+1e-6:reasons.append('CAD volume error increased')
        for key in QUALITY_KEYS:
            a,b=_number(base[key]),_number(cand[key])
            tol=0 if key.endswith(('_0_9','_70')) else max(1e-9,abs(a)*1e-8)
            if b>a+tol:reasons.append('Worse '+key)
            elif b<a-tol:improved.append(key)
        if not improved:reasons.append('No measured quality improvement')
    except (KeyError,TypeError,ValueError):reasons.append('Missing or invalid quality metric')
    return not reasons,reasons,improved

def recommend(rows):
    valid=[x for x in rows if x.get('eligible')]
    if not valid:return None
    return min(valid,key=lambda r:(r['skewness_above_0_9']+r['non_orthogonal_above_70'],r['skewness_max'],r['non_orthogonality_max'],r['skewness_mean'],r['non_orthogonality_mean'],r['cells']))['id']
