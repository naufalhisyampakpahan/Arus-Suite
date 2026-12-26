"""Read-only native FoehnCraft IF97 state/saturation wrapper (SI input and output)."""
from __future__ import annotations
import json,math,os,subprocess,time
from pathlib import Path

PAIRS={frozenset(('pressure','temperature')),frozenset(('pressure','enthalpy')),
       frozenset(('pressure','entropy')),frozenset(('pressure','quality')),
       frozenset(('temperature','quality')),frozenset(('pressure',)),frozenset(('temperature',))}
# Conservative exact boundary for native saturation queries: critical endpoint rejected by 2.3.0.
SAT_P_MIN=611.213
SAT_P_MAX=22_064_000.0
SAT_T_MIN=273.15
SAT_T_MAX=647.096
FIELDS=('pressure','temperature','density','specific_volume','enthalpy','internal_energy','entropy')

def _finite(x):
    if type(x) not in (int,float) or not math.isfinite(x):raise ValueError('Enter a finite numeric value in SI units')
    return float(x)

def _validate(d):
    if not isinstance(d,dict) or frozenset(d) not in PAIRS:
        raise ValueError('Choose exactly p,T / p,h / p,s / p,x / T,x / p only / T only')
    v={k:_finite(x) for k,x in d.items()}
    if 'pressure' in v and not 0<v['pressure']<=1e8:raise ValueError('Pressure must be absolute, above zero and at most 100 MPa')
    if 'temperature' in v and not SAT_T_MIN<=v['temperature']<=2273.15:raise ValueError('Temperature must be 273.15–2273.15 K')
    if v.get('temperature',0)>1073.15 and v.get('pressure',0)>5e7:raise ValueError('Above 1073.15 K, IF97 pressure limit is 50 MPa')
    if 'quality' in v and not 0<=v['quality']<=1:raise ValueError('Vapour quality x must be 0–1 (mass fraction)')
    if len(v)==1 or 'quality' in v:
        if 'pressure' in v and not SAT_P_MIN<=v['pressure']<SAT_P_MAX:raise ValueError('Saturation pressure must be 611.213 Pa to below 22.064 MPa')
        if 'temperature' in v and not SAT_T_MIN<=v['temperature']<SAT_T_MAX:raise ValueError('Saturation temperature must be 273.15 K to below 647.096 K')
    if 'enthalpy' in v and abs(v['enthalpy'])>1e8:raise ValueError('Enthalpy outside numerical guard; use J/kg')
    if 'entropy' in v and abs(v['entropy'])>1e6:raise ValueError('Entropy outside numerical guard; use J/(kg K)')
    return v

