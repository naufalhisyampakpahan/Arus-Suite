import {renderNativeSchema} from "./native-schema.js";
import {renderNativeExpression} from "./native-expression.js";
/* Native inspection centre: explicit migration creates a new case; never starts a solve. */
export function openNativeInspector(o,initial='engine',initialCode=''){
 const {$,L,esc,field,select,btn,bind,api,getState,csvDownload,openEditor,refreshAll}=o,d=$('dialogContent'),dialog=$('dialog');
 let seq=0,tab=initial,inventory=null,registry=null,result=null,resultProject=null,lastOptions={},page=0,search=initialCode,severity='all',diffSearch='',diffStatus='different',estimate=null,migration=null;
 const sev=s=>({error:L('Galat','Error'),warning:L('Peringatan','Warning'),note:L('Catatan','Note')})[s]||s;
 const hint=c=>({
  CASE001:L('Sintaks TOML tidak valid. Periksa kurung, kutip, atau tanda sama dengan pada lokasi yang dilaporkan.','Invalid TOML syntax. Check brackets, quotes, or equals signs at the reported location.'),
  CASE002:L('Nama parameter tidak dikenal engine. Cocokkan nama pada editor dengan skema dan versi FoehnCraft.','The engine does not recognize this key. Compare its name with the schema and FoehnCraft version.'),
  CASE003:L('Tipe nilai atau pilihan tidak cocok. Periksa apakah parameter membutuhkan angka, teks, boolean, atau pilihan tertentu.','The value type or choice is invalid. Check whether the key expects a number, text, boolean, or a specific choice.'),
  CASE004:L('Nilai di luar rentang yang didukung. Periksa satuan dan batas parameter.','The value is outside the supported range. Check its units and limits.'),
  CASE005:L('Pengaturan tidak kompatibel satu sama lain. Periksa kombinasi model fisika dan numerik yang disebut native.','Settings are incompatible. Check the combinations of physical and numerical models named by the engine.'),
  CASE006:L('Berkas input tidak dapat dibaca. Periksa nama dan lokasi aset kasus Anda, bukan membuat berkas kosong pengganti.','An input file cannot be read. Check the case asset name and location rather than creating an empty replacement.'),
  CASE007:L('Berkas berada di luar ruang lingkup proyek. Simpan aset yang memang diperlukan di dalam folder proyek dan gunakan referensi yang benar.','A file is outside the project scope. Keep required assets in the project folder and use a correct reference.'),
  CASE008:L('Override tidak dapat diterapkan. Periksa nilai preview dan pengaturan asli.','The override cannot be applied. Check the preview value and saved settings.'),
  CASE009:L('Parameter wajib belum ada. Periksa bagian yang diminta oleh pesan native.','A required key is missing. Review the section named by the native message.')
 })[c]||L('Baca pesan native dan arti kode sebelum menentukan perbaikan.','Read the native message and code meaning before choosing a fix.');
 const status=s=>({added:L('Ditambahkan native','Added by native'),removed:L('Tidak ada pada hasil','Not in resolved output'),changed:L('Berbeda','Changed'),unchanged:L('Sama','Unchanged')})[s]||s;
 const pathText=a=>a.map(k=>/^[A-Za-z0-9_-]+$/.test(k)?k:JSON.stringify(k)).join('.');
 const save=(name,body,type='application/json')=>{const url=URL.createObjectURL(new Blob([body],{type})),a=document.createElement('a');a.download=name;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 const jsonSave=(n,v)=>save(n,JSON.stringify(v,null,2));
 function still(n){return n===seq&&dialog.open&&!!$('nativePanel')}
 function nav(next){tab=next;render()}
 function err(message){return '<div class="inspector-error" role="alert">'+esc(message)+'</div>'}
 function render(){
  const n=++seq;page=0;
  d.innerHTML='<div class="cap-title"><div><small>ARUS / NATIVE INSPECTOR</small><h3>'+L('INSPEKSI ENGINE & INPUT','ENGINE & INPUT INSPECTOR')+'</h3></div>'+btn(L('TUTUP','CLOSE'),'nativeClose','outline')+'</div><div class="inspector-tabs" aria-label="'+L('Jenis inspeksi','Inspection type')+'">'+[['engine',L('01 ENGINE','01 ENGINE')],['diag',L('02 KODE DIAGNOSTIK','02 DIAGNOSTIC CODES')],['case',L('03 INPUT EFEKTIF','03 EFFECTIVE INPUT')],['estimate',L('04 BIAYA RUN','04 RUN COST')],['upgrade',L('05 MIGRASI FORMAT','05 FORMAT MIGRATION')],['expression',L('06 EKSPRESI','06 EXPRESSION')],['schema',L('07 SKEMA NATIVE','07 NATIVE SCHEMA')]].map(([k,label])=>'<button data-native-tab="'+k+'" class="'+(tab===k?'chosen':'outline')+'" aria-pressed="'+(tab===k)+'">'+esc(label)+'</button>').join('')+'</div><div id="nativePanel"></div>';
  if(!dialog.open)dialog.showModal();bind('nativeClose',()=>dialog.close());d.querySelectorAll('[data-native-tab]').forEach(b=>b.onclick=()=>nav(b.dataset.nativeTab));
  if(tab==='engine')loadEngine(n);else if(tab==='diag')loadRegistry(n);else if(tab==='estimate')renderEstimate();else if(tab==='upgrade')renderMigration();else if(tab==='expression')renderNativeExpression({$,L,esc,field,select,btn,bind,api,getState,csvDownload,jsonSave,err,still,nextSeq:()=>++seq,explain:code=>{search=code;severity='all';nav('diag')}});else if(tab==='schema')renderNativeSchema({$,L,esc,field,select,btn,bind,api,getState,jsonSave,err,still,nextSeq:()=>++seq});else renderCase();
 }
 function metric(k,v){return '<div><small>'+esc(k)+'</small><strong>'+esc(v??'—')+'</strong></div>'}
 async function loadEngine(n){
  $('nativePanel').innerHTML='<p role="status">'+L('Membaca engine asli…','Reading original engine…')+'</p>';
  try{inventory=inventory||await api('native/inventory');if(!still(n))return;const i=inventory.info;
   $('nativePanel').innerHTML='<div class="inspector-section"><div class="inspector-metrics">'+metric(L('Versi engine','Engine version'),i.version)+metric(L('Platform','Platform'),i.platform)+metric(L('Thread pool native','Native thread pool'),i.threads)+metric(L('MPI ranks','MPI ranks'),i.ranks)+'</div><p><strong>CPU:</strong> '+esc(i.cpu)+'</p><p class="subtle">Commit: '+esc(i.commit)+' · '+L('Fitur build','Build features')+': '+esc(i.features.join(', ')||'—')+'</p><h4>'+L('Backend yang tersedia di build ini','Backends advertised by this build')+'</h4><div class="inspector-backends"><div><small>'+L('SOLVER ALIRAN','FLOW SOLVER')+'</small><strong id="nativeFlowBackends">'+esc(inventory.flow_backends.join(' · ')||'—')+'</strong></div><div><small>'+L('KERNEL / STUDI NUMERIK','KERNEL / NUMERICAL STUDIES')+'</small><strong id="nativeKernelBackends">'+esc(inventory.kernel_backends.join(' · ')||'—')+'</strong></div></div><p class="inspector-note">'+L('Backend tertera berarti dikompilasi atau diiklankan engine. Bukan jaminan GPU terdeteksi, kompatibel, atau pernah berhasil menjalankan simulasi. Arus tidak berpindah backend otomatis.','An advertised backend means the engine reports it in this build. It is not proof of compatible GPU hardware or a successful solve. Arus does not switch backends automatically.')+'</p>'+ '<div class="inspector-pager">'+btn('JSON NATIVE','nativeEngineJSON','outline')+btn(L('BACA ULANG','REFRESH'),'nativeEngineRefresh','outline')+'</div></div>';
   bind('nativeEngineJSON',()=>jsonSave('Arus-engine-inventory.json',inventory));bind('nativeEngineRefresh',()=>{inventory=null;render()})
  }catch(e){if(still(n))$('nativePanel').innerHTML=err(e.message||e)}
 }
 function codeChips(){
  const st=getState(),log=(st.logs||[]).slice(-300).join('\n'),set=new Set((st.summary?.diagnostics||[]).map(x=>x.code));
  for(const c of registry.codes)if(new RegExp('(?:^|[^A-Z0-9_])'+c.code+'(?:$|[^A-Z0-9_])').test(log))set.add(c.code);
  const rows=registry.codes.filter(x=>set.has(x.code));
  return rows.length?'<p class="subtle">'+L('Kode ditemukan di log/diagnostik aktif (bukan diagnosis otomatis):','Codes found in current logs/diagnostics (not an automatic diagnosis):')+'</p><div class="inspector-chiplist">'+rows.map(c=>'<button class="outline" data-native-code="'+esc(c.code)+'">'+esc(c.code)+'</button>').join('')+'</div>':'';
 }
 async function loadRegistry(n){
  $('nativePanel').innerHTML='<p role="status">'+L('Membaca daftar diagnostik native…','Reading native diagnostic registry…')+'</p>';
  try{registry=registry||await api('native/diagnostics');if(!still(n))return;
   const count=s=>registry.codes.filter(r=>r.severity===s).length;
   $('nativePanel').innerHTML='<div class="inspector-section"><div class="inspector-metrics">'+metric(L('Total kode','Total codes'),registry.codes.length)+metric(L('Galat','Errors'),count('error'))+metric(L('Peringatan','Warnings'),count('warning'))+metric(L('Catatan','Notes'),count('note'))+'</div><p class="subtle">'+L('Arti dan tingkat keparahan asli dari FoehnCraft. Pesan dalam bahasa engine; tingkat standar tidak sama dengan bukti kegagalan kasus saat ini.','Original meanings and usual severities from FoehnCraft. Engine text is unchanged; usual severity is not proof that the current case failed.')+'</p>'+codeChips()+'<div class="inspector-filters">'+field(L('Cari kode atau arti','Search code or meaning'),'nativeDiagSearch',search)+select(L('Keparahan','Severity'),'nativeDiagSeverity',[['all',L('Semua','All')],['error',sev('error')],['warning',sev('warning')],['note',sev('note')]],severity)+'</div><p id="nativeDiagCount" role="status" class="subtle"></p><div id="nativeDiagList" class="inspector-list" tabindex="0"></div><div class="inspector-pager">'+btn('‹ '+L('Sebelumnya','Previous'),'nativeDiagPrev','outline')+btn(L('Berikutnya','Next')+' ›','nativeDiagNext','outline')+btn('JSON NATIVE','nativeCodesJSON','outline')+'</div></div>';
   function draw(){
    search=$('nativeDiagSearch').value;severity=$('nativeDiagSeverity').value;
    const q=search.trim().toLowerCase(),rows=registry.codes.filter(r=>(severity==='all'||r.severity===severity)&&(!q||(r.code+' '+r.title).toLowerCase().includes(q))),size=40;
    page=Math.min(page,Math.max(0,Math.ceil(rows.length/size)-1));$('nativeDiagCount').textContent=rows.length+' / '+registry.codes.length+' · '+L('Halaman','Page')+' '+(page+1)+' / '+Math.max(1,Math.ceil(rows.length/size));
    $('nativeDiagList').innerHTML=rows.slice(page*size,(page+1)*size).map(r=>'<article data-diag-code="'+esc(r.code)+'" class="inspector-code"><strong>'+esc(r.code)+'</strong> <span class="inspector-severity '+esc(r.severity)+'">'+esc(sev(r.severity))+'</span><p>'+esc(r.title)+'</p></article>').join('')||'<p>'+L('Tidak ada kode yang cocok.','No matching codes.')+'</p>';
    $('nativeDiagList').scrollTop=0;$('nativeDiagPrev').disabled=page===0;$('nativeDiagNext').disabled=(page+1)*size>=rows.length;
   }
   for(const id of ['nativeDiagSearch','nativeDiagSeverity'])$(id).oninput=()=>{page=0;draw()};
   bind('nativeDiagPrev',()=>{page--;draw()});bind('nativeDiagNext',()=>{page++;draw()});
   bind('nativeCodesJSON',()=>jsonSave('Arus-native-diagnostic-codes.json',registry));
   d.querySelectorAll('[data-native-code]').forEach(b=>b.onclick=()=>{$('nativeDiagSearch').value=b.dataset.nativeCode;$('nativeDiagSeverity').value='all';page=0;draw()});draw()
  }catch(e){if(still(n))$('nativePanel').innerHTML=err(e.message||e)}
 }
 function renderMigration(){
  const st=getState(),running=st.phase==='running'||st.study?.status==='running',noMesh=st.cad&&!st.cad.mesh_ready,disabled=!!(running||noMesh);
  $('nativePanel').innerHTML='<div class="inspector-section"><p><strong>'+esc(st.project.name)+'</strong> · '+esc(st.project.case)+'</p><p class="inspector-note">'+L('Format kasus lama dapat memiliki arti parameter yang berbeda, terutama tekanan gauge dan absolut sejak 0.7. Native FoehnCraft memeriksa salinan sementara. Lihat apa yang berubah sebelum menerapkan.','Legacy case formats may differ in parameter semantics, especially gauge and absolute pressure since 0.7. Native FoehnCraft checks a temporary copy. Review changes before applying.')+'</p>'+btn(L('PRATINJAU MIGRASI NATIVE','PREVIEW NATIVE MIGRATION'),'nativeUpgradeRun','black',disabled)+(disabled?'<p class="warn">'+(running?L('Tunggu run atau studi selesai.','Wait for the run or study to finish.'):L('Buat mesh CAD aktif terlebih dahulu.','Generate the active CAD mesh first.'))+'</p>':'')+'<div id="nativeUpgradeStatus" role="status"></div><div id="nativeUpgradeOutput"></div></div>';
  bind('nativeUpgradeRun',runMigration);
  if(!disabled&&migration&&migration.revision_token===st.revision_token&&migration.project_id===st.project.id)displayMigration();
 }
 async function runMigration(){
  migration=null;$('nativeUpgradeOutput').innerHTML='';$('nativeUpgradeRun').disabled=true;const n=++seq,st=getState();$('nativeUpgradeStatus').textContent=L('Memeriksa format kasus asli…','Inspecting original case format…');
  try{const r=await api('native/upgrade',{mode:'preview'}),now=await api('state');if(!still(n))return;
   if(r.revision_token!==now.revision_token||r.revision_token!==st.revision_token||r.project_id!==st.project.id)throw Error(L('Kasus berubah. Pratinjau ulang.','Case changed. Preview again.'));
   migration=r;$('nativeUpgradeStatus').textContent='';displayMigration();
  }catch(e){if(still(n))$('nativeUpgradeStatus').innerHTML=err(e.message||e)}
  finally{if(still(n))$('nativeUpgradeRun').disabled=false}
 }
 function displayMigration(){
  const a=migration;
  $('nativeUpgradeOutput').innerHTML='<div id="nativeUpgradeVerdict" class="inspector-ok">'+(a.changed?L('PEMBARUAN FORMAT TERSEDIA','FORMAT UPGRADE AVAILABLE'):L('FORMAT SUDAH TERKINI','FORMAT IS CURRENT'))+' · '+esc(a.source_format??L('Tidak dinyatakan','Not declared'))+' → '+esc(a.target_format)+'</div><p class="subtle">'+L('Pemeriksaan format native lulus; bukan pemeriksaan mesh atau solver.','Native format check passed; this is not mesh or solver validation.')+'</p>'+a.notes.map(v=>'<p class="inspector-note">'+esc(v)+'</p>').join('')+(a.changed?'<div class="inspector-list" tabindex="0"><table class="table inspector-diff"><thead><tr><th>'+L('Parameter','Parameter')+'</th><th>'+L('Asli','Original')+'</th><th>'+L('Salinan native','Native copy')+'</th></tr></thead><tbody>'+a.comparison.map(r=>'<tr><td>'+esc(pathText(r.path))+'</td><td>'+esc(r.before??'—')+'</td><td>'+esc(r.after??'—')+'</td></tr>').join('')+'</tbody></table></div><details><summary>'+L('Lihat diff baris asli','View exact line diff')+'</summary><pre class="inspector-list" tabindex="0">'+esc(a.diff)+'</pre></details><p class="inspector-note">'+L('Terapkan sebagai revisi TOML baru dalam folder yang sama. Berkas asli, mesh dan run lama tetap tersimpan. Hasil lama tidak lagi dianggap hasil revisi baru. Setelah itu jalankan precheck.','Apply as a new TOML revision in the same folder. Original file, mesh and old runs remain. Old results are no longer treated as results of the new revision. Run precheck afterward.')+'</p><label><input id="nativeUpgradeConfirm" type="checkbox"> '+L('Saya telah meninjau perubahan dan ingin mengaktifkan salinan baru.','I reviewed the changes and want to activate the new copy.')+'</label>'+btn(L('BUAT & AKTIFKAN SALINAN','CREATE & ACTIVATE COPY'),'nativeUpgradeApply','black',true):'')+btn('JSON NATIVE','nativeUpgradeJSON','outline');
  bind('nativeUpgradeJSON',()=>jsonSave('Arus-native-case-migration.json',a));
  if(a.changed){$('nativeUpgradeConfirm').onchange=()=>{$('nativeUpgradeApply').disabled=!$('nativeUpgradeConfirm').checked};bind('nativeUpgradeApply',applyMigration)}
 }
 async function applyMigration(){
  if(!migration||!$('nativeUpgradeConfirm').checked)return;const a=migration,n=++seq;$('nativeUpgradeApply').disabled=true;$('nativeUpgradeRun').disabled=true;$('nativeUpgradeConfirm').disabled=true;
  $('nativeUpgradeStatus').textContent=L('Membuat salinan dan memeriksa native resolver…','Creating copy and checking native resolver…');
  try{const now=await api('state');if(!still(n))return;if(now.revision_token!==a.revision_token)throw Error(L('Pratinjau kedaluwarsa. Ulangi.','Preview is stale. Repeat.'));
   const r=await api('native/upgrade',{mode:'apply',case_sha256:a.case_sha256,candidate_sha256:a.candidate_sha256});if(!still(n))return;migration=null;await refreshAll();if(!still(n))return;
   renderMigration();$('nativeUpgradeStatus').innerHTML='<div class="inspector-ok">'+L('SALINAN BARU AKTIF · ASLI TETAP TERSIMPAN','NEW COPY ACTIVE · ORIGINAL PRESERVED')+'<br>'+esc(r.new_case)+'<br>'+L('Native resolver lulus. Jalankan precheck sebelum solve.','Native resolver passed. Run precheck before solve.')+'</div>';
  }catch(e){if(still(n)){migration=null;$('nativeUpgradeOutput').innerHTML='';$('nativeUpgradeStatus').innerHTML=err(e.message||e);$('nativeUpgradeRun').disabled=false}}
 }
 function renderEstimate(){
  const st=getState(),running=st.phase==='running'||st.study?.status==='running',noMesh=st.cad&&!st.cad.mesh_ready;
  $('nativePanel').innerHTML='<div class="inspector-section"><p><strong>'+esc(st.project.name)+'</strong> · '+esc(st.project.case)+'</p><p class="inspector-note">'+L('Perkiraan asli FoehnCraft dari input & mesh aktif, sebelum solver berjalan. RAM host, memori GPU, ruang disk dan durasi bukan angka terukur. Tidak mengubah kasus; bukan pengganti precheck.','Original FoehnCraft estimate from active input and mesh before solving. Host RAM, GPU memory, disk volume and duration are estimates, not measurements. No case changes; not a substitute for precheck.')+'</p><div class="inspector-filters">'+field(L('Preview utas CPU (1–64, opsional)','Preview CPU threads (1–64, optional)'),'nativeEstimateThreads',lastOptions.threads??'','number','min="1" max="64" step="1"')+field(L('Preview iterasi maksimum (opsional)','Preview max iterations (optional)'),'nativeEstimateIterations',lastOptions.max_iterations??'','number','min="1" max="1000000" step="1"')+'</div>'+btn(L('HITUNG ESTIMASI','ESTIMATE RUN'),'nativeEstimateRun','black',!!(running||noMesh))+(running?'<p class="warn">'+L('Tunggu run/studi aktif selesai.','Wait until the current run/study finishes.')+'</p>':noMesh?'<p class="warn">'+L('Buat mesh CAD aktif dahulu; mesh lama tidak mewakili geometri baru.','Generate the active CAD mesh first; the old mesh does not represent the new geometry.')+'</p>':'')+'<p class="subtle">'+L('Preview ringan: hex/tet, annulus sederhana atau Gmsh ASCII lokal; batas konservatif 250.000 sel, bukan batas kemampuan solver.','Lightweight preview: hex/tet, simple annulus or local ASCII Gmsh; conservative 250,000-cell limit, not a solver capability limit.')+'</p><div id="nativeEstimateStatus" role="status"></div><div id="nativeEstimateOutput"></div></div>';
  bind('nativeEstimateRun',runEstimate);
  if(estimate&&estimate.project_id===st.project.id&&estimate.revision_token===st.revision_token)displayEstimate();
 }
 async function runEstimate(){
  estimate=null;$('nativeEstimateOutput').innerHTML='';const n=++seq,st=getState(),args={};
  for(const [id,k,hi] of [['nativeEstimateThreads','threads',64],['nativeEstimateIterations','max_iterations',1000000]]){
   const el=$(id);if(!el.value&&!el.validity.badInput)continue;const v=el.valueAsNumber;
   if(!Number.isInteger(v)||v<1||v>hi){$('nativeEstimateStatus').innerHTML=err(L('Masukkan bilangan bulat 1–','Enter an integer 1–')+hi+' · '+k);return}args[k]=v;
  }
  lastOptions=args;$('nativeEstimateRun').disabled=true;$('nativeEstimateStatus').innerHTML='<p role="status">'+L('Meminta native case.estimate…','Requesting native case.estimate…')+'</p>';
  try{
   const r=await api('native/estimate',args);if(!still(n))return;const now=await api('state');if(!still(n))return;
   if(now.project.id!==st.project.id||r.project_id!==now.project.id||now.revision_token!==st.revision_token||r.revision_token!==now.revision_token){$('nativeEstimateStatus').innerHTML=err(L('Proyek berubah. Hitung kembali dari input terkini.','Project changed. Re-estimate from the current input.'));return}
   estimate=r;$('nativeEstimateStatus').innerHTML='';displayEstimate();
  }catch(e){if(still(n)){const msg=String(e.message||e),guidance=msg.includes('250,000')?L('Perbesar ukuran sel atau kurangi refinement sampai batas preview terpenuhi.','Increase cell size or reduce refinement to fit the preview limit.'):msg.includes('ASCII Gmsh')?L('Gunakan mesh Gmsh ASCII lokal proyek, bukan berkas biner atau eksternal.','Use a project-local ASCII Gmsh mesh, not binary or external files.'):msg.includes('Resource preview supports')?L('Jenis konfigurasi ini belum tercakup preview ringan. Gunakan precheck native yang sesuai; tidak ada perubahan otomatis.','This configuration is not covered by lightweight preview. Use the appropriate native precheck; no automatic changes.'):'';$('nativeEstimateStatus').innerHTML=err(msg)+(guidance?'<p class="inspector-note">'+esc(guidance)+'</p>':'')}}
  finally{if(still(n))$('nativeEstimateRun').disabled=false}
 }
 const amount=v=>v==null?'—':Number(v).toLocaleString(undefined,{maximumFractionDigits:0});
 const mib=v=>v==null?'—':v===0?'0 B':v<1024?Number(v).toLocaleString(undefined,{maximumFractionDigits:2})+' B':v<1048576?Number(v/1024).toLocaleString(undefined,{maximumFractionDigits:2})+' KiB':v>=1073741824?Number(v/1073741824).toLocaleString(undefined,{maximumFractionDigits:2})+' GiB':Number(v/1048576).toLocaleString(undefined,{maximumFractionDigits:2})+' MiB';
 const cost=v=>v==null?L('Belum diketahui','Unknown'):Number(v).toLocaleString(undefined,{maximumFractionDigits:3});
 async function exportEstimate(kind){
  if(!estimate)return;const n=++seq,a=estimate;
  try{const now=await api('state');if(!still(n))return;
   if(now.project.id!==a.project_id||now.revision_token!==a.revision_token){estimate=null;$('nativeEstimateOutput').innerHTML='';$('nativeEstimateStatus').innerHTML=err(L('Proyek berubah. Hitung ulang sebelum mengekspor.','Project changed. Re-estimate before exporting.'));return}
   if(kind==='json')jsonSave('Arus-native-resource-estimate.json',a);
   else csvDownload('Arus-native-output-estimate.csv',[['native_output_group','count','bytes_each','estimated_total_bytes'],...a.native.result.outputs.map(row=>[row.name,row.count,row.bytes,row.count*row.bytes])]);
  }catch(e){if(still(n))$('nativeEstimateStatus').innerHTML=err(e.message||e)}
 }
 function displayEstimate(){
  const a=estimate,n=a.native,ok=n.status==='finished',r=n.result,diag=n.diagnostics||[],limits=n.limitations||[];
  let html='<div id="nativeEstimateVerdict" class="'+(ok?'inspector-ok':'inspector-error')+'">'+(ok?L('ESTIMASI NATIVE · BUKAN HASIL RUN','NATIVE ESTIMATE · NOT A RUN RESULT'):L('ESTIMASI DITOLAK NATIVE','NATIVE ESTIMATE REJECTED'))+' · '+L('Kode keluar ','Exit code ')+esc(n.exit_code)+'</div><p class="subtle">SHA-256: <code>'+esc(a.case_sha256.slice(0,16))+'…</code> · '+L('Override preview: ','Preview overrides: ')+esc(Object.keys(a.overrides).length?JSON.stringify(a.overrides):L('Tidak ada','None'))+'</p>';
  for(const [i,v] of diag.entries())html+='<article class="inspector-code"><strong>'+esc(v.code)+'</strong> <span class="inspector-severity '+esc(v.severity)+'">'+esc(sev(v.severity))+'</span><p>'+esc(v.message||JSON.stringify(v))+'</p><p class="inspector-note">'+esc(hint(v.code))+'</p>'+btn(L('LIHAT ARTI KODE','LOOK UP CODE'),'nativeEstimateExplain'+i,'outline')+'</article>';
  if(limits.length)html+='<p class="warn">'+L('Batasan native: ','Native limitations: ')+esc(JSON.stringify(limits))+'</p>';
  if(ok){
   const b=r.iteration_budget,kind=a.run_kind,stepLabel=kind==='steady'?L('Batas iterasi luar, bukan prediksi konvergensi','Outer iteration upper bound, not convergence prediction'):r.steps_approximate?L('Perkiraan langkah waktu adaptif','Adaptive time-step estimate'):L('Jumlah langkah waktu terkonfigurasi','Configured time-step count');
   html+='<div id="nativeEstimateMetrics" class="inspector-metrics">'+metric(L('Sel level terbesar','Largest level cells'),amount(r.cells))+metric(L('Faces / interior','Faces / interior'),amount(r.faces)+' / '+amount(r.interior_faces))+metric(L('MPI ranks / GPU','MPI ranks / GPU'),r.ranks+' / '+r.gpus)+metric(L('Utas CPU konfigurasi','Configured CPU threads'),a.configured_threads??L('Default native','Native default'))+'</div><div class="inspector-metrics">'+metric(L('RAM host (estimasi)','Host RAM (estimate)'),mib(r.host_memory))+metric(L('Memori device GPU','GPU device memory'),mib(r.device_memory))+metric(L('Output disk (estimasi)','Disk output (estimate)'),mib(r.output_bytes))+metric(L('Durasi dinding (detik)','Wall time (seconds)'),cost(r.wall_time))+'</div><p id="nativeEstimateWallBasis" class="inspector-note">'+esc(r.wall_time_basis)+'<br>'+L('Tanpa benchmark yang relevan, durasi dan biaya jam tidak diisi angka buatan.','Without a relevant hardware benchmark, no duration or hour-cost number is fabricated.')+'</p><p class="subtle">'+L('Cell-hours / GPU-hours: ','Cell-hours / GPU-hours: ')+esc(cost(r.cell_hours)+' / '+cost(r.gpu_hours))+'</p><h4>'+esc(stepLabel)+'</h4><table class="table"><thead><tr><th>Level</th><th>'+L('Sel','Cells')+'</th><th>'+L('Iterasi/langkah','Iterations/steps')+'</th></tr></thead><tbody id="nativeEstimateLevels">'+r.level_cells.map((c,i)=>'<tr><td>'+(i+1)+'</td><td>'+esc(amount(c))+'</td><td>'+esc(amount(r.steps[i]))+'</td></tr>').join('')+'</tbody></table>';
   if(b)html+='<p id="nativeEstimateBudget" class="subtle">'+esc(b.source)+' = '+esc(amount(b.iterations))+' · '+L('Diagnosis pada iterasi: ','Diagnosis at iteration: ')+esc(b.diagnose_at??'—')+' · '+esc(b.diagnosis)+'</p>';
   html+='<h4>'+L('Cek kapasitas (bukan jaminan aman)','Capacity check (not a safety guarantee)')+'</h4><p class="subtle">'+L('OS tempat Arus berjalan saat preview melaporkan RAM tersedia ','The OS running Arus at preview reports available RAM ')+esc(mib(a.server_available_ram_mib==null?null:a.server_available_ram_mib*1048576))+' · '+L('disk proyek kosong ','project disk free ')+esc(mib(a.server_free_disk_bytes))+'. '+L('Ini bukan pengukuran laptop lain. Estimasi tidak mencakup semua overhead OS/viewer.','This is not a measurement of another laptop. Estimates exclude some OS/viewer overhead.')+'</p><details><summary>'+L('Contoh nyata mengapa perlu cadangan','Actual example of why headroom matters')+'</summary><p class="subtle">'+L('Uji pengembangan Linux Arus 2.6 (saluran 1.536 sel, dua utas): estimasi native RAM 21,73 MiB, RSS puncak proses solver terukur 52,79 MiB; output estimasi 0,99 MiB, ukuran logis berkas aktual 1,25 MiB. Ini satu kasus, bukan faktor koreksi universal atau tes laptop Anda.','Arus 2.6 Linux development test (1,536-cell channel, two threads): native RAM estimate 21.73 MiB, observed peak solver-process RSS 52.79 MiB; estimated output 0.99 MiB, actual logical file size 1.25 MiB. One case, not a universal correction factor or a test of your laptop.')+'</p></details><div class="inspector-filters">'+field(L('Skenario RAM bebas (MiB)','Scenario free RAM (MiB)'),'nativeEstimateRam',1024,'number','min="1" max="1048576" step="1"')+field(L('Skenario disk bebas (GiB)','Scenario free disk (GiB)'),'nativeEstimateDisk',20,'number','min="0.01" max="1048576" step="0.01"')+'</div><p class="subtle">'+L('Contoh manual; ubah sesuai perangkat. Batas kehati-hatian 70% RAM bebas dan 70% disk bebas (bukan batas native).','Editable illustrative budget. Caution thresholds: 70% of free RAM and 70% of free disk (not native limits).')+'</p><div id="nativeEstimateCapacity" role="status"></div><h4>'+L('Rincian output native','Native output breakdown')+'</h4><div class="inspector-list" tabindex="0"><table class="table inspector-diff"><thead><tr><th>'+L('Grup berkas','File group')+'</th><th>'+L('Jumlah','Count')+'</th><th>'+L('Per item','Per item')+'</th><th>'+L('Subtotal','Subtotal')+'</th></tr></thead><tbody id="nativeEstimateFiles">'+r.outputs.map(o=>'<tr><td>'+esc(o.name)+'</td><td>'+esc(amount(o.count))+'</td><td>'+esc(mib(o.bytes))+'</td><td>'+esc(mib(o.count*o.bytes))+'</td></tr>').join('')+'</tbody></table></div><p class="subtle">'+L('Satu grup dapat mewakili beberapa jenis berkas; ukuran aktual dapat berbeda.','A group may represent multiple file types; actual sizes may differ.')+'</p>'+btn('CSV '+L('OUTPUT','OUTPUT'),'nativeEstimateCSV','outline');
  }
  html+=btn('JSON NATIVE','nativeEstimateJSON','outline');$('nativeEstimateOutput').innerHTML=html;
  diag.forEach((v,i)=>bind('nativeEstimateExplain'+i,()=>{search=v.code||'';severity='all';nav('diag')}));
  bind('nativeEstimateJSON',()=>exportEstimate('json'));if(!ok)return;bind('nativeEstimateCSV',()=>exportEstimate('csv'));
  function capacity(){const ram=$('nativeEstimateRam').valueAsNumber,disk=$('nativeEstimateDisk').valueAsNumber,valid=Number.isFinite(ram)&&ram>=1&&ram<=1048576&&Number.isFinite(disk)&&disk>=.01&&disk<=1048576;
   if(!valid){$('nativeEstimateCapacity').innerHTML=err(L('Masukkan kapasitas positif sesuai rentang.','Enter positive capacities within the indicated range.'));return}
   const rp=r.host_memory/(ram*1048576),dp=r.output_bytes/(disk*1073741824),caution=rp>.7||dp>.7;
   $('nativeEstimateCapacity').innerHTML='<div class="'+(caution?'inspector-error':'inspector-ok')+'">'+esc((caution?L('WASPADA: melewati batas ilustratif','CAUTION: above illustrative threshold'):L('DI BAWAH BATAS ILUSTRATIF · BUKAN JAMINAN','BELOW ILLUSTRATIVE THRESHOLD · NOT A GUARANTEE'))+' · RAM '+(rp*100).toFixed(1)+'% · Disk '+(dp*100>0&&dp*100<.01?'<0.01':(dp*100).toFixed(2))+'%')+'</div>'+(r.device_memory>0?'<p class="warn">'+L('Memori GPU dinilai terpisah. Kapasitas GPU belum diverifikasi.','GPU device memory is separate. GPU capacity has not been verified.')+'</p>':'');
  }
  $('nativeEstimateRam').oninput=capacity;$('nativeEstimateDisk').oninput=capacity;capacity();
 }
 function renderCase(){
  const st=getState(),running=st.phase==='running'||st.study?.status==='running';
  $('nativePanel').innerHTML='<div class="inspector-section"><p><strong>'+esc(st.project.name)+'</strong> · '+esc(st.project.case)+'</p><p class="inspector-note">'+L('Baca input efektif sebagaimana native resolver mengisi nilai default dan preview override. Tidak menjalankan mesh, tidak mengganti kasus, tidak membuktikan kasus siap dihitung. Input kosong memakai konfigurasi asli.','Read effective input as defaults and optional preview overrides are resolved by the native engine. Does not validate mesh, modify the case or prove readiness to solve. Blank fields use the saved case.')+'</p><div class="inspector-filters">'+field(L('Preview utas CPU (1–64, opsional)','Preview CPU threads (1–64, optional)'),'nativeOverrideThreads',lastOptions.threads??'','number','min="1" max="64" step="1"')+field(L('Preview iterasi maksimum (opsional)','Preview max iterations (optional)'),'nativeOverrideIterations',lastOptions.max_iterations??'','number','min="1" max="1000000" step="1"')+'</div>'+btn(L('RESOLVE INPUT','RESOLVE INPUT'),'nativeResolveRun','black',running)+(running?'<p class="warn">'+L('Tunggu run/studi selesai sebelum preview input.','Wait until current run/study finishes before previewing input.')+'</p>':'')+'<div id="nativeResolveStatus" role="status"></div><div id="nativeResolveOutput"></div></div>';
  bind('nativeResolveRun',runResolve);
  if(result&&resultProject===st.project.id&&result.case_sha256===st.case_hash)displayResult();
 }
 function clearResult(){result=null;resultProject=null;$('nativeResolveOutput').innerHTML=''}
 async function runResolve(){
  clearResult();const n=++seq,st=getState(),args={};
  for(const [id,k,hi] of [['nativeOverrideThreads','threads',64],['nativeOverrideIterations','max_iterations',1000000]]){
   const el=$(id);if(!el.value&&!el.validity.badInput)continue;
   const v=el.valueAsNumber;if(!Number.isInteger(v)||v<1||v>hi){$('nativeResolveStatus').innerHTML=err(L('Masukkan bilangan bulat 1–','Enter an integer 1–')+hi+' · '+k);return}args[k]=v;
  }
  lastOptions=args;$('nativeResolveRun').disabled=true;$('nativeResolveStatus').innerHTML='<p role="status">'+L('Meminta native case.resolve…','Requesting native case.resolve…')+'</p>';
  try{
   const r=await api('native/resolve',args);if(!still(n))return;
   const now=await api('state');if(!still(n))return;
   if(now.project.id!==st.project.id||now.case_hash!==r.case_sha256||now.case_hash!==st.case_hash){$('nativeResolveStatus').innerHTML=err(L('Kasus berubah selama inspeksi; buka ulang dan resolve lagi.','Case changed during inspection; reopen and resolve again.'));return}
   result=r;resultProject=st.project.id;diffSearch='';diffStatus='different';page=0;$('nativeResolveStatus').innerHTML='';displayResult()
  }catch(e){if(still(n))$('nativeResolveStatus').innerHTML=err(e.message||e)}
  finally{if(still(n))$('nativeResolveRun').disabled=false}
 }
 async function exportCase(kind){
  if(!result)return;const now=await api('state');if(now.project.id!==resultProject||now.case_hash!==result.case_sha256){clearResult();$('nativeResolveStatus').innerHTML=err(L('Kasus berubah. Resolve kembali sebelum mengekspor.','Case changed. Resolve again before exporting.'));return}
  if(kind==='json')jsonSave('Arus-native-resolve-audit.json',result);
  else if(kind==='toml')save('Arus-resolved-reference.toml',result.native.result.toml,'text/plain;charset=utf-8');
  else csvDownload('Arus-resolved-difference.csv',[['path','status','source_display','resolved_display'],...result.comparison.map(r=>[pathText(r.path),r.status,r.before??'',r.after??''])]);
 }
 function displayResult(){
  const r=result,n=r.native,rows=r.comparison,ok=n.status==='finished';
  const diag=n.diagnostics||[],limit=n.limitations||[];
  let html='<div id="nativeResolveVerdict" class="'+(ok?'inspector-ok':'inspector-error')+'">'+(ok?L('RESOLVE BERHASIL · PREVIEW SAJA','RESOLVED · PREVIEW ONLY'):L('RESOLVE DITOLAK NATIVE','NATIVE RESOLVE REJECTED'))+' · '+L('Kode keluar ','Exit code ')+esc(n.exit_code)+'</div><p class="subtle">SHA-256: <code>'+esc(r.case_sha256.slice(0,16))+'…</code> · '+L('Override preview: ','Preview overrides: ')+esc(Object.keys(r.overrides).length?JSON.stringify(r.overrides):L('Tidak ada','None'))+'</p>';
  for(const v of diag){
   const loc=Array.isArray(v.location)&&v.location.length===2?L('Baris ','Line ')+v.location[0]+' · '+L('Kolom ','Column ')+v.location[1]:'';
   html+='<article class="inspector-code"><strong>'+esc(v.code)+'</strong> <span class="inspector-severity '+esc(v.severity)+'">'+esc(sev(v.severity))+'</span>'+(v.key?'<p><code>'+esc(v.key)+'</code></p>':'')+(loc?'<p class="subtle">'+esc(loc)+'</p>':'')+'<p class="inspector-note">'+esc(hint(v.code))+'</p><details><summary>'+L('Pesan asli FoehnCraft','Original FoehnCraft message')+'</summary><pre class="inspector-native-message">'+esc(v.message||JSON.stringify(v))+'</pre></details>'+btn(L('LIHAT ARTI KODE','LOOK UP CODE'),'nativeExplain'+diag.indexOf(v),'outline')+'</article>'
  }
  if(!ok&&openEditor)html+='<p class="subtle">'+L('Tidak ada perubahan yang diterapkan. Buka editor untuk meninjau input sendiri jika diperlukan.','No changes applied. Open the editor to review the input yourself if needed.')+'</p>'+btn(L('BUKA EDITOR KASUS','OPEN CASE EDITOR'),'nativeOpenEditor','outline');
  if(limit.length)html+='<p class="warn">'+L('Batasan native: ','Native limitations: ')+esc(JSON.stringify(limit))+'</p>';
  if(ok){const count=s=>rows.filter(x=>x.status===s).length;
   html+='<div class="inspector-metrics">'+metric(L('Ditambahkan','Added'),count('added'))+metric(L('Berbeda','Changed'),count('changed'))+metric(L('Tidak ada','Removed'),count('removed'))+metric(L('Sama','Unchanged'),count('unchanged'))+'</div><div class="inspector-pager">'+btn(L('TOML REFERENSI','REFERENCE TOML'),'nativeResolveTOML','outline')+btn('CSV '+L('PERBEDAAN','DIFFERENCES'),'nativeResolveCSV','outline')+'</div><div class="inspector-filters">'+field(L('Cari jalur parameter','Search parameter path'),'nativeDiffSearch',diffSearch)+select(L('Jenis perubahan','Difference type'),'nativeDiffStatus',[['different',L('Hanya perbedaan','Differences only')],['all',L('Semua','All')],...['added','changed','removed','unchanged'].map(s=>[s,status(s)])],diffStatus)+'</div><p id="nativeDiffCount" class="subtle" role="status"></p><div class="inspector-list" id="nativeDiffList" tabindex="0"></div><div class="inspector-pager">'+btn('‹ '+L('Sebelumnya','Previous'),'nativeDiffPrev','outline')+btn(L('Berikutnya','Next')+' ›','nativeDiffNext','outline')+'</div><details><summary>'+L('Lihat TOML asli hasil resolver','View original resolved TOML')+'</summary><textarea id="nativeResolvedToml" aria-label="Native resolved TOML" readonly spellcheck="false">'+esc(n.result.toml)+'</textarea></details><p class="subtle">'+L('Ditambahkan atau berbeda bukan otomatis masalah: native juga dapat mengisi default dan menormalkan format. Referensi TOML tidak otomatis mengganti kasus.','Added or changed does not imply a problem: native may fill defaults and normalize the format. Reference TOML does not replace the case.')+'</p>'}
  html+=btn('JSON NATIVE','nativeResolveJSON','outline');$('nativeResolveOutput').innerHTML=html;
  diag.forEach((v,i)=>bind('nativeExplain'+i,()=>{search=v.code||'';severity='all';nav('diag')}));
  bind('nativeResolveJSON',()=>exportCase('json'));bind('nativeOpenEditor',()=>{dialog.close();openEditor()});if(!ok)return;
  bind('nativeResolveTOML',()=>exportCase('toml'));bind('nativeResolveCSV',()=>exportCase('csv'));
  function draw(){diffSearch=$('nativeDiffSearch').value;diffStatus=$('nativeDiffStatus').value;const q=diffSearch.trim().toLowerCase(),filtered=rows.filter(v=>(diffStatus==='all'||(diffStatus==='different'?v.status!=='unchanged':v.status===diffStatus))&&(!q||pathText(v.path).toLowerCase().includes(q))),size=25;
   page=Math.min(page,Math.max(0,Math.ceil(filtered.length/size)-1));$('nativeDiffCount').textContent=filtered.length+' / '+rows.length+' · '+L('Halaman','Page')+' '+(page+1)+' / '+Math.max(1,Math.ceil(filtered.length/size));
   $('nativeDiffList').innerHTML=filtered.length?'<table class="table inspector-diff"><thead><tr><th>'+L('Jalur / status','Path / status')+'</th><th>'+L('Input','Input')+'</th><th>'+L('Efektif','Effective')+'</th></tr></thead><tbody>'+filtered.slice(page*size,(page+1)*size).map(v=>'<tr data-native-path="'+esc(pathText(v.path))+'"><td><code>'+esc(pathText(v.path))+'</code><br><small>'+esc(status(v.status))+'</small></td><td>'+esc(v.before??'—')+'</td><td>'+esc(v.after??'—')+'</td></tr>').join('')+'</tbody></table>':'<p>'+L('Tidak ada parameter yang cocok.','No matching parameters.')+'</p>';
   $('nativeDiffList').scrollTop=0;$('nativeDiffPrev').disabled=page===0;$('nativeDiffNext').disabled=(page+1)*size>=filtered.length;
  }
  for(const id of ['nativeDiffSearch','nativeDiffStatus'])$(id).oninput=()=>{page=0;draw()};bind('nativeDiffPrev',()=>{page--;draw()});bind('nativeDiffNext',()=>{page++;draw()});draw();
 }
 render();
}
