/* Interactive line/three-point circular arc sketch. Preview tessellation is visual only;
 * the actual geometry comes from OpenCascade's exact line and circular edges. */
const copy=v=>JSON.parse(JSON.stringify(v));
export const newCurve=()=>({mode:'curve',start:null,segments:[],closed:false,plane:'XY',offset:0,height:100,snap:5});
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function arcInfo(a,b,c){
 const ax=a[0],ay=a[1],bx=b[0],by=b[1],cx=c[0],cy=c[1];
 const det=2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by));if(Math.abs(det)<1e-8)return null;
 const aa=ax*ax+ay*ay,bb=bx*bx+by*by,cc=cx*cx+cy*cy;
 const center=[(aa*(by-cy)+bb*(cy-ay)+cc*(ay-by))/det,(aa*(cx-bx)+bb*(ax-cx)+cc*(bx-ax))/det],r=dist(a,center);
 const angle=p=>Math.atan2(p[1]-center[1],p[0]-center[0]),a0=angle(a),a1=angle(b),a2=angle(c),tau=2*Math.PI,ccw=(x,y)=>((y-x)%tau+tau)%tau;
 const sweep=ccw(a0,a1)<=ccw(a0,a2)?ccw(a0,a2):-ccw(a2,a0);
 return {center,r,a0,sweep};
}
function sample(a,s){
 if(s.kind==='line')return [s.end];
 if(s.kind==='bezier')return Array.from({length:48},(_,i)=>{let t=(i+1)/48,u=1-t;return [0,1].map(j=>u**3*a[j]+3*u*u*t*s.c1[j]+3*u*t*t*s.c2[j]+t**3*s.end[j])});
 const info=arcInfo(a,s.mid,s.end);if(!info)return [s.end];
 let n=Math.min(80,Math.max(12,Math.ceil(Math.abs(info.sweep)*18)));
 return Array.from({length:n},(_,i)=>{const t=info.a0+info.sweep*(i+1)/n;return [info.center[0]+info.r*Math.cos(t),info.center[1]+info.r*Math.sin(t)]});
}
function vertices(d){if(!d.start)return [];let points=[d.start],a=d.start;for(let s of d.segments){points.push(...sample(a,s));a=s.end}return points}
function area(d){const p=vertices(d);return Math.abs(p.reduce((sum,a,i)=>{let b=p[(i+1)%p.length];return sum+a[0]*b[1]-a[1]*b[0]},0))/2}
function badSegment(d){
 let a=d.start;
 for(let i=0;i<d.segments.length;i++){
  const s=d.segments[i],b=s.end;
  if(!a||dist(a,b)<1e-5||s.kind==='arc'&&(!arcInfo(a,s.mid,b)||Math.abs((s.mid[0]-a[0])*(b[1]-a[1])-(s.mid[1]-a[1])*(b[0]-a[0]))<1e-5)||s.kind==='bezier'&&(dist(a,s.c1)<1e-5||dist(b,s.c2)<1e-5))return i;
  a=b;
 }
 return -1;
}
const valid=(d)=>d.closed&&d.segments.length>=2&&badSegment(d)<0&&area(d)>=25&&d.height>=10&&d.height<=1000&&Number.isFinite(d.offset)&&Math.abs(d.offset)<=1000;
const bounded=p=>p.length===2&&p.every(x=>Number.isFinite(x)&&Math.abs(x)<=1000);
export function mountCurve(host,side,draft,options){
 const L=options.L,fmt=n=>Number(n.toFixed(3)).toLocaleString(options.lang==='en'?'en-US':'id-ID');
 let mode='line',pending=null,pending2=null,cursor=null,undo=[],redo=[],scale=2.2,pan=[0,0],w=1,h=1,drag=null,disposed=false,editIndex=-1,selected=null;
 const stash=(before=copy(draft))=>{undo.push(before);if(undo.length>100)undo.shift();redo=[]},last=()=>draft.segments.at(-1)?.end||draft.start;
 const resetPending=()=>{pending=null;pending2=null;editIndex=-1;selected=null};
 function handles(){
  if(!draft.start)return [];
  let result=[{i:-1,key:'start',p:draft.start}];
  draft.segments.forEach((s,i)=>{
   if(s.mid)result.push({i,key:'mid',p:s.mid});
   if(s.c1)result.push({i,key:'c1',p:s.c1},{i,key:'c2',p:s.c2});
   // A closed explicit final endpoint is shared with the start.
   if(!(draft.closed&&i===draft.segments.length-1&&dist(s.end,draft.start)<1e-5))result.push({i,key:'end',p:s.end});
  });return result
 }
 function moveHandle(h,p,initial){
  if(h.key==='start'){
   if(initial.closed&&dist(initial.segments.at(-1).end,initial.start)<1e-5)draft.segments.at(-1).end=p.slice();
   draft.start=p
  }else draft.segments[h.i][h.key]=p
 }
 host.className='centralbody dark sketch-host';
 host.innerHTML='<div class="sketch-toolbar curve-tools"><button id="curveEdit">↖ '+L('PILIH / GESER','SELECT / DRAG')+'</button><button id="curveLine">╱ '+L('GARIS','LINE')+'</button><button id="curveArc">⌒ '+L('ARC 3 TITIK','3-POINT ARC')+'</button><button id="curveBezier">∿ '+L('BÉZIER','BÉZIER')+'</button><button id="curveClose">'+L('TUTUP PROFIL','CLOSE PROFILE')+'</button><button id="curveUndo">↶ '+L('Urungkan','Undo')+'</button><button id="curveRedo">↷ '+L('Ulangi','Redo')+'</button><button id="curveClear">'+L('Hapus','Clear')+'</button><button id="curveFit">'+L('Pas','Fit')+'</button><button id="curveBuild" class="chosen">'+L('EKSTRUSI → 3D','EXTRUDE → 3D')+'</button></div><div class="sketch-canvas-wrap"><canvas id="curveCanvas" aria-label="Curved sketch"></canvas><div class="sketch-plane" id="curvePlaneBadge"></div><div id="curveHint" class="curve-hint"></div></div><div class="sketch-status" id="curveStatus"></div>';
 side.innerHTML='<h3>'+L('SKETSA KURVA PRESISI','PRECISION CURVE SKETCH')+'</h3><div class="notice">'+L('Mulai titik, tambah garis atau arc. Untuk arc: pilih titik tengah lalu akhir. Untuk Bézier: pilih dua kontrol lalu titik akhir. Tutup profil, lalu ekstrusi.','Start a point, add a line or arc. For arcs pick midpoint then endpoint; for Bézier pick two controls then endpoint. Close profile and extrude.')+'</div><label class="field"><span>'+L('Bidang','Plane')+'</span><select id="curvePlane"><option>XY</option><option>YZ</option><option>XZ</option></select></label><label class="field"><span>'+L('Offset bidang (mm)','Plane offset (mm)')+'</span><input id="curveOffset" type="number" step="any" min="-1000" max="1000"></label><label class="field"><span>'+L('Snap (mm)','Snap (mm)')+'</span><select id="curveSnap"><option>0</option><option>1</option><option>2</option><option>5</option><option>10</option></select></label><label class="field"><span>'+L('Tinggi ekstrusi (mm)','Extrusion height (mm)')+'</span><input id="curveHeight" type="number" min="10" max="1000" step="any"></label><div id="curveMeasure"></div><h4>'+L('KOORDINAT PRESISI','PRECISE COORDINATES')+'</h4><label class="field"><span>'+L('Titik akhir X, Y (mm)','Endpoint X, Y (mm)')+'</span><input id="curveEnd" value="0, 0"></label><label class="field"><span>'+L('Titik tengah arc / kontrol 1','Arc midpoint / control 1')+'</span><input id="curveMid" value="0, 20"></label><label class="field"><span>'+L('Kontrol 2 Bézier (mm)','Bézier control 2 (mm)')+'</span><input id="curveCtrl2" value="40, 20"></label><button id="curveAdd">'+L('TAMBAH / EDIT SEGMEN','ADD / EDIT SEGMENT')+'</button><button id="curveNewSegment" class="outline">'+L('SEGMEN BARU','NEW SEGMENT')+'</button><h4>'+L('URUTAN SEGMEN','SEGMENT LIST')+'</h4><div id="curveList"></div><button id="curveSave" class="outline">'+L('SIMPAN SKETSA TERTUTUP','SAVE CLOSED SKETCH')+'</button><button id="curveBack" class="outline">'+L('KEMBALI KE MODEL','BACK TO MODEL')+'</button>';
 const $=id=>document.getElementById(id),canvas=$('curveCanvas'),ctx=canvas.getContext('2d'),sc=p=>[w/2+pan[0]+p[0]*scale,h/2+pan[1]-p[1]*scale];
 const map=e=>{let b=canvas.getBoundingClientRect(),p=[(e.clientX-b.left-w/2-pan[0])/scale,-(e.clientY-b.top-h/2-pan[1])/scale];if(draft.snap>0)p=p.map(v=>Math.round(v/draft.snap)*draft.snap);return p.map(v=>Math.max(-1000,Math.min(1000,+v.toFixed(3))))};
 function line(a,b,color,width=1){ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=width;ctx.moveTo(...sc(a));ctx.lineTo(...sc(b));ctx.stroke()}
 function draw(){
  if(disposed)return;
  ctx.fillStyle='#132934';ctx.fillRect(0,0,w,h);let step=10;while(step*scale<16)step*=2;
  let x0=(-w/2-pan[0])/scale,x1=(w/2-pan[0])/scale,y0=(-h/2+pan[1])/scale,y1=(h/2+pan[1])/scale;
  for(let x=Math.floor(x0/step)*step;x<x1;x+=step)line([x,y0],[x,y1],x===0?'#6eaa91':'#2e4654');
  for(let y=Math.floor(y0/step)*step;y<y1;y+=step)line([x0,y],[x1,y],y===0?'#a96c59':'#2e4654');
  const p=vertices(draft);if(p.length){ctx.beginPath();ctx.moveTo(...sc(p[0]));p.slice(1).forEach(q=>ctx.lineTo(...sc(q)));if(draft.closed){ctx.closePath();ctx.fillStyle='#3cbaad25';ctx.fill()}ctx.lineWidth=2.5;ctx.strokeStyle=draft.closed?'#64e1cb':'#ffce61';ctx.stroke()}
  let a=draft.start;
  for(let s of draft.segments){
   if(s.kind==='bezier'){line(a,s.c1,'#82a6bd',1);line(s.end,s.c2,'#82a6bd',1)}
   a=s.end;
  }
  const invalid=badSegment(draft);
  if(invalid>=0){const s=draft.segments[invalid],a=draft.segments[invalid-1]?.end||draft.start;line(a,s.end,'#ff7373',3);if(s.mid)line(a,s.mid,'#ff7373',2)}
  for(let q of handles()){let [x,y]=sc(q.p),active=selected?.i===q.i&&selected?.key===q.key;ctx.beginPath();ctx.arc(x,y,active?6:4,0,Math.PI*2);ctx.fillStyle=active?'#ffdc63':q.key==='mid'||q.key==='c1'||q.key==='c2'?'#91b9ff':'#e6fffa';ctx.fill();ctx.strokeStyle='#14313b';ctx.stroke()}
  if(last()&&cursor&&!draft.closed&&mode!=='edit'){
   let points=mode==='arc'&&pending?sample(last(),{kind:'arc',mid:pending,end:cursor}):mode==='bezier'&&pending&&pending2?sample(last(),{kind:'bezier',c1:pending,c2:pending2,end:cursor}):[cursor];ctx.beginPath();ctx.moveTo(...sc(last()));points.forEach(p=>ctx.lineTo(...sc(p)));ctx.setLineDash([5,4]);ctx.strokeStyle='#f9c95c';ctx.lineWidth=1.5;ctx.stroke();ctx.setLineDash([]);
  }
 }
 function sync(){let ok=valid(draft),invalid=badSegment(draft);$('curveEdit').classList.toggle('chosen',mode==='edit');$('curveLine').classList.toggle('chosen',mode==='line');$('curveArc').classList.toggle('chosen',mode==='arc');$('curveBezier').classList.toggle('chosen',mode==='bezier');$('curvePlane').value=draft.plane;$('curveOffset').value=draft.offset;$('curveSnap').value=draft.snap;$('curveHeight').value=draft.height;$('curvePlaneBadge').textContent=draft.plane+' / '+draft.offset+' mm';
  $('curveClose').disabled=draft.closed||draft.segments.length<2;$('curveBuild').disabled=!ok||!options.cadAvailable;$('curveSave').disabled=!ok;$('curveUndo').disabled=!undo.length;$('curveRedo').disabled=!redo.length;
  $('curveStatus').textContent=(invalid>=0?L('SEGMEN TIDAK VALID','INVALID SEGMENT'):draft.closed?L('PROFIL TERTUTUP','CLOSED PROFILE'):L('PROFIL TERBUKA','OPEN PROFILE'))+' · '+draft.segments.length+' '+L('segmen','segments')+' · '+L('Luas visual ~','Visual area ~')+fmt(area(draft))+' mm²'+(selected?' · XY '+selected.p.map(fmt).join(', ')+' mm':'');
  $('curveHint').textContent=mode==='edit'?L('Seret pegangan putih / biru untuk mengedit titik atau kontrol; Ctrl+Z / Ctrl+Y untuk riwayat.','Drag white / blue handles to edit points or controls; Ctrl+Z / Ctrl+Y for history.'):!draft.start?L('Klik titik awal','Click start point'):draft.closed?L('Profil tertutup: seret pegangan, ekstrusi atau undurkan','Closed profile: drag handles, extrude or undo'):mode==='arc'?(pending?L('Klik titik akhir arc','Click arc end'):L('Klik titik tengah arc','Click arc midpoint')):mode==='bezier'?(!pending?L('Klik kontrol 1','Click control 1'):!pending2?L('Klik kontrol 2','Click control 2'):L('Klik akhir Bézier','Click Bézier endpoint')):L('Klik titik akhir garis','Click line endpoint');
  $('curveMeasure').textContent=invalid>=0?L('Segmen '+(invalid+1)+' tidak valid: titik berimpit atau arc segaris. Geser pegangan atau undurkan.','Segment '+(invalid+1)+' is invalid: coincident points or collinear arc. Move a handle or undo.'):L('Luas ini estimasi preview. Kernel CAD menghitung luas/volume eksak.','Preview area is approximate. CAD kernel computes exact area/volume.');
  const reason=invalid>=0?$('curveMeasure').textContent:!draft.closed?L('Tutup profil terlebih dahulu.','Close the profile first.'):draft.segments.length<2||area(draft)<25?L('Perlu minimal dua segmen dan luas 25 mm².','At least two segments and area 25 mm² required.'):!ok?L('Tinggi harus 10–1000 mm dan offset dalam ±1000 mm.','Height must be 10–1000 mm and offset within ±1000 mm.'):'';
  $('curveBuild').title=reason||(!options.cadAvailable?L('Kernel CAD belum tersedia atau operasi aktif.','CAD kernel unavailable or operation active.'):'');
  $('curveSave').title=reason;
  $('curveUndo').title=undo.length?'':L('Belum ada perubahan yang dapat diurungkan.','No changes to undo.');
  $('curveRedo').title=redo.length?'':L('Belum ada perubahan yang dapat diulang.','No changes to redo.');
  $('curveMid').disabled=mode==='line'||mode==='edit';$('curveAdd').disabled=mode==='edit';$('curveCtrl2').disabled=mode!=='bezier';$('curveList').innerHTML=draft.segments.map((s,i)=>'<button class="outline curve-row" data-curve-edit="'+i+'">'+String(i+1).padStart(2,'0')+' · '+(s.kind==='arc'?'⌒':s.kind==='bezier'?'∿':'╱')+' '+s.end.map(fmt).join(', ')+'</button>').join('');
  document.querySelectorAll('[data-curve-edit]').forEach(e=>e.onclick=()=>{editIndex=+e.dataset.curveEdit;let seg=draft.segments[editIndex];mode=seg.kind;$('curveEnd').value=seg.end.join(', ');$('curveMid').value=(seg.mid||seg.c1)?.join(', ')||'0, 0';$('curveCtrl2').value=seg.c2?.join(', ')||'0, 0';sync()});
  draw()
 }
 function append(p,mid=null,controls=null){
  if(!bounded(p)||mid&&!bounded(mid)||controls&&controls.some(q=>!bounded(q)))throw Error(L('Koordinat harus ±1000 mm','Coordinates must stay within ±1000 mm'));
  if(!draft.start){stash();draft.start=p;sync();return}
  if(draft.closed&&editIndex<0)throw Error(L('Urungkan penutupan sebelum menambah segmen.','Undo closure before appending.'));
  if(draft.segments.length>=32&&editIndex<0)throw Error(L('Batas 32 segmen','32-segment limit'));
  let a=editIndex>=0?(draft.segments[editIndex-1]?.end||draft.start):last();
  if(dist(a,p)<1e-5||mid&&!arcInfo(a,mid,p))throw Error(L('Titik akhir tidak boleh sama; arc membutuhkan tiga titik tidak segaris.','Endpoints must differ; arc needs three non-collinear points.'));
  stash();let seg={kind:controls?'bezier':mid?'arc':'line',end:p,...(controls?{c1:controls[0],c2:controls[1]}:mid?{mid}:{})};if(editIndex>=0){draft.segments[editIndex]=seg;editIndex=-1}else draft.segments.push(seg);pending=null;pending2=null;sync();
 }
 function run(f){try{f()}catch(e){options.error(e)}}
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.onpointerdown=e=>{
  if(e.button===1||e.button===2){drag={kind:'pan',x:e.clientX,y:e.clientY,pan:pan.slice()};canvas.setPointerCapture(e.pointerId);return}
  if(e.button!==0)return;
  if(mode==='edit'||draft.closed){
   const b=canvas.getBoundingClientRect(),q=[e.clientX-b.left,e.clientY-b.top];
   let h=null,best=12;for(let candidate of handles()){const d=dist(q,sc(candidate.p));if(d<best){best=d;h=candidate}}
   selected=h;
   if(h){drag={kind:'handle',h,before:copy(draft),x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId)}
   draw();return
  }
  run(()=>{editIndex=-1;let p=map(e);if(!draft.start||mode==='line')append(p);else if(!pending){pending=p;sync()}else if(mode==='bezier'&&!pending2){pending2=p;sync()}else if(mode==='bezier')append(p,null,[pending,pending2]);else append(p,pending)})
 };
 canvas.onpointermove=e=>{cursor=map(e);if(drag?.kind==='pan'){pan=[drag.pan[0]+e.clientX-drag.x,drag.pan[1]+e.clientY-drag.y]}else if(drag?.kind==='handle'&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>2){moveHandle(drag.h,cursor,drag.before);selected={...drag.h,p:cursor};sync();return}draw()};
 canvas.onpointerup=()=>{if(drag?.kind==='handle'&&JSON.stringify(drag.before)!==JSON.stringify(draft))stash(drag.before);drag=null;sync()};
 canvas.onpointercancel=()=>{if(drag?.kind==='handle')Object.assign(draft,drag.before);drag=null;selected=null;sync()};
 canvas.onwheel=e=>{e.preventDefault();const b=canvas.getBoundingClientRect(),p=map(e);scale=Math.max(.2,Math.min(16,scale*Math.exp(-e.deltaY*.001)));pan=[e.clientX-b.left-w/2-p[0]*scale,e.clientY-b.top-h/2+p[1]*scale];draw()};
 $('curveEdit').onclick=()=>{mode='edit';resetPending();sync()};$('curveLine').onclick=()=>{mode='line';resetPending();sync()};
 $('curveArc').onclick=()=>{mode='arc';pending=null;pending2=null;editIndex=-1;sync()};$('curveBezier').onclick=()=>{mode='bezier';pending=null;pending2=null;editIndex=-1;sync()};
 $('curveClose').onclick=()=>{if(draft.segments.length>=2){stash();draft.closed=true;pending=null;sync()}};
 function undoAction(){if(drag||!undo.length)return;redo.push(copy(draft));Object.assign(draft,undo.pop());resetPending();sync()}
 function redoAction(){if(drag||!redo.length)return;undo.push(copy(draft));Object.assign(draft,redo.pop());resetPending();sync()}
 $('curveUndo').onclick=undoAction;$('curveRedo').onclick=redoAction;
 function keyHandler(e){if(disposed||e.target.closest('input,textarea,select,[contenteditable]'))return;if(e.ctrlKey||e.metaKey){if(e.key.toLowerCase()==='z'){e.preventDefault();e.shiftKey?redoAction():undoAction()}else if(e.key.toLowerCase()==='y'){e.preventDefault();redoAction()}}}
 document.addEventListener('keydown',keyHandler);
 $('curveClear').onclick=()=>{stash();Object.assign(draft,newCurve(),{plane:draft.plane,offset:draft.offset,height:draft.height,snap:draft.snap});resetPending();sync();fit()};
 function fit(){let ps=vertices(draft);if(!ps.length){scale=2.2;pan=[0,0]}else{let lo=[Math.min(...ps.map(p=>p[0])),Math.min(...ps.map(p=>p[1]))],hi=[Math.max(...ps.map(p=>p[0])),Math.max(...ps.map(p=>p[1]))];scale=Math.max(.2,Math.min(12,(w-100)/Math.max(1,hi[0]-lo[0]),(h-100)/Math.max(1,hi[1]-lo[1])));pan=[-(lo[0]+hi[0])/2*scale,(lo[1]+hi[1])/2*scale]}draw()}
 $('curveFit').onclick=fit;
 $('curvePlane').onchange=()=>{stash();draft.plane=$('curvePlane').value;sync()};
 $('curveOffset').onchange=()=>{stash();draft.offset=+$('curveOffset').value;sync()};
 $('curveHeight').onchange=()=>{stash();draft.height=+$('curveHeight').value;sync()};
 $('curveSnap').onchange=()=>{draft.snap=+$('curveSnap').value;sync()};
 function parse(id){let v=$(id).value.split(',').map(x=>x.trim());if(v.length!==2||v.some(x=>!x||!Number.isFinite(+x)))throw Error(L('Isi dua angka XY dengan koma.','Enter two XY numbers separated by comma.'));return v.map(Number)}
 $('curveAdd').onclick=()=>run(()=>append(parse('curveEnd'),draft.start&&mode==='arc'?parse('curveMid'):null,draft.start&&mode==='bezier'?[parse('curveMid'),parse('curveCtrl2')]:null));
 $('curveNewSegment').onclick=()=>{editIndex=-1;pending=null;sync()};
 $('curveBuild').onclick=()=>{if(valid(draft))options.build(copy(draft)).catch(options.error)};
 $('curveSave').onclick=()=>{if(valid(draft))options.save(copy(draft)).catch(options.error)};
 $('curveBack').onclick=options.back;
 const resize=()=>{let b=canvas.parentElement.getBoundingClientRect(),dpr=Math.min(window.devicePixelRatio,1.5);w=Math.max(1,b.width);h=Math.max(1,b.height);canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()};
 let ro=new ResizeObserver(resize);ro.observe(canvas.parentElement);resize();sync();if(draft.start)fit();
 return ()=>{disposed=true;document.removeEventListener('keydown',keyHandler);ro.disconnect()}
}