def _native(exe,v):
    p=Path(exe) if exe else None
    if p is None or not p.is_file():raise ValueError('Select the FoehnCraft executable first')
    # Fixed command/flags only; suppress inherited journal side effects.
    cmd=[str(p),'steam','--json','--quiet']+[f'--{k}={v[k]:.17g}' for k in ('pressure','temperature','enthalpy','entropy','quality') if k in v]
    env={k:x for k,x in os.environ.items() if k!='FOEHN_JOURNAL'}
    try:r=subprocess.run(cmd,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=5)
    except subprocess.TimeoutExpired:raise ValueError('Native steam query timed out') from None
    def bad(x):raise ValueError('Nonfinite native JSON')
    try:out=json.loads(r.stdout,parse_constant=bad)
    except (ValueError,TypeError):raise ValueError('Native steam output unavailable: '+(r.stderr or r.stdout)[-700:]) from None
    if r.returncode or out.get('format')=='foehncraft.error':
        msgs=[str(q.get('code',''))+': '+str(q.get('message','')) for q in out.get('diagnostics',[]) if isinstance(q,dict)]
        raise ValueError('FoehnCraft IF97: '+(' · '.join(msgs) if msgs else 'native query rejected'))
    if out.get('format')!='foehncraft.steam' or out.get('format_version')!='2.0' or out.get('standard')!='IAPWS-IF97':
        raise ValueError('Unsupported native steam result format')
    kind='saturation' if len(v)==1 else 'state';rr=out.get(kind)
    if not isinstance(rr,dict):raise ValueError('Native steam result lacks requested '+kind)
    def check_state(s):
        if not isinstance(s,dict) or not isinstance(s.get('phase'),str) or type(s.get('region')) is not int or not 1<=s['region']<=5:raise ValueError('Malformed native steam state')
        for k in FIELDS:_finite(s.get(k))
        if s['pressure']<=0 or s['temperature']<=0 or s['density']<=0 or s['specific_volume']<=0:raise ValueError('Invalid native steam state')
    if kind=='state':
        check_state(rr)
        if rr['phase']=='two-phase':
            check_state(rr.get('liquid'));check_state(rr.get('vapour'))
            if not 0<_finite(rr.get('quality'))<1:raise ValueError('Invalid native two-phase quality')
    else:
        for k in ('pressure','temperature','enthalpy_of_evaporation'):_finite(rr.get(k))
        check_state(rr.get('liquid'));check_state(rr.get('vapour'))
        if rr['enthalpy_of_evaporation']<=0:raise ValueError('Invalid latent heat in native saturation result')
    for k,value in v.items():
        if k in ('pressure','temperature','enthalpy','entropy','quality'):
            if not math.isclose(_finite(rr.get(k)),value,rel_tol=1e-7,abs_tol=1e-5):
                raise ValueError('Native steam output did not match requested '+k)
    return out

def steam_state(exe,d):
    v=_validate(d);out=_native(exe,v);warnings=[];quality_kind=None
    s=out.get('state')
    if s:
        if 'quality' in v or s.get('phase')=='two-phase':quality_kind='mass_fraction'
        elif s.get('quality') is not None:
            quality_kind='native_indicator';warnings.append('native_quality_indicator')
        else:quality_kind='unavailable'
        if 'pressure' in v and 'temperature' in v and SAT_P_MIN<=v['pressure']<SAT_P_MAX and v['temperature']<SAT_T_MAX:
            try:
                ts=_native(exe,{'pressure':v['pressure']})['saturation']['temperature']
                if abs(v['temperature']-ts)<=.02:warnings.append('near_saturation_pt')
            except ValueError:warnings.append('saturation_check_unavailable')
        if s.get('phase')=='two-phase':warnings.append('two_phase_properties_not_single_phase')
    return {'inputs_si':v,'native':out,'quality_kind':quality_kind,'warnings':warnings,
            'basis':'native FoehnCraft IF97; reference property calculation only, not a CFD phase-change model'}

def steam_saturation_table(exe,d):
    if not isinstance(d,dict) or set(d)!={'axis','start','end','count','spacing'}:raise ValueError('Choose saturation axis, range, count and spacing')
    axis,spacing,count=d['axis'],d['spacing'],d['count']
    if axis not in ('pressure','temperature') or spacing not in ('linear','log') or spacing=='log' and axis!='pressure':
        raise ValueError('Use pressure/temperature axis; logarithmic spacing only for absolute pressure')
    if type(count) is not int or not 2<=count<=24:raise ValueError('Choose 2–24 native saturation points')
    start,end=_finite(d['start']),_finite(d['end'])
    if end<=start:raise ValueError('End must exceed start')
    _validate({axis:start});_validate({axis:end})
    values=[(start+(end-start)*i/(count-1)) if spacing=='linear' else math.exp(math.log(start)+(math.log(end)-math.log(start))*i/(count-1)) for i in range(count)]
    values[0]=start;values[-1]=end
    rows=[];deadline=time.monotonic()+25
    for x in values:
        if time.monotonic()>deadline:raise ValueError('Native saturation table exceeded time budget')
        rows.append(_native(exe,{axis:x})['saturation'])
    return {'axis':axis,'spacing':spacing,'inputs_si':values,'rows':rows,'standard':'IAPWS-IF97',
            'basis':'each row directly evaluated by native FoehnCraft; lines between points are visual guides'}
