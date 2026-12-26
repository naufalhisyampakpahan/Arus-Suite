/* Read-only native IF97 explorer. UI units are convenient for process engineering;
 * API, raw JSON and all calculations remain in native SI. */
export function openSteamExplorer(o){
 const {$,L,esc,num,sci,field,select,btn,bind,api,csvDownload,back}=o,d=$('dialogContent'),dialog=$('dialog');
 let tab='state',mode='satp',seq=0,current=null;
 const fields={
  pressure:{label:L('Tekanan absolut (bar abs)','Absolute pressure (bar abs)'),initial:1,si:x=>x*1e5},
  temperature:{label:L('Temperatur (°C)','Temperature (°C)'),initial:150,si:x=>x+273.15},
  enthalpy:{label:'h (kJ/kg)',initial:2500,si:x=>x*1000},
  entropy:{label:'s (kJ/kg·K)',initial:6.5,si:x=>x*1000},
  quality:{label:L('Kualitas uap x (0–1)','Vapour quality x (0–1)'),initial:.4,si:x=>x}};
 const modes={pt:['pressure','temperature'],ph:['pressure','enthalpy'],ps:['pressure','entropy'],px:['pressure','quality'],tx:['temperature','quality'],satp:['pressure'],satt:['temperature']};
 const vals=Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.initial]));
 let tableAxis='pressure',tableStart=.1,tableEnd=10,tableCount=9,spacing='log';
 const phase=p=>({liquid:L('Cair','Liquid'),vapour:L('Uap','Vapour'),'two-phase':L('Dua fase','Two phase'),supercritical:L('Superkritis','Supercritical')})[p]||p;
 const warn=k=>({
  native_quality_indicator:L('Nilai x di luar dua fase adalah indikator native, bukan fraksi massa uap fisik.','Outside the two-phase region, native x is an indicator, not a physical vapour mass fraction.'),
  near_saturation_pt:L('p dan T hampir berimpit dengan saturasi. Pilih p–x atau T–x untuk menentukan fraksi uap; hasil PT dapat memilih satu cabang.','p and T lie near saturation. Use p–x or T–x to determine vapour fraction; the PT result may select one branch.'),
  saturation_check_unavailable:L('Perbandingan saturasi tidak tersedia dari engine untuk titik ini.','Native saturation comparison is unavailable for this point.'),
  two_phase_properties_not_single_phase:L('Campuran dua fase: Cp, μ, k campuran tidak diberikan sebagai satu nilai tunggal. Jangan memasukkannya sebagai properti CFD satu fase.','Two-phase mixture: single-valued mixture Cp, μ and k are not supplied. Do not use as single-phase CFD properties.')
 })[k]||k;
 const specs=[
 ['pressure','p (bar abs)',v=>v/1e5],['temperature','T (°C)',v=>v-273.15],['density','ρ (kg/m³)',v=>v],
 ['specific_volume','v (m³/kg)',v=>v],['enthalpy','h (kJ/kg)',v=>v/1000],['internal_energy','u (kJ/kg)',v=>v/1000],
 ['entropy','s (kJ/kg·K)',v=>v/1000],['specific_heat','Cp (kJ/kg·K)',v=>v/1000],['specific_heat_cv','Cv (kJ/kg·K)',v=>v/1000],
 ['speed_of_sound','w (m/s)',v=>v],['viscosity','μ (Pa·s)',v=>v],['conductivity','k (W/m·K)',v=>v],
 ['prandtl','Pr',v=>v],['surface_tension','σ (N/m)',v=>v],
 ['quality',L('x native (lihat catatan)','Native x (see note)'),v=>v],['void_fraction',L('Fraksi volume uap','Vapour void fraction'),v=>v]
 ];
 const fmt=(v,f=x=>x)=>Number.isFinite(v)?((Math.abs(f(v))>0&&Math.abs(f(v))<.0001)?sci(f(v)):num(f(v),6)):'—';
 const toRaw=(v,f)=>Number.isFinite(v)?f(v):'';
 function resetResult(){seq++;current=null;const out=$('steamResult');if(out)out.innerHTML='';for(const id of ['steamCSV','steamJSON'])if($(id))$(id).disabled=true}
 function stateRows(r){
  const n=r.native,s=n.state,sat=n.saturation;
  const primary=s||{},liq=s?.liquid||sat?.liquid||{},vap=s?.vapour||sat?.vapour||{};
  let rows=specs.map(([k,label,f])=>[label,toRaw(primary[k],f),toRaw(liq[k],f),toRaw(vap[k],f)]);
  if(sat)rows.unshift(['h_fg (kJ/kg)',sat.enthalpy_of_evaporation/1000,'','']);
  for(const [k,v] of Object.entries(s?.mixture_viscosity||{}))rows.push(['μ '+k+' (Pa·s)',v,'','']);
  return rows;
 }
 function stateDisplay(r){
  const n=r.native,s=n.state,sat=n.saturation,liq=s?.liquid||sat?.liquid,vap=s?.vapour||sat?.vapour;
  let html='<div class="steam-state-card"><strong>'+(s?esc(phase(s.phase))+' · '+L('Region','Region')+' '+s.region:L('GARIS SATURASI','SATURATION LINE'))+'</strong><small>'+fmt((s||sat).pressure,x=>x/1e5)+' bar abs · '+fmt((s||sat).temperature,x=>x-273.15)+' °C</small>'+(sat?'<strong>h_fg = '+fmt(sat.enthalpy_of_evaporation,x=>x/1000)+' kJ/kg</strong>':'')+'</div>';
  if(s&&r.quality_kind==='mass_fraction')html+='<p class="subtle">'+L('Fraksi massa uap x = ','Vapour mass fraction x = ')+fmt(s.quality)+'</p>';
  if(r.warnings.length)html+=r.warnings.map(x=>'<p class="'+(x==='native_quality_indicator'?'subtle':'warn')+'">'+esc(warn(x))+'</p>').join('');
  html+='<table class="table steam-table"><tr><th>'+L('Properti','Property')+'</th>'+(s?'<th>'+L('Keadaan','State')+'</th>':'')+(liq?'<th>'+L('Cair jenuh','Sat. liquid')+'</th>':'')+(vap?'<th>'+L('Uap jenuh','Sat. vapour')+'</th>':'')+'</tr>'+specs.map(([k,label,f])=>'<tr><td>'+esc(label)+'</td>'+(s?'<td>'+fmt(s[k],f)+'</td>':'')+(liq?'<td>'+fmt(liq[k],f)+'</td>':'')+(vap?'<td>'+fmt(vap[k],f)+'</td>':'')+'</tr>').join('')+'</table>';
  if(s?.mixture_viscosity)html+='<h3>'+L('Model viskositas campuran native','Native mixture viscosity models')+'</h3>'+Object.entries(s.mixture_viscosity).map(([k,v])=>'<div class="metric"><span>'+esc(k)+'</span><strong>'+fmt(v)+' Pa·s</strong></div>').join('');
  return html+'<p class="subtle">'+L('— = properti tidak dilaporkan / tidak terdefinisi. JSON mempertahankan angka dan unit SI asli.','— = property unreported or undefined. JSON preserves original SI values.')+'</p>'
 }
 const tableColumns=[
 ['pressure_bar_abs', 'p (bar abs)',r=>r.pressure/1e5],['temperature_C','T (°C)',r=>r.temperature-273.15],
 ['h_f_kJ_kg','h_f (kJ/kg)',r=>r.liquid.enthalpy/1000],['h_g_kJ_kg','h_g (kJ/kg)',r=>r.vapour.enthalpy/1000],
 ['h_fg_kJ_kg','h_fg (kJ/kg)',r=>r.enthalpy_of_evaporation/1000],
 ['s_f_kJ_kgK','s_f (kJ/kg·K)',r=>r.liquid.entropy/1000],['s_g_kJ_kgK','s_g (kJ/kg·K)',r=>r.vapour.entropy/1000],
 ['rho_f_kg_m3','ρ_f (kg/m³)',r=>r.liquid.density],['rho_g_kg_m3','ρ_g (kg/m³)',r=>r.vapour.density]
 ];
 function chart(rows){
  const pts=rows.flatMap(r=>[[r.liquid.enthalpy/1000,r.temperature-273.15],[r.vapour.enthalpy/1000,r.temperature-273.15]]);
  const lo=Math.min(...pts.map(x=>x[0])),hi=Math.max(...pts.map(x=>x[0])),t0=Math.min(...pts.map(x=>x[1])),t1=Math.max(...pts.map(x=>x[1]));
  const x=h=>58+310*(h-lo)/(hi-lo||1),y=t=>156-130*(t-t0)/(t1-t0||1);
  const xy=(r,k)=>[x(r[k].enthalpy/1000),y(r.temperature-273.15)];
  const plot=(k,color)=>'<polyline points="'+rows.map(r=>xy(r,k).join(',')).join(' ')+'" stroke="'+color+'" stroke-width="2.2" fill="none"/>'+rows.map(r=>'<circle cx="'+xy(r,k)[0]+'" cy="'+xy(r,k)[1]+'" r="2.7" fill="'+color+'"/>').join('');
  return '<div class="steam-chart"><svg viewBox="0 0 410 193" role="img" aria-label="'+L('Diagram saturasi T–h, titik asli IF97','T–h saturation chart, native IF97 points')+'"><path d="M58 26 V156 H368" stroke="#9eb6c7" fill="none"/><g fill="#e1edf1" font-size="10"><text x="5" y="33">'+num(t1,1)+'°C</text><text x="5" y="157">'+num(t0,1)+'°C</text><text x="56" y="170">'+num(lo,0)+'</text><text x="367" y="170" text-anchor="end">'+num(hi,0)+'</text><text x="211" y="186" text-anchor="middle">h (kJ/kg)</text></g>'+plot('liquid','#70dcdf')+plot('vapour','#ffbc5c')+'</svg><p><b style="color:#70dcdf">● '+L('Cair jenuh','Sat. liquid')+'</b> <b style="color:#ffbc5c">● '+L('Uap jenuh','Sat. vapour')+'</b><br><small>'+L('Titik dihitung native; garis hanya panduan visual.','Points are native calculations; lines are visual guides.')+'</small></p></div>';
 }
 function tableDisplay(r){
  return '<h3>'+L('Diagram T–h & tabel saturasi','T–h saturation diagram and table')+'</h3><div class="steam-table-layout">'+chart(r.rows)+'<div class="steam-table-scroll"><table class="table steam-table"><tr>'+tableColumns.map(c=>'<th>'+esc(c[1])+'</th>').join('')+'</tr>'+r.rows.map(row=>'<tr>'+tableColumns.map(c=>'<td>'+fmt(c[2](row))+'</td>').join('')+'</tr>').join('')+'</table><p class="subtle">'+L('Geser tabel untuk properti lain.','Scroll table for more properties.')+'</p></div></div><p class="subtle">'+L('f = cair jenuh; g = uap jenuh; fg = kalor penguapan. Diagram hanya rentang terpilih.','f = saturated liquid; g = saturated vapour; fg = latent heat. Diagram covers the selected range only.')+'</p>'
 }
 function validate(){
  let error='';
  if(tab==='state'){
   const keys=modes[mode];
   if(keys.some(k=>!$('steam_'+k).value.trim()||!Number.isFinite(+$('steam_'+k).value)))error=L('Isi semua angka yang diperlukan.','Enter all required numbers.');
   else{
    const v=Object.fromEntries(keys.map(k=>[k,+$('steam_'+k).value]));
    if('pressure' in v&&!(v.pressure>0&&v.pressure<=1000))error=L('Tekanan absolut >0 hingga 1000 bar.','Absolute pressure >0 to 1000 bar.');
    else if('temperature' in v&&!(v.temperature>=0&&v.temperature<=2000))error=L('Temperatur 0–2000 °C.','Temperature 0–2000 °C.');
    else if('quality' in v&&!(v.quality>=0&&v.quality<=1))error=L('Kualitas x harus antara 0 dan 1.','Quality x must be between 0 and 1.');
    else if((keys.length===1||'quality' in v)&&'pressure' in v&&!(v.pressure>=.00611213&&v.pressure<220.64))error=L('Saturasi: tekanan ≥0,00611213 dan <220,64 bar abs.','Saturation: pressure ≥0.00611213 and <220.64 bar abs.');
    else if((keys.length===1||'quality' in v)&&'temperature' in v&&v.temperature>=373.946)error=L('Saturasi harus di bawah 373,946 °C.','Saturation must be below 373.946 °C.');
    else if(v.temperature>800&&v.pressure>500)error=L('Di atas 800 °C, tekanan maksimum 500 bar abs.','Above 800 °C, max pressure is 500 bar abs.');
   }
  }else{
   let els=['steamStart','steamEnd','steamCount'].map(id=>$(id)),[a,b,c]=els.map(x=>+x.value);
   if(els.some(e=>!e.value.trim()||!Number.isFinite(+e.value))||b<=a||!Number.isInteger(c)||c<2||c>24)error=L('Masukkan rentang naik dan 2–24 titik bulat.','Enter increasing bounds and 2–24 integer points.');
   else if(tableAxis==='pressure'&&(a<.00611213||b>=220.64))error=L('Saturasi: tekanan ≥0,00611213 dan <220,64 bar abs.','Saturation: pressure ≥0.00611213 and <220.64 bar abs.');
   else if(tableAxis==='temperature'&&(a<0||b>=373.946))error=L('Saturasi: 0 hingga <373,946 °C.','Saturation: 0 to <373.946 °C.');
  }
  $('steamRun').disabled=!!error;$('steamHint').textContent=error||L('Perhitungan langsung oleh FoehnCraft. Kasus CFD tidak diubah.','Direct FoehnCraft computation. CFD case is unchanged.');
  return !error;
 }
 function renderControls(){
  resetResult();let h=$('steamInputs');
  if(tab==='state'){
   h.innerHTML=select(L('Pasangan properti','Property pair'),'steamMode',[['pt','p–T'],['ph','p–h'],['ps','p–s'],['px','p–x'],['tx','T–x'],['satp',L('Saturasi dari p','Saturation from p')],['satt',L('Saturasi dari T','Saturation from T')]],mode)+
    '<div class="steam-input-grid">'+modes[mode].map(k=>field(fields[k].label,'steam_'+k,vals[k],'number','step="any"')).join('')+'</div>';
   $('steamMode').onchange=()=>{mode=$('steamMode').value;renderControls()};
   modes[mode].forEach(k=>{$('steam_'+k).oninput=()=>{vals[k]=$('steam_'+k).value;resetResult();validate()}});
  }else{
   let unit=tableAxis==='pressure'?'bar abs':'°C';
   h.innerHTML='<div class="steam-input-grid">'+select(L('Sumbu tabel','Table axis'),'steamAxis',[['pressure',L('Tekanan absolut','Absolute pressure')],['temperature',L('Temperatur','Temperature')]],tableAxis)+select(L('Spasi titik','Point spacing'),'steamSpacing',tableAxis==='pressure'?[['linear','Linear'],['log','Log']]:[['linear','Linear']],spacing)+'</div>'+
   '<div class="steam-input-grid">'+field(L('Awal','Start')+' ('+unit+')','steamStart',tableStart,'number','step="any"')+field(L('Akhir','End')+' ('+unit+')','steamEnd',tableEnd,'number','step="any"')+field(L('Jumlah titik','Points'),'steamCount',tableCount,'number','step="1" min="2" max="24"')+'</div>';
   $('steamAxis').onchange=()=>{tableAxis=$('steamAxis').value;tableStart=tableAxis==='pressure'?.1:40;tableEnd=tableAxis==='pressure'?10:180;spacing=tableAxis==='pressure'?'log':'linear';renderControls()};
   for(const [id,key] of [['steamStart','start'],['steamEnd','end'],['steamCount','count'],['steamSpacing','spacing']])$(id).oninput=()=>{let v=$(id).value;if(key==='start')tableStart=v;if(key==='end')tableEnd=v;if(key==='count')tableCount=v;if(key==='spacing')spacing=v;resetResult();validate()};
  }
  validate()
 }
 async function run(){
  if(!validate())return;
  const ticket=++seq;$('steamRun').disabled=true;$('steamResult').innerHTML='<p class="notice">'+L('Menghitung native…','Computing natively…')+'</p>';
  current=null;$('steamCSV').disabled=$('steamJSON').disabled=true;
  try{
   let result=tab==='state'?await api('flow/steam',Object.fromEntries(modes[mode].map(k=>[k,fields[k].si(+$('steam_'+k).value)]))):await api('flow/steam-table',{axis:tableAxis,start:fields[tableAxis].si(+$('steamStart').value),end:fields[tableAxis].si(+$('steamEnd').value),count:+$('steamCount').value,spacing:$('steamSpacing').value});
   if(ticket!==seq||!dialog.open||!$('steamResult'))return;
   current={tab,result};$('steamResult').innerHTML=tab==='state'?stateDisplay(result):tableDisplay(result);$('steamCSV').disabled=$('steamJSON').disabled=false;
  }catch(e){if(ticket===seq&&$('steamResult'))$('steamResult').innerHTML='<p class="warn">'+esc(L('Kondisi ditolak: ','State rejected: ')+e.message)+'</p>'}
  finally{if(ticket===seq&&$('steamRun'))validate()}
 }
 d.innerHTML='<h3>'+L('AIR & UAP · TABEL IF97 NATIVE','WATER & STEAM · NATIVE IF97')+'</h3><p class="subtle">'+L('Properti air murni dari solver asli, bukan setelan CFD atau model pendidihan. Tekanan absolut, bukan gauge.','Pure-water properties from the native solver, not CFD setup or a boiling model. Absolute pressure, not gauge.')+'</p><div class="flow-tabs"><button id="steamTabState" class="active">'+L('Keadaan','State')+'</button><button id="steamTabTable">'+L('Tabel saturasi','Saturation table')+'</button></div><div id="steamInputs"></div><p id="steamHint" class="subtle" role="status"></p><div class="steam-actions">'+btn(L('HITUNG NATIVE','NATIVE CALCULATE'),'steamRun','black')+btn('CSV','steamCSV','outline',true)+btn('JSON (SI)','steamJSON','outline',true)+(back?btn(L('KEMBALI MATERIAL','BACK TO MATERIAL'),'steamBack','outline'):'')+'</div><div id="steamResult" class="steam-results"></div>';
 bind('steamTabState',()=>{tab='state';$('steamTabState').classList.add('active');$('steamTabTable').classList.remove('active');renderControls()});
 bind('steamTabTable',()=>{tab='table';$('steamTabTable').classList.add('active');$('steamTabState').classList.remove('active');renderControls()});
 bind('steamRun',run);
 bind('steamCSV',()=>{if(!current)return;let r=current.result;if(current.tab==='state')csvDownload('Arus-IF97-state.csv',[['property_display_unit','state','saturated_liquid','saturated_vapour'],...stateRows(r)]);else csvDownload('Arus-IF97-saturation.csv',[tableColumns.map(x=>x[0]),...r.rows.map(row=>tableColumns.map(x=>x[2](row)))])});
 bind('steamJSON',()=>{if(!current)return;const url=URL.createObjectURL(new Blob([JSON.stringify(current.result,null,2)],{type:'application/json'}));let el=document.createElement('a');el.href=url;el.download='Arus-IF97-native-SI.json';el.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
 bind('steamBack',()=>{dialog.close();return back?.()});
 renderControls();if(!dialog.open)dialog.showModal();
}