// Human-oriented create tools for exact ellipse and capsule/slot solids.
export function mountPrimitive(host,side,draft,options){
 const L=options.L,slot=draft.shape==='slot_extrude';
 let w=1,h=1,zoom=2.2,step=draft.drawStep||0,cursor=null,phase=0,disposed=false;
 host.className='centralbody dark sketch-host';
 host.innerHTML='<div class="sketch-toolbar"><button id="primRedraw">'+L('GAMBAR ULANG','REDRAW')+'</button><button id="primFit">'+L('PAS','FIT')+'</button><button id="primExtrude" class="chosen">'+L('EKSTRUSI → 3D','EXTRUDE → 3D')+'</button></div><div class="sketch-canvas-wrap"><canvas id="primCanvas" aria-label="Primitive CAD sketch"></canvas><div class="sketch-plane" id="primBadge"></div><div class="curve-hint" id="primHint"></div></div><div id="primStatus" class="sketch-status"></div>';
 const num=(id,label,v,extra='step="any"')=>'<label class="field"><span>'+label+'</span><input id="'+id+'" type="number" '+extra+' value="'+v+'"></label>';
 side.innerHTML='<h3>'+(slot?L('SLOT / PROFIL KAPSUL','SLOT / CAPSULE PROFILE'):L('ELLIPSE','ELLIPSE'))+'</h3><div class="notice">'+(slot?L('Klik pusat → arah dan setengah panjang → lebar. Atau ubah angka presisi untuk melihat bentuk.','Click centre → direction and half length → width. Or edit precise values to see the shape.'):L('Klik pusat → radius X → radius Y. Atau ubah angka presisi untuk melihat bentuk.','Click centre → X radius → Y radius. Or edit precise values to see the shape.'))+'</div><label class="field"><span>'+L('Bidang sketsa','Sketch plane')+'</span><select id="primPlane"><option>XY</option><option>YZ</option><option>XZ</option></select></label>'+num('primX','X (mm)',draft.cx)+num('primY','Y (mm)',draft.cy)+(slot?num('primLength',L('Panjang total (mm)','Overall length (mm)'),draft.length)+num('primWidth',L('Lebar (mm)','Width (mm)'),draft.width)+num('primAngle',L('Sudut (°)','Angle (°)'),draft.angle):num('primRX','Rx (mm)',draft.rx)+num('primRY','Ry (mm)',draft.ry))+num('primHeight',L('Tinggi ekstrusi (mm)','Extrusion height (mm)'),draft.height)+num('primOffset','Offset (mm)',draft.offset)+'<div class="notice" id="primArea"></div><button id="primBuildBottom" class="black">'+L('BUAT SOLID ASLI','BUILD REAL SOLID')+'</button><button id="primBack" class="outline">'+L('KEMBALI','BACK')+'</button>';
 const $=id=>document.getElementById(id),canvas=$('primCanvas'),ctx=canvas.getContext('2d'),screen=p=>[w/2+p[0]*zoom,h/2-p[1]*zoom];
 function map(e){let b=canvas.getBoundingClientRect();return [(e.clientX-b.left-w/2)/zoom,-(e.clientY-b.top-h/2)/zoom].map(v=>Math.round(v))}
 function valid(){return [draft.cx,draft.cy,draft.height,draft.offset].every(Number.isFinite)&&Math.abs(draft.cx)<=1000&&Math.abs(draft.cy)<=1000&&draft.height>=10&&draft.height<=1000&&Math.abs(draft.offset)<=1000&&(slot?Number.isFinite(draft.angle)&&draft.length>=6&&draft.length<=1000&&draft.width>=3&&draft.width<draft.length&&Math.abs(draft.cx)+draft.length/2<=1000&&Math.abs(draft.cy)+draft.length/2<=1000:draft.rx>=3&&draft.rx<=500&&draft.ry>=3&&draft.ry<=500&&Math.abs(draft.cx)+draft.rx<=1000&&Math.abs(draft.cy)+draft.ry<=1000)}
 function draw(){
  if(disposed)return;ctx.fillStyle='#142735';ctx.fillRect(0,0,w,h);let g=10;while(g*zoom<16)g*=2;let [ox,oy]=screen([0,0]);ctx.strokeStyle='#2d4554';ctx.lineWidth=1;
  for(let x=ox% (g*zoom);x<w;x+=g*zoom){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke()}
  for(let y=oy%(g*zoom);y<h;y+=g*zoom){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke()}
  ctx.strokeStyle='#61a98b';ctx.beginPath();ctx.moveTo(ox,0);ctx.lineTo(ox,h);ctx.stroke();ctx.strokeStyle='#af6964';ctx.beginPath();ctx.moveTo(0,oy);ctx.lineTo(w,oy);ctx.stroke();
  if(!valid())return;
  const [x,y]=screen([draft.cx,draft.cy]);ctx.save();ctx.translate(x,y);ctx.beginPath();
  if(slot){ctx.rotate(-draft.angle*Math.PI/180);const r=draft.width/2*zoom,a=(draft.length-draft.width)/2*zoom;ctx.moveTo(-a,-r);ctx.lineTo(a,-r);ctx.arc(a,0,r,-Math.PI/2,Math.PI/2);ctx.lineTo(-a,r);ctx.arc(-a,0,r,Math.PI/2,Math.PI*1.5);ctx.closePath()}
  else ctx.ellipse(0,0,draft.rx*zoom,draft.ry*zoom,0,0,Math.PI*2);
  ctx.fillStyle='#3ebaaa33';ctx.fill();ctx.strokeStyle='#75e4d0';ctx.lineWidth=2.5;ctx.stroke();
  ctx.fillStyle='#f5cf64';ctx.beginPath();ctx.arc(0,0,4,0,Math.PI*2);ctx.fill();ctx.restore();
  if(cursor){let [a,b]=screen(cursor);ctx.strokeStyle='#e7d467';ctx.beginPath();ctx.moveTo(a-8,b);ctx.lineTo(a+8,b);ctx.moveTo(a,b-8);ctx.lineTo(a,b+8);ctx.stroke()}
 }
 function sync(){for(let [id,k] of [['primX','cx'],['primY','cy'],['primHeight','height'],['primOffset','offset'],['primRX','rx'],['primRY','ry'],['primLength','length'],['primWidth','width'],['primAngle','angle']])if($(id))$(id).value=draft[k];$('primPlane').value=draft.plane;
  const ok=valid(),a=slot?(draft.length-draft.width)*draft.width+Math.PI*(draft.width/2)**2:Math.PI*draft.rx*draft.ry;for(let id of ['primExtrude','primBuildBottom'])$(id).disabled=!ok||!options.cadAvailable;
  $('primBadge').textContent=draft.plane+' / '+draft.offset+' mm';
  $('primHint').textContent=step===0?L('Klik pusat profil','Click profile centre'):step===1?(slot?L('Klik ujung dan arah','Click endpoint and direction'):L('Klik radius X','Click X radius')):step===2?(slot?L('Klik lebar profil','Click profile width'):L('Klik radius Y','Click Y radius')):L('Profil siap diekstrusi','Profile ready for extrusion');
  $('primArea').textContent=ok?L('Luas analitik: ','Analytical area: ')+a.toFixed(2)+' mm² · '+L('Volume: ','Volume: ')+(a*draft.height/1000).toFixed(2)+' cm³':L('Dimensi belum valid. Radius/lebar harus positif; posisi dalam batas.','Invalid dimensions: radii/width must be positive and geometry must fit bounds.');
  $('primStatus').textContent=ok?L('SIAP EKSTRUSI','READY TO EXTRUDE'):L('PERIKSA DIMENSI','CHECK DIMENSIONS');draw()
 }
 canvas.onpointerdown=e=>{if(e.button!==0)return;let q=map(e);
  if(step===0||step===3){draft.cx=q[0];draft.cy=q[1];step=1}
  else if(step===1){if(slot){draft.length=Math.max(6,2*Math.hypot(q[0]-draft.cx,q[1]-draft.cy));draft.angle=Math.atan2(q[1]-draft.cy,q[0]-draft.cx)*180/Math.PI}else draft.rx=Math.max(3,Math.abs(q[0]-draft.cx));step=2}
  else {if(slot){let a=draft.angle*Math.PI/180;draft.width=Math.max(3,2*Math.abs((q[0]-draft.cx)*Math.sin(a)-(q[1]-draft.cy)*Math.cos(a)))}else draft.ry=Math.max(3,Math.abs(q[1]-draft.cy));step=3}
  draft.drawStep=step;sync()
 };
 canvas.onpointermove=e=>{cursor=map(e);draw()};canvas.onwheel=e=>{e.preventDefault();zoom=Math.max(.2,Math.min(12,zoom*Math.exp(-e.deltaY*.001)));draw()};
 for(let [id,k] of [['primX','cx'],['primY','cy'],['primHeight','height'],['primOffset','offset'],['primRX','rx'],['primRY','ry'],['primLength','length'],['primWidth','width'],['primAngle','angle']])if($(id))$(id).onchange=()=>{draft[k]=+$(id).value;sync()};
 $('primPlane').onchange=()=>{draft.plane=$('primPlane').value;sync()};$('primRedraw').onclick=()=>{step=0;draft.drawStep=0;sync()};
 $('primFit').onclick=()=>{let span=slot?draft.length:2*Math.max(draft.rx,draft.ry);zoom=Math.max(.2,Math.min(12,Math.min(w,h)/(span+Math.hypot(draft.cx,draft.cy)*2+40)));draw()};
 const build=()=>{if(valid())options.build(copy(draft)).catch(options.error)};$('primExtrude').onclick=build;$('primBuildBottom').onclick=build;$('primBack').onclick=options.back;
 const resize=()=>{let b=canvas.parentElement.getBoundingClientRect(),dpr=Math.min(devicePixelRatio,1.5);w=Math.max(1,b.width);h=Math.max(1,b.height);canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()};let ro=new ResizeObserver(resize);ro.observe(canvas.parentElement);resize();sync();
 return ()=>{disposed=true;ro.disconnect()}
}
