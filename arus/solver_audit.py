"""Read-only view of native result fields, with explicit dimensional distinctions."""
import math

def _num(v):
    return v if type(v) in (float,int) and math.isfinite(v) else None

def _text(v):
    return v if isinstance(v,str) else None

def _obj(v):
    return v if isinstance(v,dict) else {}

def _rows(v):
    return v if isinstance(v,list) else []

def solve_audit(s,detailed=True):
    """Use native fields only; never infer unreported values or treat convergence as validation."""
    balance=_obj(s.get('balance'));last=_obj(balance.get('last'));mass=_obj(last.get('mass'))
    raw=_num(s.get('mass_imbalance'));largest=_num(balance.get('largest_mass_relative'))
    # Native aggregate and last domain metric are distinct; label only verified quantities.
    aggregate_matches=raw is not None and largest is not None and math.isclose(raw,largest,rel_tol=1e-10,abs_tol=1e-15)
    rm=s.get('remediation');r=_obj(rm)
    remediation={'reported':isinstance(rm,dict),'skewness_limit':_num(r.get('skewness_limit')),
                 'skewed_faces':_num(r.get('skewed_faces')),'poor_cells':_num(r.get('poor_cells')),
                 'max_skewness':_num(r.get('max_skewness')),'wall_cells':_num(r.get('wall_cells')),
                 'changes':[x for x in _rows(r.get('changes')) if isinstance(x,str)]}
    ledger=[]
    for q in (_rows(last.get('ledger')) if detailed else []):
        if not isinstance(q,dict):continue
        row={k:_text(q.get(k)) for k in ('quantity','unit','region')}
        row.update({k:_num(q.get(k)) for k in ('content','storage','boundary','contributions','imbalance','relative')})
        row['terms']=[{**{k:_text(t.get(k)) for k in ('name','kind','boundary')},'value':_num(t.get('value'))}
                      for t in _rows(q.get('terms')) if isinstance(t,dict)]
        ledger.append(row)
    boundaries=[{'name':_text(b.get('name')),'kind':_text(b.get('kind')),'mass_flow_kg_s':_num(b.get('mass_flow'))}
                for b in (_rows(s.get('boundaries')) if detailed else []) if isinstance(b,dict)]
    return {'converged':s.get('converged') if isinstance(s.get('converged'),bool) else None,
            'iterations':_num(s.get('iterations')),'cells':_num(s.get('cells')),
            'mass':{'native_aggregate':raw,'native_aggregate_matches_largest_relative':aggregate_matches,
                    'largest_relative':largest,'relative':_num(mass.get('relative')),
                    'imbalance_kg_s':_num(mass.get('imbalance')),'outflow_kg_s':_num(mass.get('outflow')),
                    'storage_kg_s':_num(mass.get('storage'))},
            'remediation':remediation,'boundaries':boundaries,'ledger':ledger,
            'balance_iteration':_num(last.get('iteration'))}

def result_audit(result,detailed=True):
    if not isinstance(result,dict) or not isinstance(result.get('solves'),list) or not result['solves']:return None
    s=result['solves'][-1]
    if not isinstance(s,dict):return None
    return {**solve_audit(s,detailed),'native_status':_text(result.get('status')),
            'native_exit_code':_num(result.get('exit_code')),
            'native_diagnostics':_rows(result.get('diagnostics')) if detailed else [],
            'native_limitations':_rows(result.get('limitations')) if detailed else [],
            'basis':'native saved result; last solve, not physical validation'}
