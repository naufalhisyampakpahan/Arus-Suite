// Native result.page only; no reconstruction, unit conversion or synthetic data.
export async function openResultPages({$,L,esc,btn,bind,api,getState,csvDownload}){
 const d=$('dialogContent'),dialog=$('dialog'),origin=getState();
 let catalogue=null,current=null,query=null,sequence=0,series='',cursor=null,stack=[],limit=25,types=[];
 const stale=()=>L('Run atau sumber data berubah. Tutup dan buka kembali tabel native.','Run or data sources changed. Close and reopen native tables.');
 const same=(r)=>r.project_id===origin.project.id&&r.run_id===origin.files&&r.revision_token===origin.revision_token;
 const alive=n=>n===sequence&&dialog.open&&!!$('nativePageStatus');
 const status=msg=>{$('nativePageStatus').textContent=msg};
 const showError=e=>{current=null;$('nativePageRows').innerHTML='';status(e.message||String(e));};
 const format=v=>v===null?'null':typeof v==='string'?(v===''?'""':v):JSON.stringify(v);
 const csvCell=v=>v===null?'null':typeof v==='string'&&(/^[\s]*[=+@-]/.test(v)||/^[\t\r\n]/.test(v))?"'"+v:v;
 const saveJSON=(name,v)=>{let a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify(v,null,2)],{type:'application/json'}));a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 d.innerHTML='<div class="cap-title"><div><small>ARUS / RESULT.PAGE</small><h3>'+L('TABEL HASIL NATIVE','NATIVE RESULT TABLES')+'</h3></div>'+btn(L('TUTUP','CLOSE'),'nativePageClose','outline')+'</div><p>'+esc(origin.project.name)+' · '+esc(origin.files||'')+'</p>'+(origin.phase==='diagnostic'?'<div class="diagnostic-flag">'+L('HANYA DIAGNOSTIK · BUKAN SOLUSI VALID','DIAGNOSTIC ONLY · NOT AN ACCEPTED SOLUTION')+'</div>':'')+'<p class="subtle">'+L('Baca data asli solver tanpa memerlukan medan 3D. Nama kolom dan nilai mengikuti native; satuan tidak ditambahkan jika tidak tersedia. JSON mempertahankan struktur serta null. CSV untuk halaman aktif saja (teks berawalan formula dilindungi). Geser tabel ke kanan untuk kolom lain; "" berarti teks kosong.','Read original solver data independently of 3D fields. Column names and values are native; no unsupported units are added. JSON preserves structure and null. CSV is for the current page only (formula-like text is escaped). Scroll right for more columns; "" means an empty string.')+'</p><div id="nativePageStatus" role="status"></div><div id="nativePageControls"></div><div id="nativePageRows"></div>';
 if(!dialog.open)dialog.showModal();bind('nativePageClose',()=>{sequence++;dialog.close()});
 function verify(r){if(!same(r))throw Error(stale());if(r.native.status!=='finished')throw Error((r.native.diagnostics||[]).map(x=>x.code+' '+x.message).join(' · ')||L('Native menolak permintaan.','Native rejected the request.'))}
 async function request(q,n){
   const now=await api('state');if(!alive(n))return null;
   if(now.project.id!==origin.project.id||now.files!==origin.files||now.revision_token!==origin.revision_token)throw Error(stale());
   const r=await api('native/result-page',q);if(!alive(n))return null;verify(r);return r;
 }
 function controls(){
   $('nativePageControls').innerHTML='<div class="result-page-controls"><label class="field"><span>'+L('Seri native','Native series')+'</span><select id="nativePageSeries">'+catalogue.available.map(a=>'<option value="'+esc(a.name)+'" '+(a.name===series?'selected':'')+'>'+esc(a.name)+' · '+a.rows+' '+L('baris','rows')+'</option>').join('')+'</select></label><label class="field"><span>'+L('Baris per halaman','Rows per page')+'</span><select id="nativePageLimit">'+[10,25,50,100,200].map(x=>'<option '+(x===limit?'selected':'')+'>'+x+'</option>').join('')+'</select></label>'+(series==='record'?'<label class="field"><span>'+L('Jenis record','Record type')+'</span><select id="nativePageType"><option value="">'+L('Semua jenis','All types')+'</option>'+catalogue.record_types.map(t=>'<option '+(types[0]===t?'selected':'')+' value="'+esc(t)+'">'+esc(t)+'</option>').join('')+'</select></label>':'')+'</div>';
   $('nativePageSeries').onchange=e=>{series=e.target.value;types=[];reset()};
   $('nativePageLimit').onchange=e=>{limit=+e.target.value;reset()};
   if($('nativePageType'))$('nativePageType').onchange=e=>{types=e.target.value?[e.target.value]:[];reset()};
 }
 function reset(){cursor=null;stack=[];controls();load()}
 function render(){
   const r=current.native.result,cols=r.columns||[],rows=r.rows,record=series==='record';
   $('nativePageRows').innerHTML='<div class="result-page-meta"><strong id="nativePageRange">'+(rows.length?r.first+1:0)+'–'+(r.first+rows.length)+' / '+r.total+' '+L('baris','rows')+'</strong><span>'+esc(catalogue.available.find(a=>a.name===series).file)+'</span></div><div class="result-page-nav">'+btn(L('SEBELUMNYA','PREVIOUS'),'nativePagePrev','outline',!stack.length)+btn(L('BERIKUTNYA','NEXT'),'nativePageNext','outline',!r.next_cursor)+btn('JSON','nativePageJSON','outline')+(!record?btn('CSV','nativePageCSV','outline'):'')+'</div>'+(rows.length?'<div class="result-page-scroll"><table class="table result-page-table"><thead><tr><th>#</th>'+(record?'<th>type</th><th>'+L('Isi JSON asli','Original JSON')+'</th>':cols.map(c=>'<th>'+esc(c)+'</th>').join(''))+'</tr></thead><tbody>'+rows.map((row,i)=>'<tr><td>'+(r.first+i+1)+'</td>'+(record?'<td>'+esc(row.type)+'</td><td><details><summary>'+L('Lihat objek','View object')+'</summary><pre>'+esc(JSON.stringify(row,null,2))+'</pre></details></td>':row.map(v=>'<td>'+esc(format(v))+'</td>').join(''))+'</tr>').join('')+'</tbody></table></div>':'<p>'+L('Tidak ada baris untuk filter ini.','No rows for this filter.')+'</p>')+(!stack.length&&!r.next_cursor?'<p class="subtle">'+L('Seluruh seri/filter sudah ditampilkan.','All rows in this series/filter are displayed.')+'</p>':'');
   bind('nativePagePrev',()=>{cursor=stack.pop();load()});bind('nativePageNext',()=>{stack.push(cursor);cursor=r.next_cursor;load()});
   bind('nativePageJSON',()=>exportPage('json'));bind('nativePageCSV',()=>exportPage('csv'));
 }
 async function load(){
   const n=++sequence;current=null;$('nativePageRows').innerHTML='';status(L('Membaca halaman native…','Reading native page…'));
   const q={series,limit,types,source_sha256:catalogue.source_sha256};if(cursor!==null)q.cursor=cursor;
   try{const r=await request(q,n);if(!r)return;current=r;query=q;status('');render()}catch(e){if(alive(n))showError(e)}
 }
 async function exportPage(kind){
   if(!current)return;const n=++sequence,old=current,q=query;status(L('Memverifikasi sumber sebelum ekspor…','Verifying source before export…'));
   try{const checked=await request(q,n);if(!checked)return;if(JSON.stringify(checked.native)!==JSON.stringify(old.native)||checked.source_sha256!==old.source_sha256)throw Error(stale());const r=checked.native.result,name='Arus-native-'+checked.run_status+'-'+checked.run_id.replace(/[^A-Za-z0-9_-]/g,'_')+'-'+r.series+'-'+(r.first+1);
   if(kind==='json')saveJSON(name+'.json',checked);else csvDownload(name+'.csv',[r.columns.map(csvCell),...r.rows.map(row=>row.map(csvCell))]);status(L('Halaman terverifikasi diekspor.','Verified page exported.'))}catch(e){if(alive(n))showError(e)}
 }
 const n=++sequence;status(L('Membaca katalog native…','Reading native catalogue…'));
 try{catalogue=await request({},n);if(!catalogue)return;if(!catalogue.available.length){status(L('Run ini tidak mempunyai CSV atau record native.','This run contains no native CSV or record.'));return}
 series=catalogue.available.some(a=>a.name==='residuals')?'residuals':catalogue.available.some(a=>a.name==='history')?'history':catalogue.available[0].name;controls();await load()
 }catch(e){if(alive(n))showError(e)}
}
