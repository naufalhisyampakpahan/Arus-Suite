/* A lightweight XY sketch editor. Millimetres are model coordinates, not pixels.
 * The OCC worker validates and creates the B-Rep; this canvas is only the sketch UI.
 */
const clone=x=>JSON.parse(JSON.stringify(x));
export const newSketch=()=>({mode:'polygon',points:[],center:null,radius:0,height:150,snap:5,closed:false});
export function sketchFromCAD(p){
 if(!p)return null;
 if(p.shape==='extrude')return {...newSketch(),points:clone(p.points),height:p.height,closed:true};
 if(p.shape==='circle_extrude')return {...newSketch(),mode:'circle',center:[p.cx,p.cy],radius:p.radius,height:p.height,closed:true};
 return null;
}
export function profile(d){
 if(!d.closed)throw Error('Close the sketch before extrusion / Tutup sketsa sebelum ekstrusi.');
 if(!Number.isFinite(d.height)||d.height<10||d.height>1000)throw Error('Extrusion height 10–1000 mm.');
 if(d.mode==='circle'){
  if(!d.center||d.radius<3||d.radius>500)throw Error('Circle radius 3–500 mm.');
  return {shape:'circle_extrude',cx:d.center[0],cy:d.center[1],radius:d.radius,height:d.height}
 }
 let pts=d.points;
 if(d.mode==='rectangle'){
  if(pts.length!==2)throw Error('Rectangle requires two corners.');
  let [[x,y],[u,v]]=pts;pts=[[x,y],[u,y],[u,v],[x,v]];
 }
 if(pts.length<3||pts.length>20)throw Error('Polygon requires 3–20 vertices.');
 return {shape:'extrude',points:clone(pts),height:d.height};
}
function poly(d){
 if(d.mode==='rectangle'&&d.points.length===2){let [[x,y],[u,v]]=d.points;return [[x,y],[u,y],[u,v],[x,v]]}
 return d.points;
}
function measure(d){
 if(d.mode==='circle'&&d.center&&d.radius>0)return {area:Math.PI*d.radius*d.radius,perimeter:2*Math.PI*d.radius,w:d.radius*2,h:d.radius*2};
 let p=poly(d);if(!p.length)return {area:0,perimeter:0,w:0,h:0};
 let area=0,perimeter=0;
 for(let i=0;i<p.length;i++){let q=p[(i+1)%p.length];area+=p[i][0]*q[1]-p[i][1]*q[0];if(i<p.length-1||d.closed)perimeter+=Math.hypot(q[0]-p[i][0],q[1]-p[i][1]);}
 let w=Math.max(...p.map(x=>x[0]))-Math.min(...p.map(x=>x[0])),h=Math.max(...p.map(x=>x[1]))-Math.min(...p.map(x=>x[1]));
 return {area:Math.abs(area)/2,perimeter,w,h}
}
function validDraft(d){
 if(d.mode==='circle')return d.closed&&d.center&&d.radius>=3&&d.radius<=500&&Math.abs(d.center[0])+d.radius<=1000&&Math.abs(d.center[1])+d.radius<=1000;
 let p=poly(d);if(!d.closed||p.length<3||p.length>20||measure(d).area<25)return false;
 if(new Set(p.map(x=>x.join(','))).size!==p.length)return false;
 const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 for(let i=0;i<p.length;i++)for(let j=i+2;j<p.length;j++){if(i===0&&j===p.length-1)continue;let a=p[i],b=p[(i+1)%p.length],c=p[j],e=p[(j+1)%p.length];
  if(orient(a,b,c)*orient(a,b,e)<=0&&orient(c,e,a)*orient(c,e,b)<=0&&[0,1].every(k=>Math.max(Math.min(a[k],b[k]),Math.min(c[k],e[k]))<=Math.min(Math.max(a[k],b[k]),Math.max(c[k],e[k]))))return false;
 }
 return p.every(q=>q.every(x=>Math.abs(x)<=1000&&Number.isFinite(x)));
}
export function mountSketch(host,properties,draft,options){
 const L=options.L,fmt=(x,n=2)=>Number(x).toLocaleString(options.lang==='en'?'en-US':'id-ID',{maximumFractionDigits:n});
 let undo=[],cursor=null,selected=-1,moveHandle=false,scale=2.2,ox=0,oy=0,w=1,h=1,disposed=false,drag=null;
 const old=()=>undo.push(clone(draft));function replace(v){Object.assign(draft,clone(v))}
 const label={polygon:L('Poligon','Polygon'),rectangle:L('Persegi panjang','Rectangle'),circle:L('Lingkaran','Circle')};
 host.className='centralbody dark sketch-host';
 host.innerHTML='<div class="sketch-toolbar"><button id="skPolygon" data-sk="polygon">╱ '+label.polygon+'</button><button id="skRectangle" data-sk="rectangle">□ '+label.rectangle+'</button><button id="skCircle" data-sk="circle">○ '+label.circle+'</button><button id="skUndo">↶ '+L('Urungkan','Undo')+'</button><button id="skFit">'+L('Pas','Fit')+'</button><button id="skReset">'+L('Hapus sketsa','Clear sketch')+'</button></div><div class="sketch-canvas-wrap"><canvas id="sketchCanvas" aria-label="XY sketch canvas"></canvas><div class="sketch-plane">XY / mm</div><div id="skHint"></div><div id="skCrosshair"></div></div><div class="sketch-status" id="skStatus"></div>';
 properties.innerHTML='<div class="sketch-heading"><small>ARUS CAD / XY</small><h3>'+L('Sketsa parametrik','Parametric sketch')+'</h3></div><p class="sk-minihelp">'+L('Klik untuk menggambar. Poligon ditutup dengan tombol; persegi/lingkaran cukup dua klik.','Click to draw. Close polygon with button; rectangle/circle take two clicks.')+'</p><label class="field"><span>'+L('Snap grid (mm)','Grid snap (mm)')+'</span><select id="skSnap">'+[0,1,2,5,10,20].map(v=>'<option value="'+v+'">'+(v===0?L('Bebas','Off'):v+' mm')+'</option>').join('')+'</select></label><div id="skMeasure"></div><div class="sk-actions"><button id="skClose" class="outline">'+L('TUTUP SKETSA','CLOSE SKETCH')+'</button><label class="field"><span>'+L('Tinggi ekstrusi (mm)','Extrusion height (mm)')+'</span><input id="skHeight" type="number" min="10" max="1000" step="1"></label><button id="skExtrude" class="black">'+L('EKSTRUSI → CAD 3D','EXTRUDE → 3D CAD')+'</button><details class="sk-precision"><summary>'+L('REVOLVE / PUTAR PROFIL','REVOLVE PROFILE')+'</summary><label class="field"><span>'+L('Sudut putar (°)','Revolve angle (°)')+'</span><input id="skAngle" type="number" min="30" max="360" value="180"></label><button id="skRevolve" class="black">'+L('PUTAR PADA SUMBU Y','REVOLVE ABOUT Y')+'</button><p class="subtle">'+L('Profil harus seluruhnya berada pada sisi X positif.','Profile must lie entirely on positive X.')+'</p></details><button id="skSave" class="outline">'+L('SIMPAN DRAF','SAVE DRAFT')+'</button></div><details class="sk-precision"><summary>'+L('EDIT TITIK & DIMENSI','EDIT POINTS & DIMENSIONS')+'</summary><div class="sk-edit"><strong>'+L('Titik / ukuran presisi','Precision coordinate / size')+'</strong><select id="skVertex"></select><label class="field"><span>X (mm)</span><input id="skX" type="number" step="any" value="0"></label><label class="field"><span>Y (mm)</span><input id="skY" type="number" step="any" value="0"></label><label id="skRadField" class="field"><span>'+L('Radius (mm)','Radius (mm)')+'</span><input id="skRadius" type="number" min="3" max="500" step="any"></label><button id="skApplyPoint" class="outline">'+L('TERAPKAN TITIK','APPLY POINT')+'</button></div></details><button id="skBack" class="outline">'+L('KEMBALI KE MODEL 3D','BACK TO 3D MODEL')+'</button><p class="subtle">'+L('Klik kanan-drag untuk menggeser, scroll untuk zoom.','Right-drag to pan, scroll to zoom.')+'</p>';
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
   draft.points.forEach(handle);
  }
  if(cursor){let [x,y]=toScreen(cursor);line([x-9,y],[x+9,y],'#f9d94e');line([x,y-9],[x,y+9],'#f9d94e')}
  $('skCrosshair').textContent=cursor?'X '+fmt(cursor[0])+'  ·  Y '+fmt(cursor[1])+' mm':'';
 }
 function resize(){let r=canvas.parentElement.getBoundingClientRect();w=Math.max(1,r.width);h=Math.max(1,r.height);let dpr=Math.min(devicePixelRatio,1.5);canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()}
 function fit(){let p=draft.mode==='circle'&&draft.center?[[draft.center[0]-draft.radius,draft.center[1]-draft.radius],[draft.center[0]+draft.radius,draft.center[1]+draft.radius]]:poly(draft);
  if(!p.length){scale=2.2;panX=panY=0}else{let x0=Math.min(...p.map(v=>v[0])),x1=Math.max(...p.map(v=>v[0])),y0=Math.min(...p.map(v=>v[1])),y1=Math.max(...p.map(v=>v[1]));scale=Math.max(.2,Math.min(12,(w-110)/Math.max(1,x1-x0),(h-100)/Math.max(1,y1-y0)));panX=-(x0+x1)/2*scale;panY=(y0+y1)/2*scale}draw()
 }
 function pointInputs(){
  let choices=draft.mode==='circle'?[...draft.center?[['0',L('Pusat','Center')]]:[],['new',L('Pusat baru','New center')]]:draft.points.map((_,i)=>[String(i),L('Titik','Point')+' '+(i+1)]).concat([['new',L('Tambah titik','Add point')]]);
  $('skVertex').innerHTML=choices.map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('');
  let coord=selected>=0?(draft.mode==='circle'?draft.center:draft.points[selected]):null;
  $('skVertex').value=coord?String(draft.mode==='circle'?0:selected):'new';$('skX').value=coord?coord[0]:0;$('skY').value=coord?coord[1]:0;$('skRadius').value=draft.radius||30;$('skRadField').hidden=draft.mode!=='circle';
 }
 function sync(updateInputs=true){
  let m=measure(draft),ok=validDraft(draft)&&Number.isFinite(draft.height)&&draft.height>=10&&draft.height<=1000;
  document.querySelectorAll('[data-sk]').forEach(b=>b.classList.toggle('chosen',b.dataset.sk===draft.mode));
  $('skSnap').value=draft.snap;$('skHeight').value=draft.height;
  $('skStatus').textContent=(draft.closed?(ok?L('PROFIL TERTUTUP · SIAP EKSTRUSI','CLOSED PROFILE · READY TO EXTRUDE'):L('PROFIL TIDAK VALID · PERIKSA DIMENSI','INVALID PROFILE · CHECK DIMENSIONS')):L('SKETSA TERBUKA','OPEN SKETCH'))+'   |   '+L('Area','Area')+' '+fmt(m.area)+' mm²   |   '+L('Keliling','Perimeter')+' '+fmt(m.perimeter)+' mm';
  $('skStatus').classList.toggle('sk-valid',!!ok);
  $('skMeasure').innerHTML='<div class="sk-metrics"><div><small>'+L('Lebar','Width')+'</small><strong>'+fmt(m.w)+' mm</strong></div><div><small>'+L('Tinggi','Height')+'</small><strong>'+fmt(m.h)+' mm</strong></div><div><small>'+L('Luas','Area')+'</small><strong>'+fmt(m.area)+' mm²</strong></div><div><small>'+L('Volume ekstrusi','Extruded volume')+'</small><strong>'+fmt(m.area*draft.height/1000,1)+' cm³</strong></div></div>';
  $('skExtrude').disabled=!ok||!options.cadAvailable;$('skRevolve').disabled=!ok||!options.cadAvailable||draft.mode==='circle'||poly(draft).some(p=>p[0]<0);$('skClose').disabled=draft.mode!=='polygon'||draft.closed||draft.points.length<3;
  $('skUndo').disabled=!undo.length;
  $('skHint').textContent=draft.closed?L('Klik pegangan untuk edit dimensi','Click handle to edit dimensions'):draft.mode==='polygon'?L('Klik titik-titik profil, lalu tutup','Click profile vertices, then close'):draft.mode==='rectangle'?L('Klik dua sudut berlawanan','Click two opposite corners'):L('Klik pusat, lalu radius','Click center and radius');
  if(updateInputs)pointInputs();draw()
 }
 function addPoint(q){if(draft.mode==='circle'){if(!draft.center){old();draft.center=q;selected=0}else if(!draft.closed){let r=Math.hypot(q[0]-draft.center[0],q[1]-draft.center[1]);if(r>=3&&r<=500){old();draft.radius=+r.toFixed(3);draft.closed=true;selected=0}}}
  else if(draft.mode==='rectangle'){if(!draft.closed){old();draft.points.push(q);selected=draft.points.length-1;if(draft.points.length===2)draft.closed=true}}
  else if(!draft.closed){if(draft.points.length>=3&&Math.hypot(q[0]-draft.points[0][0],q[1]-draft.points[0][1])*scale<10){old();draft.closed=true}
   else if(draft.points.length<20&&!draft.points.some(v=>v[0]===q[0]&&v[1]===q[1])){old();draft.points.push(q);selected=draft.points.length-1}}
  sync()
 }
 function nearest(q){let pts=draft.mode==='circle'&&draft.center?[draft.center,...(draft.closed?[[draft.center[0]+draft.radius,draft.center[1]]]:[])]:draft.points;let best=-1,dist=12;for(let i=0;i<pts.length;i++){let d=Math.hypot(q[0]-pts[i][0],q[1]-pts[i][1])*scale;if(d<dist){best=i;dist=d}}return best}
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.onpointerdown=e=>{let q=toModel(e,false);if(e.button===1||e.button===2){drag={kind:'pan',x:e.clientX,y:e.clientY,px:panX,py:panY};canvas.setPointerCapture(e.pointerId);return}if(e.button!==0)return;let near=nearest(q);
  if(draft.closed&&near>=0){selected=draft.mode==='circle'?0:near;drag={kind:'handle',idx:near,from:clone(draft),x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);sync();return}
  if(!draft.closed)addPoint(toModel(e));
  else{selected=-1;sync()}
 };
 canvas.onpointermove=e=>{cursor=toModel(e);if(drag?.kind==='pan'){panX=drag.px+e.clientX-drag.x;panY=drag.py+e.clientY-drag.y}
  else if(drag?.kind==='handle'){let q=cursor;if(draft.mode==='circle'){if(drag.idx===0)draft.center=q;else draft.radius=+Math.hypot(q[0]-draft.center[0],q[1]-draft.center[1]).toFixed(3)}else draft.points[drag.idx]=q;sync(false)}draw()};
 canvas.onpointerup=e=>{if(drag?.kind==='handle'&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>2){undo.push(drag.from);sync()}drag=null};
 canvas.onpointerleave=()=>{if(!drag){cursor=null;draw()}};
 canvas.onwheel=e=>{e.preventDefault();const r=canvas.getBoundingClientRect(),px=e.clientX-r.left,py=e.clientY-r.top,q=toModel(e,false);scale=Math.max(.2,Math.min(16,scale*Math.exp(-e.deltaY*.001)));panX=px-w/2-q[0]*scale;panY=py-h/2+q[1]*scale;draw()};
 document.querySelectorAll('[data-sk]').forEach(b=>b.onclick=()=>{if(draft.mode===b.dataset.sk)return;old();replace({...newSketch(),mode:b.dataset.sk,height:draft.height,snap:draft.snap});selected=-1;sync()});
 $('skSnap').onchange=()=>{draft.snap=+$('skSnap').value;sync(false)};$('skHeight').onchange=()=>{draft.height=+$('skHeight').value;sync(false)};
 $('skUndo').onclick=()=>{if(undo.length){replace(undo.pop());selected=-1;sync()}};
 $('skReset').onclick=()=>{old();replace({...newSketch(),mode:draft.mode,height:draft.height,snap:draft.snap});selected=-1;sync()};
 $('skFit').onclick=fit;$('skClose').onclick=()=>{if(draft.points.length>=3){old();draft.closed=true;sync()}};
 $('skVertex').onchange=()=>{selected=$('skVertex').value==='new'?-1:+$('skVertex').value;pointInputs();draw()};
 $('skApplyPoint').onclick=()=>{let q=[+$('skX').value,+$('skY').value];if(!q.every(x=>Number.isFinite(x)&&Math.abs(x)<=1000)){options.error(Error(L('Koordinat harus dalam ±1000 mm','Coordinates must be within ±1000 mm')));return}
  if(draft.mode==='circle'){let r=+$('skRadius').value;if(!Number.isFinite(r)||r<3||r>500){options.error(Error('Radius 3–500 mm'));return}old();draft.center=q;draft.radius=r;draft.closed=true;selected=0;sync()}
  else if(selected>=0&&selected<draft.points.length){old();draft.points[selected]=q;sync()}else if(!draft.closed)addPoint(q)
  else options.error(Error(L('Pilih titik yang ada untuk diedit, atau hapus sketsa.','Select an existing vertex to edit, or clear the sketch.')))
 };
 $('skSave').onclick=()=>options.save(clone(draft)).catch(options.error);
 $('skExtrude').onclick=()=>{try{if(!validDraft(draft))throw Error(L('Sketsa tidak valid','Invalid sketch'));options.extrude(profile(draft),clone(draft)).catch(options.error)}catch(e){options.error(e)}};
 $('skRevolve').onclick=()=>{try{let p=profile(draft),angle=+$('skAngle').value;if(!p.points||p.points.some(v=>v[0]<0)||!Number.isFinite(angle)||angle<30||angle>360)throw Error(L('Gunakan profil tertutup pada X positif dan sudut 30–360°.','Use a closed profile on positive X and angle 30–360°.'));options.revolve({operation:'revolve',points:p.points,angle},clone(draft)).catch(options.error)}catch(e){options.error(e)}};
 $('skBack').onclick=options.back;
 let ro=new ResizeObserver(resize);ro.observe(canvas.parentElement);sync();resize();if(draft.closed)fit();
 return ()=>{disposed=true;ro.disconnect()}
}
