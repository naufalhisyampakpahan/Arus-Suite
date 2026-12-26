/* A lightweight XY sketch editor. Millimetres are model coordinates, not pixels.
 * The OCC worker validates and creates the B-Rep; this canvas is only the sketch UI.
 */
import {axisGraph,projectAxis} from './axis-constraints.js';
const clone=x=>JSON.parse(JSON.stringify(x));
export const newSketch=()=>({mode:'polygon',points:[],center:null,radius:0,height:150,snap:5,closed:false,plane:"XY",offset:0,holes:[],constraints:[],lockWidth:false,lockHeight:false});
export function sketchFromCAD(p){
 if(!p)return null;
 if(p.shape==='extrude')return {...newSketch(),points:clone(p.points),height:p.height,plane:p.plane||"XY",offset:p.offset||0,holes:clone(p.holes||[]),closed:true};
 if(p.shape==='circle_extrude')return {...newSketch(),mode:'circle',center:[p.cx,p.cy],radius:p.radius,height:p.height,plane:p.plane||"XY",offset:p.offset||0,holes:clone(p.holes||[]),closed:true};
 return null;
}
export function profile(d){
 if(!d.closed)throw Error('Close the sketch before extrusion / Tutup sketsa sebelum ekstrusi.');
 if(!Number.isFinite(d.height)||d.height<10||d.height>1000)throw Error('Extrusion height 10–1000 mm.');
 if(d.mode==='circle'){
  if(!d.center||d.radius<3||d.radius>500)throw Error('Circle radius 3–500 mm.');
  return {shape:'circle_extrude',cx:d.center[0],cy:d.center[1],radius:d.radius,height:d.height,plane:d.plane||"XY",offset:d.offset||0,holes:clone(d.holes||[])}
 }
 let pts=d.points;
 if(d.mode==='rectangle'){
  if(pts.length!==2)throw Error('Rectangle requires two corners.');
  let [[x,y],[u,v]]=pts;pts=[[x,y],[u,y],[u,v],[x,v]];
 }
 if(pts.length<3||pts.length>20)throw Error('Polygon requires 3–20 vertices.');
 return {shape:'extrude',points:clone(pts),height:d.height,plane:d.plane||"XY",offset:d.offset||0,holes:clone(d.holes||[])};
}
function poly(d){
 if(d.mode==='rectangle'&&d.points.length===2){let [[x,y],[u,v]]=d.points;return [[x,y],[u,y],[u,v],[x,v]]}
 return d.points;
}
function outerMeasure(d){
 if(d.mode==='circle'&&d.center&&d.radius>0)return {area:Math.PI*d.radius*d.radius,perimeter:2*Math.PI*d.radius,w:d.radius*2,h:d.radius*2};
 let p=poly(d);if(!p.length)return {area:0,perimeter:0,w:0,h:0};
 let area=0,perimeter=0;
 for(let i=0;i<p.length;i++){let q=p[(i+1)%p.length];area+=p[i][0]*q[1]-p[i][1]*q[0];if(i<p.length-1||d.closed)perimeter+=Math.hypot(q[0]-p[i][0],q[1]-p[i][1]);}
 let w=Math.max(...p.map(x=>x[0]))-Math.min(...p.map(x=>x[0])),h=Math.max(...p.map(x=>x[1]))-Math.min(...p.map(x=>x[1]));
 return {area:Math.abs(area)/2,perimeter,w,h}
}
function measure(d){
 let m=outerMeasure(d);for(const h of d.holes||[]){m.area-=Math.PI*h.radius*h.radius;m.perimeter+=2*Math.PI*h.radius}return m
}
function validOuter(d){
 if(d.mode==='circle')return d.closed&&d.center&&d.radius>=3&&d.radius<=500&&Math.abs(d.center[0])+d.radius<=1000&&Math.abs(d.center[1])+d.radius<=1000;
 let p=poly(d);if(!d.closed||p.length<3||p.length>20||outerMeasure(d).area<25)return false;
 if(new Set(p.map(x=>x.join(','))).size!==p.length)return false;
 const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 for(let i=0;i<p.length;i++)for(let j=i+2;j<p.length;j++){if(i===0&&j===p.length-1)continue;let a=p[i],b=p[(i+1)%p.length],c=p[j],e=p[(j+1)%p.length];
  if(orient(a,b,c)*orient(a,b,e)<=0&&orient(c,e,a)*orient(c,e,b)<=0&&[0,1].every(k=>Math.max(Math.min(a[k],b[k]),Math.min(c[k],e[k]))<=Math.min(Math.max(a[k],b[k]),Math.max(c[k],e[k]))))return false;
 }
 return p.every(q=>q.every(x=>Math.abs(x)<=1000&&Number.isFinite(x)));
}
function holesValid(d){
 const holes=d.holes||[];if(holes.length>16)return false;
 for(let i=0;i<holes.length;i++){let h=holes[i],x=h.x,y=h.y,r=h.radius;
  if(![x,y,r].every(Number.isFinite)||r<.5||r>500||Math.abs(x)+r>1000||Math.abs(y)+r>1000)return false;
  if(d.mode==='circle'){if(!d.center||Math.hypot(x-d.center[0],y-d.center[1])+r>=d.radius-1e-5)return false}
  else{let p=poly(d),inside=false,dist=Infinity;
   for(let j=0;j<p.length;j++){let a=p[j],b=p[(j+1)%p.length];if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])inside=!inside;
    let dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)));dist=Math.min(dist,Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy))}
   if(!inside||dist<=r+1e-5)return false
  }
  for(let j=0;j<i;j++)if(Math.hypot(x-holes[j].x,y-holes[j].y)<=r+holes[j].radius+1e-5)return false;
 }return true
}
function validDraft(d){return validOuter(d)&&holesValid(d)}
export function mountSketch(host,properties,draft,options){
 const L=options.L,fmt=(x,n=2)=>Number(x).toLocaleString(options.lang==='en'?'en-US':'id-ID',{maximumFractionDigits:n});
 draft.plane=draft.plane||"XY";draft.offset=draft.offset||0;draft.holes=draft.holes||[];draft.constraints=draft.constraints||[];
 let holeMode=false,holeCenter=null,holeIndex=-1,selectedEdge=0,constraintVertex=0;let undo=[],redo=[],cursor=null,snapStart=false,selected=-1,moveHandle=false,scale=2.2,ox=0,oy=0,w=1,h=1,disposed=false,drag=null;
 const old=(before=clone(draft))=>{undo.push(before);if(undo.length>100)undo.shift();redo=[]};function replace(v){Object.assign(draft,clone(v))}
 const label={polygon:L('Poligon','Polygon'),rectangle:L('Persegi panjang','Rectangle'),circle:L('Lingkaran','Circle')};
 host.className='centralbody dark sketch-host';
 host.innerHTML='<div class="sketch-toolbar"><button id="skPolygon" data-sk="polygon">╱ '+label.polygon+'</button><button id="skRectangle" data-sk="rectangle">□ '+label.rectangle+'</button><button id="skCircle" data-sk="circle">○ '+label.circle+'</button><button id="skHoleMode">'+L('⊙ LUBANG','⊙ HOLE')+'</button><button id="skConstraintOpen"> H/V/↔ · '+L('Konstraint','Constraints')+'</button><button id="skUndo">↶ '+L('Urungkan','Undo')+'</button><button id="skRedo">↷ ' +L('Ulangi','Redo')+'</button><button id="skFit">'+L('Pas','Fit')+'</button><button id="skReset">'+L('Hapus sketsa','Clear sketch')+'</button><button id="skRevolveTop">'+L('PUTAR PROFIL','REVOLVE')+'</button><button id="skExtrudeTop" class="chosen">'+L('EKSTRUSI → 3D','EXTRUDE → 3D')+'</button></div><div class="sketch-canvas-wrap"><canvas id="sketchCanvas" aria-label="XY sketch canvas"></canvas><div class="sketch-plane" id="skPlaneBadge">XY / mm</div><div id="skHint"></div><div id="skCrosshair"></div></div><div class="sketch-status" id="skStatus"></div>';
 properties.innerHTML='<div class="sketch-heading"><small>ARUS CAD / SKETCH</small><h3>'+L('Sketsa parametrik','Parametric sketch')+'</h3></div><p class="sk-minihelp">'+L('Klik untuk menggambar. Poligon ditutup dengan tombol; persegi/lingkaran cukup dua klik.','Click to draw. Close polygon with button; rectangle/circle take two clicks.')+'</p><label class="field"><span>'+L('Snap grid (mm)','Grid snap (mm)')+'</span><select id="skSnap">'+[0,1,2,5,10,20].map(v=>'<option value="'+v+'">'+(v===0?L('Bebas','Off'):v+' mm')+'</option>').join('')+'</select></label><label class="field"><span>'+L('Bidang sketsa','Sketch plane')+'</span><select id="skPlane"><option value="XY">XY → +Z</option><option value="YZ">YZ → +X</option><option value="XZ">XZ → −Y</option></select></label><label class="field"><span>'+L('Offset bidang (mm)','Plane offset (mm)')+'</span><input id="skOffset" type="number" min="-1000" max="1000" step="any"></label><div id="skMeasure"></div><div id="skRectDims" hidden><label class="field"><span>'+L('Lebar (mm)','Width (mm)')+'</span><input id="skWidth" type="number" min="1" max="2000" step="any"></label><label class="field"><span>'+L('Panjang (mm)','Length (mm)')+'</span><input id="skLength" type="number" min="1" max="2000" step="any"></label><label><input type="checkbox" id="skLockWidth"> '+L('Kunci lebar','Lock width')+'</label><label><input type="checkbox" id="skLockHeight"> '+L('Kunci panjang','Lock height')+'</label><button class="outline" id="skApplyDims">'+L('TERAPKAN DIMENSI','APPLY DIMENSIONS')+'</button></div><details id="skConstraintPanel" class="sk-precision"><summary>'+L('KONSTRAINT POLIGON','POLYGON CONSTRAINTS')+'</summary><p class="subtle">'+L('Klik sisi pada kanvas atau pilih nomor sisi. H/V menyamakan koordinat; titik tetap mengunci X/Y. Setelah H/V, masukkan panjang sisi yang ingin dipertahankan.','Click a canvas edge or select its number. H/V equalize coordinates; fixed vertex locks X/Y. After H/V, enter a driving edge length.')+'</p><p id="skDof" role="status"></p><p id="skDofWhy" class="subtle"></p><label class="field"><span>'+L('Sisi','Edge')+'</span><select id="skConstraintEdge"></select></label><button id="skHorizontal" class="outline">H · '+L('HORIZONTAL','HORIZONTAL')+'</button><button id="skVertical" class="outline">V · '+L('VERTIKAL','VERTICAL')+'</button><label class="field"><span>'+L('Panjang sisi (mm)','Edge length (mm)')+'</span><input id="skEdgeLength" type="number" min="0.001" max="2000" step="any"></label><button id="skSetLength" class="outline">'+L('KUNCI PANJANG','LOCK LENGTH')+'</button><p id="skLengthWhy" class="subtle" role="status"></p><p id="skConstraintMessage" role="status"></p><label class="field"><span>'+L('Titik tetap','Fixed vertex')+'</span><select id="skConstraintVertex"></select></label><button id="skFixVertex" class="outline">'+L('KUNCI TITIK','FIX VERTEX')+'</button><div id="skConstraints"></div></details><details id="skInnerPanel" class="sk-precision"><summary>'+L('PROFIL DALAM / LUBANG','INNER PROFILES / HOLES')+'</summary><p class="subtle">'+L('Profil dalam menjadi lubang tembus pada ekstrusi. Klik pusat & radius, atau masukkan dimensi.','Inner circles become through-holes on extrusion. Click center and radius or enter dimensions.')+'</p><div id="skHoles"></div><label class="field"><span>X (mm)</span><input id="skHoleX" type="number" value="0" step="any"></label><label class="field"><span>Y (mm)</span><input id="skHoleY" type="number" value="0" step="any"></label><label class="field"><span>'+L('Radius (mm)','Radius (mm)')+'</span><input id="skHoleR" type="number" value="5" step="any"></label><button id="skHoleApply" class="outline">'+L('TAMBAH / UBAH LUBANG','ADD / EDIT HOLE')+'</button><button id="skHoleCancel" class="outline">'+L('LUBANG BARU','NEW HOLE')+'</button><p id="skHoleMessage" role="status"></p></details><div class="sk-actions"><button id="skClose" class="outline">'+L('TUTUP SKETSA','CLOSE SKETCH')+'</button><label class="field"><span>'+L('Tinggi ekstrusi (mm)','Extrusion height (mm)')+'</span><input id="skHeight" type="number" min="10" max="1000" step="1"></label><button id="skExtrude" class="black">'+L('EKSTRUSI → CAD 3D','EXTRUDE → 3D CAD')+'</button><details id="skRevolvePanel" class="sk-precision"><summary>'+L('REVOLVE / PUTAR PROFIL','REVOLVE PROFILE')+'</summary><label class="field"><span>'+L('Sudut putar (°)','Revolve angle (°)')+'</span><input id="skAngle" type="number" min="30" max="360" value="180"></label><button id="skRevolve" class="black">'+L('PUTAR PADA SUMBU Y','REVOLVE ABOUT Y')+'</button><p class="subtle">'+L('Revolve terbatas XY pada offset 0 dan sisi X positif.','Revolve is limited to XY at offset 0 and positive X.')+'</p></details><button id="skSave" class="outline">'+L('SIMPAN DRAF','SAVE DRAFT')+'</button></div><details class="sk-precision"><summary>'+L('EDIT TITIK & DIMENSI','EDIT POINTS & DIMENSIONS')+'</summary><div class="sk-edit"><strong>'+L('Titik / ukuran presisi','Precision coordinate / size')+'</strong><select id="skVertex"></select><label class="field"><span>X (mm)</span><input id="skX" type="number" step="any" value="0"></label><label class="field"><span>Y (mm)</span><input id="skY" type="number" step="any" value="0"></label><label id="skRadField" class="field"><span>'+L('Radius (mm)','Radius (mm)')+'</span><input id="skRadius" type="number" min="3" max="500" step="any"></label><button id="skApplyPoint" class="outline">'+L('TERAPKAN TITIK','APPLY POINT')+'</button></div></details><button id="skBack" class="outline">'+L('KEMBALI KE MODEL 3D','BACK TO 3D MODEL')+'</button><p class="subtle">'+L('Klik kanan-drag untuk menggeser, scroll untuk zoom.','Right-drag to pan, scroll to zoom.')+'</p>';
 if(options.facePlane){const b=document.createElement("button");b.id="skSaveTop";b.textContent=L("SIMPAN DRAF","SAVE DRAFT");host.querySelector(".sketch-toolbar").insertBefore(b,host.querySelector("#skExtrudeTop"));const badge=document.createElement("span");badge.id="faceDraftBadge";badge.className="face-draft-badge";badge.setAttribute("role","status");host.querySelector(".sketch-canvas-wrap").appendChild(badge);}
 const $=id=>document.getElementById(id),canvas=$('sketchCanvas'),ctx=canvas.getContext('2d');
 let panX=0,panY=0;
 const toScreen=p=>[w/2+panX+p[0]*scale,h/2+panY-p[1]*scale];
 const clamp=v=>Math.max(-1000,Math.min(1000,v));
 function toModel(e, snap=true){let r=canvas.getBoundingClientRect(),x=(e.clientX-r.left-w/2-panX)/scale,y=-(e.clientY-r.top-h/2-panY)/scale;
  if(snap&&draft.snap>0){x=Math.round(x/draft.snap)*draft.snap;y=Math.round(y/draft.snap)*draft.snap}
  return [clamp(+x.toFixed(3)),clamp(+y.toFixed(3))];
 }
 function line(a,b,c,width=1,dashed=false){ctx.beginPath();ctx.strokeStyle=c;ctx.lineWidth=width;ctx.setLineDash(dashed?[5,5]:[]);ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();ctx.setLineDash([])}
 function handle(p,i){let [x,y]=toScreen(p);ctx.fillStyle=i===selected?'#ffda2b':'#e8f8f5';ctx.strokeStyle='#0d2b34';ctx.lineWidth=1.6;ctx.beginPath();ctx.arc(x,y,5,0,2*Math.PI);ctx.fill();ctx.stroke()}
 function draw(){
  if(disposed)return;
  ctx.clearRect(0,0,w,h);ctx.fillStyle='#142735';ctx.fillRect(0,0,w,h);
  let [cx,cy]=toScreen([0,0]),step=10;while(step*scale<18)step*=2;let xmin=Math.floor((-w/2-panX)/scale/step)*step,xmax=(w/2-panX)/scale,ymin=Math.floor((-h/2+panY)/scale/step)*step,ymax=(h/2+panY)/scale;
  ctx.font='10px Segoe UI, sans-serif';ctx.textBaseline='top';
  for(let x=xmin;x<=xmax+step;x+=step){let px=toScreen([x,0])[0];line([px,0],[px,h],x%50===0?'#39515c':'#203846');if(x%50===0){ctx.fillStyle='#79939c';ctx.fillText(x,px+3,Math.max(4,Math.min(h-15,cy+4)))}}
  for(let y=ymin;y<=ymax+step;y+=step){let py=toScreen([0,y])[1];line([0,py],[w,py],y%50===0?'#39515c':'#203846');if(y%50===0){ctx.fillStyle='#79939c';ctx.fillText(y,Math.max(3,Math.min(w-30,cx+4)),py+3)}}
  line([0,cy],[w,cy],'#b65a57',1.5);line([cx,0],[cx,h],'#64ad87',1.5);
  for(const edge of options.facePlane?.outline_uv_mm||[]){for(let i=1;i<edge.length;i++)line(toScreen(edge[i-1]),toScreen(edge[i]),'#6eafff',2,true)}
  const p=poly(draft),ok=validDraft(draft),stroke=draft.closed?(ok?'#51e6c2':'#ff7676'):'#f8d649';
  if(draft.mode==='circle'&&draft.center){let [x,y]=toScreen(draft.center),radius=(draft.closed?draft.radius:(cursor?Math.hypot(cursor[0]-draft.center[0],cursor[1]-draft.center[1]):0))*scale;
   if(radius>0){ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);ctx.fillStyle='#35b8a326';ctx.fill();ctx.strokeStyle=stroke;ctx.lineWidth=2;ctx.stroke();line([x,y],[x+radius,y],stroke,1,true);ctx.fillStyle='#d1f7e5';ctx.fillText('R '+fmt(radius/scale)+' mm',x+radius*.25,y-16)}handle(draft.center,0);if(draft.closed)handle([draft.center[0]+draft.radius,draft.center[1]],1);
  }else if(p.length){
   let pp=p;if(draft.mode==='rectangle'&&p.length===1&&cursor){let [[x,y]]=p,[u,v]=cursor;pp=[[x,y],[u,y],[u,v],[x,v]]}
   ctx.beginPath();ctx.moveTo(...toScreen(pp[0]));pp.slice(1).forEach(q=>ctx.lineTo(...toScreen(q)));
   if(draft.closed||draft.mode==='rectangle'&&pp.length===4){ctx.closePath();ctx.fillStyle=ok?'#35b8a33a':'#f8d64919';ctx.fill()}
   ctx.strokeStyle=stroke;ctx.lineWidth=2.3;ctx.stroke();
   if(!draft.closed&&draft.mode==='polygon'&&cursor)line(toScreen(p.at(-1)),toScreen(cursor),'#ffda2b',1.2,true);
   if(draft.closed)for(let i=0;i<pp.length;i++){let a=pp[i],b=pp[(i+1)%pp.length],sa=toScreen(a),sb=toScreen(b);let mid=[(sa[0]+sb[0])/2,(sa[1]+sb[1])/2];ctx.fillStyle='#d6f6ec';ctx.fillText(fmt(Math.hypot(a[0]-b[0],a[1]-b[1]))+' mm',mid[0]+7,mid[1]-13)}
   if(draft.mode==='polygon'&&draft.closed){
    if(selectedEdge>=0&&selectedEdge<p.length)line(toScreen(p[selectedEdge]),toScreen(p[(selectedEdge+1)%p.length]),'#91b9ff',2,true);
    for(const c of draft.constraints){
     if(c.kind==='fixed'){let [x,y]=toScreen(p[c.vertex]);ctx.fillStyle='#ffdc63';ctx.fillText('FIX',x+8,y-18)}
     else{let a=toScreen(p[c.edge]),b=toScreen(p[(c.edge+1)%p.length]);ctx.fillStyle='#91b9ff';ctx.fillText(c.kind==='length'?'↔ '+fmt(Math.abs(c.delta))+' mm':c.kind==='horizontal'?'H':'V',(a[0]+b[0])/2+4,(a[1]+b[1])/2+(c.kind==='length'?19:5))}
    }
   }draft.points.forEach(handle);
  }
  const validHoles=holesValid(draft);for(let i=0;i<draft.holes.length;i++){let v=draft.holes[i],[x,y]=toScreen([v.x,v.y]);ctx.beginPath();ctx.arc(x,y,v.radius*scale,0,2*Math.PI);ctx.fillStyle='#142735';ctx.fill();ctx.strokeStyle=validHoles?(i===holeIndex?'#ffda2b':'#f3a46f'):'#ff7676';ctx.lineWidth=2;ctx.stroke();ctx.fillStyle='#f3ac7a';ctx.fillText('Ø '+fmt(v.radius*2),x+5,y+14);
   if(!holeMode){for(let [kind,p] of [['center',[v.x,v.y]],['radius',[v.x+v.radius,v.y]]]){let [hx,hy]=toScreen(p);ctx.beginPath();ctx.arc(hx,hy,4,0,Math.PI*2);ctx.fillStyle=i===holeIndex?'#ffda2b':'#f3a46f';ctx.fill();ctx.strokeStyle='#142735';ctx.stroke();if(kind==='radius')line([x,y],[hx,hy],'#f3a46f',1,true)}}}
  if(holeMode&&holeCenter&&cursor){let [x,y]=toScreen(holeCenter);ctx.beginPath();ctx.arc(x,y,Math.hypot(cursor[0]-holeCenter[0],cursor[1]-holeCenter[1])*scale,0,2*Math.PI);ctx.strokeStyle='#ffda2b';ctx.stroke()}
  if(cursor){let [x,y]=toScreen(cursor);line([x-9,y],[x+9,y],'#f9d94e');line([x,y-9],[x,y+9],'#f9d94e')}
  if(!holeMode&&!draft.closed&&draft.mode==='polygon')$('skHint').textContent=snapStart?L('Snap ke titik awal · klik untuk menutup','Snap to start · click to close'):L('Klik titik-titik profil, lalu tutup','Click profile vertices, then close');
  $('skCrosshair').textContent=cursor?'X '+fmt(cursor[0])+'  ·  Y '+fmt(cursor[1])+' mm':'';
 }
 function resize(){let r=canvas.parentElement.getBoundingClientRect();w=Math.max(1,r.width);h=Math.max(1,r.height);let dpr=Math.min(devicePixelRatio,1.5);canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()}
 function fit(){let p=draft.mode==='circle'&&draft.center?[[draft.center[0]-draft.radius,draft.center[1]-draft.radius],[draft.center[0]+draft.radius,draft.center[1]+draft.radius]]:poly(draft);
  if(options.facePlane)p=p.concat(options.facePlane.outline_uv_mm.flat());
  if(!p.length){scale=2.2;panX=panY=0}else{let x0=Math.min(...p.map(v=>v[0])),x1=Math.max(...p.map(v=>v[0])),y0=Math.min(...p.map(v=>v[1])),y1=Math.max(...p.map(v=>v[1]));scale=Math.max(.2,Math.min(12,(w-110)/Math.max(1,x1-x0),(h-100)/Math.max(1,y1-y0)));panX=-(x0+x1)/2*scale;panY=(y0+y1)/2*scale}draw()
 }
 function pointInputs(){
  let choices=draft.mode==='circle'?[...draft.center?[['0',L('Pusat','Center')]]:[],['new',L('Pusat baru','New center')]]:draft.points.map((_,i)=>[String(i),L('Titik','Point')+' '+(i+1)]).concat([['new',L('Tambah titik','Add point')]]);
  $('skVertex').innerHTML=choices.map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('');
  let coord=selected>=0?(draft.mode==='circle'?draft.center:draft.points[selected]):null;
  $('skVertex').value=coord?String(draft.mode==='circle'?0:selected):'new';$('skX').value=coord?coord[0]:0;$('skY').value=coord?coord[1]:0;$('skRadius').value=draft.radius||30;$('skRadField').hidden=draft.mode!=='circle';
 }
 function constraintButtons(){
  const constraints=draft.constraints||[],axis=constraints.find(c=>c.edge===selectedEdge&&['horizontal','vertical'].includes(c.kind)),length=constraints.find(c=>c.edge===selectedEdge&&c.kind==='length');
  $('skHorizontal').disabled=$('skVertical').disabled=!!axis;
  $('skHorizontal').title=$('skVertical').title=axis?L('Sisi sudah memiliki H/V; hapus constraint untuk menggantinya.','Edge already has H/V; remove it to change axis.'):'';
  $('skFixVertex').disabled=constraints.some(c=>c.kind==='fixed'&&c.vertex===constraintVertex);
  $('skFixVertex').title=$('skFixVertex').disabled?L('Titik sudah terkunci.','Vertex already fixed.'):'';
  const a=draft.points[selectedEdge],b=draft.points[(selectedEdge+1)%draft.points.length];
  $('skEdgeLength').value=length?Math.abs(length.delta):a&&b?Number(Math.hypot(b[0]-a[0],b[1]-a[1]).toFixed(6)):'';
  $('skEdgeLength').disabled=$('skSetLength').disabled=!axis;
  $('skSetLength').textContent=length?L('UBAH PANJANG','EDIT LENGTH'):L('KUNCI PANJANG','LOCK LENGTH');
  $('skLengthWhy').textContent=!axis?L('Aktifkan H atau V pada sisi ini dulu. Sisi miring belum mendukung dimensi penggerak.','Apply H or V to this edge first. Slanted edges do not support driving dimensions yet.'):length?L('Dimensi aktif. Ubah nilai atau hapus constraint ↔ untuk membebaskan panjang.','Driving dimension active. Edit its value or remove ↔ to free the length.'):L('Nilai positif. Arah sisi dipertahankan; titik terkait ikut bergeser.','Positive value. Edge direction is preserved; related vertices move together.');
  $('skSetLength').title=!axis?$('skLengthWhy').textContent:'';
 }
 function constraintUI(){
  let open=draft.mode==='polygon'&&draft.closed&&draft.points.length>=3, constraints=draft.constraints||[];
  $('skConstraintPanel').hidden=!open;$('skConstraintOpen').disabled=!open;$('skConstraintOpen').title=open?'':L('Butuh poligon tertutup.','A closed polygon is required.');if(!open)return;
  selectedEdge=Math.max(0,Math.min(draft.points.length-1,selectedEdge));constraintVertex=Math.max(0,Math.min(draft.points.length-1,constraintVertex));
  $('skConstraintEdge').innerHTML=draft.points.map((_,i)=>'<option value="'+i+'">'+(i+1)+' → '+((i+1)%draft.points.length+1)+'</option>').join('');
  $('skConstraintVertex').innerHTML=draft.points.map((_,i)=>'<option value="v'+i+'">'+L('Titik ','Vertex ')+(i+1)+'</option>').join('');
  $('skConstraintEdge').value=selectedEdge;$('skConstraintVertex').value='v'+constraintVertex;
  const dof=axisGraph(draft.points,constraints).dof;
  $('skDof').textContent=L('DOF koordinat bebas: ','Free coordinate DOF: ')+dof;
  $('skDofWhy').textContent=dof===0?L('Terkunci penuh. Ubah dimensi atau hapus constraint untuk menggeser titik.','Fully constrained. Edit a dimension or remove a constraint to move vertices.'):L('Jumlah koordinat independen yang masih dapat bergerak (bukan jumlah titik).','Number of independent coordinates still free to move (not the number of vertices).');
  constraintButtons();
  $('skConstraints').innerHTML=constraints.map((c,i)=>'<div class="hole-row"><span>'+(c.kind==='fixed'?'FIX '+(c.vertex+1):(c.kind==='length'?'↔ '+fmt(Math.abs(c.delta))+' mm · ':c.kind==='horizontal'?'H ':'V ')+(c.edge+1)+'→'+((c.edge+1)%draft.points.length+1))+'</span><button class="outline" data-sk-constraint-remove="'+i+'" aria-label="'+L('Hapus constraint','Remove constraint')+'">×</button></div>').join('');
  for(const b of document.querySelectorAll('[data-sk-constraint-remove]'))b.onclick=()=>{const c=draft.constraints[+b.dataset.skConstraintRemove];old();draft.constraints.splice(+b.dataset.skConstraintRemove,1);const before=draft.constraints.length;if(['horizontal','vertical'].includes(c.kind))draft.constraints=draft.constraints.filter(v=>v.kind!=='length'||v.edge!==c.edge);constraintNotice(before!==draft.constraints.length?L('H/V dan panjang yang bergantung padanya dihapus.','H/V and its dependent length were removed.'):'');sync()}
 }
 function constraintNotice(message,failed=false){const el=$('skConstraintMessage');el.textContent=message;el.classList.toggle('constraint-error',failed);if(failed)el.scrollIntoView({block:'nearest'})}
 function addConstraint(c){
  const next=clone(draft);
  if(c.kind==='length')next.constraints=next.constraints.filter(v=>v.kind!=='length'||v.edge!==c.edge);
  next.constraints.push(c);
  try{next.points=projectAxis(next.points,next.constraints,c.kind==='length'?c.edge:-1,c.kind==='length'?next.points[c.edge]:null).points;if(!validDraft(next))throw Error('Profile invalid');old();replace(next);constraintNotice(L('Constraint aktif dan geometri valid.','Constraint active, geometry valid.'));sync()}
  catch(e){constraintNotice(e.message==='Conflicting length cycle'?L('Ditolak: panjang ini bertentangan dengan dimensi sisi lain dalam rantai tertutup.','Rejected: this length conflicts with another dimension in a closed constraint chain.'):e.message==='Conflicting fixed coordinates'?L('Ditolak: titik terkunci bertentangan dengan constraint ini.','Rejected: fixed vertices conflict with this constraint.'):L('Ditolak: constraint membuat profil/lubang tidak valid atau melewati batas sketsa.','Rejected: constraint creates an invalid profile/hole or exceeds sketch bounds.'),true)}
 }
 function sync(updateInputs=true){
  let m=measure(draft),ok=validDraft(draft)&&Number.isFinite(draft.height)&&draft.height>=10&&draft.height<=1000;
  document.querySelectorAll('[data-sk]').forEach(b=>b.classList.toggle('chosen',b.dataset.sk===draft.mode));
  $('skSnap').value=draft.snap;$('skHeight').value=draft.height;
  $('skStatus').textContent=(draft.closed?(ok?L('PROFIL TERTUTUP · SIAP EKSTRUSI','CLOSED PROFILE · READY TO EXTRUDE'):L('PROFIL TIDAK VALID · PERIKSA DIMENSI','INVALID PROFILE · CHECK DIMENSIONS')):L('SKETSA TERBUKA','OPEN SKETCH'))+(draft.mode==='rectangle'&&(draft.lockWidth||draft.lockHeight)?' · '+L('DIMENSI DIKUNCI','DIMENSIONS LOCKED'):'')+(draft.mode==='polygon'&&draft.closed?' · DOF '+axisGraph(draft.points,draft.constraints).dof:'')+'   |   '+L('Area','Area')+' '+fmt(m.area)+' mm²   |   '+L('Keliling','Perimeter')+' '+fmt(m.perimeter)+' mm';
  $('skStatus').classList.toggle('sk-valid',!!ok);
  $('skMeasure').innerHTML='<div class="sk-metrics"><div><small>'+L('Lebar','Width')+'</small><strong>'+fmt(m.w)+' mm</strong></div><div><small>'+L('Tinggi','Height')+'</small><strong>'+fmt(m.h)+' mm</strong></div><div><small>'+L('Luas','Area')+'</small><strong>'+fmt(m.area)+' mm²</strong></div><div><small>'+L('Volume ekstrusi','Extruded volume')+'</small><strong>'+fmt(m.area*draft.height/1000,1)+' cm³</strong></div></div>';
  $('skPlane').value=draft.plane;$('skOffset').value=draft.offset;$('skPlaneBadge').textContent=options.facePlane?L('MUKA ','FACE ')+options.facePlane.id+' / UV mm':draft.plane+' / '+draft.offset+' mm';canvas.setAttribute('aria-label',options.facePlane?'Face '+options.facePlane.id+' UV sketch canvas':draft.plane+' sketch canvas');
  const rect=draft.mode==='rectangle'&&draft.points.length===2;$('skRectDims').hidden=!rect;$('skLockWidth').checked=!!draft.lockWidth;$('skLockHeight').checked=!!draft.lockHeight;if(rect&&updateInputs){$('skWidth').value=Math.abs(draft.points[1][0]-draft.points[0][0]);$('skLength').value=Math.abs(draft.points[1][1]-draft.points[0][1])}
  $('skHoleMode').disabled=!validOuter(draft);$('skHoleMode').classList.toggle('chosen',holeMode);$('skHoleApply').disabled=!validOuter(draft);
  $('skHoles').innerHTML=draft.holes.map((h,i)=>'<div class="hole-row"><button data-hole-edit="'+i+'" class="outline">'+(i+1)+' · Ø '+fmt(h.radius*2)+' mm</button><button data-hole-remove="'+i+'" class="outline" aria-label="'+L('Hapus lubang','Remove hole')+'">×</button></div>').join('');
  document.querySelectorAll('[data-hole-edit]').forEach(b=>b.onclick=()=>{holeIndex=+b.dataset.holeEdit;let h=draft.holes[holeIndex];$('skHoleX').value=h.x;$('skHoleY').value=h.y;$('skHoleR').value=h.radius;draw()});
  document.querySelectorAll('[data-hole-remove]').forEach(b=>b.onclick=()=>{old();draft.holes.splice(+b.dataset.holeRemove,1);holeIndex=-1;sync()});
  $('skHoleMessage').textContent=!holesValid(draft)?L('Lubang harus di dalam profil dan tidak boleh saling menyentuh.','Holes must be inside the profile without touching each other.'):L('Lubang valid: ','Valid holes: ')+draft.holes.length;
  $('skExtrude').disabled=!ok||!options.cadAvailable;$('skExtrudeTop').disabled=$('skExtrude').disabled;$('skRevolve').disabled=!ok||!options.cadAvailable||draft.mode==='circle'||draft.holes.length>0||draft.plane!=='XY'||draft.offset!==0||poly(draft).some(p=>p[0]<0);$('skClose').disabled=draft.mode!=='polygon'||draft.closed||draft.points.length<3;
  if(options.facePlane){$('skPlane').options[0].textContent=L('Muka ','Face ')+options.facePlane.id+' (UV)';$('skPlane').disabled=true;$('skOffset').disabled=true;$('skRevolve').disabled=true;$('skRevolveTop').hidden=true;$('skRevolvePanel').hidden=true;$('skInnerPanel').hidden=true;$('skHoleMode').hidden=true;const started=draft.mode==='circle'?!!draft.center:draft.points.length>0,canSave=!!(options.faceDraftEditable&&started&&Number.isFinite(draft.height)&&draft.height>=10&&draft.height<=1000&&(!draft.closed||validDraft(draft)));$('skSave').disabled=!canSave;$('skSaveTop').disabled=!canSave;$('skSave').title=!options.faceDraftEditable?L('Tunggu operasi CAD selesai.','Wait for CAD operation to finish.'):!started?L('Gambar minimal satu titik atau pusat lingkaran.','Draw at least one point or circle center.'):!canSave?L('Perbaiki profil tertutup atau tinggi ekstrusi sebelum menyimpan.','Fix closed profile or extrusion height before saving.'):L('Simpan draf UV tanpa mengubah model.','Save UV draft without modifying the model.');$('skSaveTop').title=$('skSave').title;$('skPlane').title=L('Bidang terkunci ke muka 3D.','Plane is locked to the 3D face.');$('skOffset').title=$('skPlane').title}
  $('skUndo').disabled=!undo.length;$('skRedo').disabled=!redo.length;$('skUndo').title=undo.length?'':L('Belum ada perubahan','No changes to undo');$('skRedo').title=redo.length?'':L('Belum ada perubahan untuk diulang','No changes to redo');
  $('skHint').textContent=draft.closed?(options.facePlane?L('Geser pegangan titik.','Drag point handles.'):L('Geser pegangan titik; lubang: pusat atau radius jingga','Drag point handles; holes: orange centre or radius')):draft.mode==='polygon'?L('Klik titik-titik profil, lalu tutup','Click profile vertices, then close'):draft.mode==='rectangle'?L('Klik dua sudut berlawanan','Click two opposite corners'):L('Klik pusat, lalu radius','Click center and radius');
  if(draft.mode==='polygon'&&draft.closed&&axisGraph(draft.points,draft.constraints).dof===0)$('skHint').textContent=L('Profil terkunci · ubah dimensi untuk mengedit','Profile locked · edit dimensions to change');
  if(holeMode)$('skHint').textContent=holeCenter?L('Klik radius lubang','Click hole radius'):L('Klik pusat lubang','Click hole center');if(updateInputs)pointInputs();constraintUI();draw();options.onDraftChange?.()
 }
 function addPoint(q){if(draft.mode==='circle'){if(!draft.center){old();draft.center=q;selected=0}else if(!draft.closed){let r=Math.hypot(q[0]-draft.center[0],q[1]-draft.center[1]);if(r>=3&&r<=500){old();draft.radius=+r.toFixed(3);draft.closed=true;selected=0}}}
  else if(draft.mode==='rectangle'){if(!draft.closed){old();draft.points.push(q);selected=draft.points.length-1;if(draft.points.length===2)draft.closed=true}}
  else if(!draft.closed){if(draft.points.length>=3&&Math.hypot(q[0]-draft.points[0][0],q[1]-draft.points[0][1])*scale<10){old();draft.closed=true}
   else if(draft.points.length<20&&!draft.points.some(v=>v[0]===q[0]&&v[1]===q[1])){old();draft.points.push(q);selected=draft.points.length-1}}
  sync()
 }
 function showHole(i){holeIndex=i;let h=draft.holes[i];if(!h)return;$('skInnerPanel').open=true;$('skHoleX').value=h.x;$('skHoleY').value=h.y;$('skHoleR').value=h.radius}
 function nearStart(q){return !holeMode&&!draft.closed&&draft.mode==='polygon'&&draft.points.length>=3&&Math.hypot(q[0]-draft.points[0][0],q[1]-draft.points[0][1])*scale<12}
 function nearestHole(q){let best=null,distance=9;draft.holes.forEach((h,i)=>{for(let [kind,p] of [['center',[h.x,h.y]],['radius',[h.x+h.radius,h.y]]]){let d=Math.hypot(q[0]-p[0],q[1]-p[1])*scale;if(d<distance){best={i,kind};distance=d}}});return best}
 function nearestEdge(q){if(draft.mode!=='polygon'||!draft.closed)return -1;let best=-1,distance=9;for(let i=0;i<draft.points.length;i++){let a=draft.points[i],b=draft.points[(i+1)%draft.points.length],dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((q[0]-a[0])*dx+(q[1]-a[1])*dy)/(dx*dx+dy*dy||1))),d=Math.hypot(q[0]-a[0]-t*dx,q[1]-a[1]-t*dy)*scale;if(d<distance){best=i;distance=d}}return best}
 function nearest(q){let pts=draft.mode==='circle'&&draft.center?[draft.center,...(draft.closed?[[draft.center[0]+draft.radius,draft.center[1]]]:[])]:draft.points;let best=-1,dist=12;for(let i=0;i<pts.length;i++){let d=Math.hypot(q[0]-pts[i][0],q[1]-pts[i][1])*scale;if(d<dist){best=i;dist=d}}return best}
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.onpointerdown=e=>{let q=toModel(e,false);if(e.button===1||e.button===2){drag={kind:'pan',x:e.clientX,y:e.clientY,px:panX,py:panY};canvas.setPointerCapture(e.pointerId);return}if(e.button!==0)return;if(holeMode){let p=toModel(e);if(!holeCenter){holeCenter=p;draw();return}let radius=Math.hypot(p[0]-holeCenter[0],p[1]-holeCenter[1]);addHole({x:holeCenter[0],y:holeCenter[1],radius:+radius.toFixed(3)},-1);holeCenter=null;draw();return}let near=nearest(q),hole=nearestHole(q);
  if(draft.closed&&hole){selected=-1;showHole(hole.i);drag={kind:'hole',idx:hole.i,handle:hole.kind,from:clone(draft),x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);sync();return}
  if(draft.closed&&near>=0){selected=draft.mode==='circle'?0:near;if(draft.mode==='polygon'){constraintVertex=near}drag={kind:'handle',idx:near,from:clone(draft),x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);sync();return}
  if(nearStart(q)){old();draft.closed=true;snapStart=false;sync();return}
  if(!draft.closed)addPoint(toModel(e));
  else{selected=-1;let edge=nearestEdge(q);if(edge>=0){selectedEdge=edge;$('skConstraintPanel').open=true;$('skConstraintPanel').scrollIntoView({block:'nearest'});}sync()}
 };
 canvas.onpointermove=e=>{snapStart=nearStart(toModel(e,false));cursor=snapStart?draft.points[0]:toModel(e);if(drag?.kind==='pan'){panX=drag.px+e.clientX-drag.x;panY=drag.py+e.clientY-drag.y}
  else if(drag?.kind==='hole'&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>2){let h=draft.holes[drag.idx];if(drag.handle==='center'){h.x=cursor[0];h.y=cursor[1]}else h.radius=+Math.hypot(cursor[0]-h.x,cursor[1]-h.y).toFixed(3);showHole(drag.idx);sync(false)}
  else if(drag?.kind==='handle'){let q=cursor;if(draft.mode==='circle'){if(drag.idx===0)draft.center=q;else draft.radius=+Math.hypot(q[0]-draft.center[0],q[1]-draft.center[1]).toFixed(3)}else {if(draft.mode==='rectangle'&&draft.points.length===2){const oldPoint=drag.from.points[drag.idx],other=drag.from.points[1-drag.idx];if(draft.lockWidth)q=[oldPoint[0],q[1]];if(draft.lockHeight)q=[q[0],oldPoint[1]]}if(draft.mode==='polygon'&&draft.constraints.length)draft.points=projectAxis(drag.from.points,draft.constraints,drag.idx,q).points;else draft.points[drag.idx]=q}sync(false)}draw()};
 canvas.onpointerup=e=>{
  const d=drag;drag=null;
  if(d?.kind==='hole'){
   if(!holesValid(draft)){replace(d.from);showHole(d.idx);sync();$('skHoleMessage').textContent=L('Dibatalkan: lubang harus di dalam profil dan tidak bertumpuk.','Cancelled: hole must stay inside profile without overlap.')}
   else {if(JSON.stringify(d.from)!==JSON.stringify(draft))old(d.from);showHole(d.idx);sync()}
  }else if(d?.kind==='handle'&&JSON.stringify(d.from)!==JSON.stringify(draft)){if(draft.constraints.length&&!validDraft(draft)){replace(d.from);sync();constraintNotice(L('Drag dibatalkan: profil tidak valid.','Drag cancelled: invalid profile.'),true)}else{old(d.from);sync()}}
  else if(d?.kind==='handle'&&draft.mode==='polygon'&&draft.constraints.length&&Math.hypot(e.clientX-d.x,e.clientY-d.y)>2){constraintNotice(L('Titik tertahan oleh constraint; ubah atau hapus penguncian untuk menggesernya.','Vertex held by constraints; edit or remove the lock to move it.'))}
 };
 canvas.onpointercancel=()=>{const d=drag;drag=null;if(d?.from){replace(d.from);if(d.kind==='hole')showHole(d.idx);sync()}};
 canvas.onpointerleave=()=>{if(!drag){cursor=null;snapStart=false;draw()}};
 canvas.onwheel=e=>{e.preventDefault();const r=canvas.getBoundingClientRect(),px=e.clientX-r.left,py=e.clientY-r.top,q=toModel(e,false);scale=Math.max(.2,Math.min(16,scale*Math.exp(-e.deltaY*.001)));panX=px-w/2-q[0]*scale;panY=py-h/2+q[1]*scale;draw()};
 document.querySelectorAll('[data-sk]').forEach(b=>b.onclick=()=>{if(draft.mode===b.dataset.sk)return;holeMode=false;holeCenter=null;holeIndex=-1;old();replace({...newSketch(),mode:b.dataset.sk,height:draft.height,snap:draft.snap,plane:draft.plane,offset:draft.offset});selected=-1;sync()});
 $('skSnap').onchange=()=>{draft.snap=+$('skSnap').value;sync(false)};$('skHeight').onchange=()=>{draft.height=+$('skHeight').value;sync(false)};
 $('skPlane').onchange=()=>{old();draft.plane=$('skPlane').value;sync()};
 $('skOffset').onchange=()=>{let n=+$('skOffset').value;if(!Number.isFinite(n)||Math.abs(n)>1000){options.error(Error('Offset ±1000 mm'));sync();return}old();draft.offset=n;sync()};
 $('skLockWidth').onchange=()=>{old();draft.lockWidth=$('skLockWidth').checked;sync()};$('skLockHeight').onchange=()=>{old();draft.lockHeight=$('skLockHeight').checked;sync()};
 $('skApplyDims').onclick=()=>{let width=+$('skWidth').value,height=+$('skLength').value;if(!Number.isFinite(width)||!Number.isFinite(height)||width<=0||height<=0)return options.error(Error(L('Dimensi positif diperlukan','Positive dimensions required')));let [a,b]=draft.points,q=[a[0]+(b[0]<a[0]?-width:width),a[1]+(b[1]<a[1]?-height:height)];if(q.some(v=>Math.abs(v)>1000))return options.error(Error(L('Profil melewati batas sketsa','Profile exceeds sketch bounds')));old();draft.points[1]=q;sync()};
 function history(back){if(drag)return;let src=back?undo:redo,dst=back?redo:undo;if(!src.length)return;dst.push(clone(draft));replace(src.pop());selected=-1;holeIndex=-1;holeMode=false;holeCenter=null;sync()}
 $('skUndo').onclick=()=>history(true);$('skRedo').onclick=()=>history(false);
 function historyKey(e){if(disposed||e.target.closest('input,textarea,select,[contenteditable]'))return;if(e.ctrlKey||e.metaKey){if(e.key.toLowerCase()==='z'){e.preventDefault();history(!e.shiftKey)}else if(e.key.toLowerCase()==='y'){e.preventDefault();history(false)}}}
 document.addEventListener('keydown',historyKey);
 $('skReset').onclick=()=>{old();holeMode=false;holeCenter=null;holeIndex=-1;replace({...newSketch(),mode:draft.mode,height:draft.height,snap:draft.snap,plane:draft.plane,offset:draft.offset});selected=-1;sync()};
 $('skFit').onclick=fit;$('skClose').onclick=()=>{if(draft.points.length>=3){old();draft.closed=true;sync()}};
 $('skVertex').onchange=()=>{selected=$('skVertex').value==='new'?-1:+$('skVertex').value;pointInputs();draw()};
 $('skApplyPoint').onclick=()=>{let q=[+$('skX').value,+$('skY').value];if(!q.every(x=>Number.isFinite(x)&&Math.abs(x)<=1000)){options.error(Error(L('Koordinat harus dalam ±1000 mm','Coordinates must be within ±1000 mm')));return}
  if(draft.mode==='circle'){let r=+$('skRadius').value;if(!Number.isFinite(r)||r<3||r>500){options.error(Error('Radius 3–500 mm'));return}old();draft.center=q;draft.radius=r;draft.closed=true;selected=0;sync()}
  else if(selected>=0&&selected<draft.points.length){if(draft.mode==='polygon'&&draft.constraints.length){const next=clone(draft);next.points=projectAxis(next.points,next.constraints,selected,q).points;if(!validDraft(next)){options.error(Error(L('Constraint membuat profil tidak valid','Constraint produces invalid profile')));return}if(JSON.stringify(next.points)!==JSON.stringify(draft.points)){old();replace(next)}sync();if(next.points[selected].some((v,i)=>Math.abs(v-q[i])>1e-8))constraintNotice(L('Koordinat tertahan oleh constraint; nilai yang diizinkan digunakan.','Coordinates held by constraints; allowed values applied.'));return}old();if(draft.mode==='rectangle'&&draft.points.length===2){const oldPoint=draft.points[selected];if(draft.lockWidth)q[0]=oldPoint[0];if(draft.lockHeight)q[1]=oldPoint[1]}draft.points[selected]=q;sync()}else if(!draft.closed)addPoint(q)
  else options.error(Error(L('Pilih titik yang ada untuk diedit, atau hapus sketsa.','Select an existing vertex to edit, or clear the sketch.')))
 };
 function addHole(h,index){const next=draft.holes.map(v=>({...v}));if(index<0)next.push(h);else next[index]=h;
  if(!validOuter(draft)||!holesValid({...draft,holes:next})){options.error(Error(L('Lubang harus utuh di dalam profil; radius 0,5–500 mm; maksimum 16 tanpa overlap.','Inner circle must stay inside profile; radius 0.5–500 mm; max 16 without overlap.')));return}
  old();draft.holes=next;holeIndex=-1;sync();
 }
 $('skConstraintOpen').onclick=()=>{$('skConstraintPanel').open=true;$('skConstraintPanel').scrollIntoView({block:'nearest'})};
 $('skConstraintEdge').onchange=$('skConstraintEdge').oninput=()=>{selectedEdge=+$('skConstraintEdge').value;constraintButtons();draw()};
 $('skConstraintVertex').onchange=$('skConstraintVertex').oninput=()=>{constraintVertex=Number($('skConstraintVertex').value.slice(1));constraintButtons()};
 $('skHorizontal').onclick=()=>addConstraint({kind:'horizontal',edge:selectedEdge});
 $('skVertical').onclick=()=>addConstraint({kind:'vertical',edge:selectedEdge});
 $('skSetLength').onclick=()=>{
  const axis=draft.constraints.find(c=>c.edge===selectedEdge&&['horizontal','vertical'].includes(c.kind)),value=$('skEdgeLength').valueAsNumber;
  if(!axis||!Number.isFinite(value)||value<.001||value>2000){constraintNotice(L('Masukkan panjang 0,001–2000 mm setelah H/V.','Enter a length of 0.001–2000 mm after H/V.'),true);return}
  const k=axis.kind==='horizontal'?0:1,a=draft.points[selectedEdge],b=draft.points[(selectedEdge+1)%draft.points.length];
  if(b[k]===a[k]){constraintNotice(L('Sisi runtuh; perbaiki geometri lebih dulu.','Collapsed edge; repair the geometry first.'),true);return}
  addConstraint({kind:'length',edge:selectedEdge,delta:Math.sign(b[k]-a[k])*value});
 };
 $('skFixVertex').onclick=()=>addConstraint({kind:'fixed',vertex:constraintVertex,position:draft.points[constraintVertex].slice()});
 $('skHoleMode').onclick=()=>{holeMode=!holeMode;holeCenter=null;holeIndex=-1;$('skInnerPanel').open=true;sync()};
 $('skHoleApply').onclick=()=>addHole({x:+$('skHoleX').value,y:+$('skHoleY').value,radius:+$('skHoleR').value},holeIndex);
 $('skHoleCancel').onclick=()=>{holeIndex=-1;holeCenter=null;draw()};
 $('skSave').onclick=()=>options.save(clone(draft)).catch(options.error);if($('skSaveTop'))$('skSaveTop').onclick=()=>$('skSave').click();
 $('skExtrude').onclick=()=>{try{if(!validDraft(draft))throw Error(L('Sketsa tidak valid','Invalid sketch'));options.extrude(profile(draft),clone(draft)).catch(options.error)}catch(e){options.error(e)}};
 $('skRevolve').onclick=()=>{try{let p=profile(draft),angle=+$('skAngle').value;if(draft.holes.length||draft.plane!=='XY'||draft.offset!==0||!p.points||p.points.some(v=>v[0]<0)||!Number.isFinite(angle)||angle<30||angle>360)throw Error(L('Gunakan profil tertutup pada X positif dan sudut 30–360°.','Use a closed profile on positive X and angle 30–360°.'));options.revolve({operation:'revolve',points:p.points,angle},clone(draft)).catch(options.error)}catch(e){options.error(e)}};
 $('skExtrudeTop').onclick=()=>$('skExtrude').click();$('skRevolveTop').onclick=()=>{let p=$('skRevolve').closest('details');p.open=true;p.scrollIntoView({block:'nearest'})};
 $('skBack').onclick=options.back;
 let ro=new ResizeObserver(resize);ro.observe(canvas.parentElement);sync();resize();if(draft.closed||options.facePlane)fit();
 return ()=>{disposed=true;document.removeEventListener('keydown',historyKey);ro.disconnect()}
}
