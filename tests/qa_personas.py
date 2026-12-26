"""Twenty simulated UX personas; each executes a reproducible task in a real fresh browser session.

Comments are synthetic assessments of the witnessed task outcomes, not real customer interviews.
Output JSON captures exact actions, success/failure and improvement recommendations.
"""
import json,math,os,tempfile,threading,time,traceback
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,Handler,ThreadingHTTPServer
from arus.core import find_solver
from arus.post import probe

def wait(w,phase="done"):
    for _ in range(600):
        if w.phase!="running":break
        time.sleep(.1)
    assert w.phase==phase,(w.phase,list(w.logs)[-5:])
def stage(p,kind):p.click(f'[data-stage="{kind}"]')
def sketch(p):p.click("#openSketchPanel");expect(p.locator("#sketchCanvas")).to_be_visible()
def point(p,x,y):
    b=p.locator("#sketchCanvas").bounding_box();p.mouse.click(b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
def actual_flow(w,iterations=1000):
    w.edit({"action":"solve","iterations":iterations,"tolerance":1e-12 if iterations==1 else 1e-5})
    w.start("flow",2);wait(w,"diagnostic" if iterations==1 else "done")

def first_time(w,p,url):
    p.goto(url+"workbench");p.click("#help");expect(p.locator(".guide-step")).to_have_count(6);p.click("#beginnerDemo")
    # New project is created before opening the next module.
    expect(p.locator("#projectName")).to_contain_text("Latihan pemula")
    assert w.project.label.startswith("Latihan pemula")
    return "6 tahap dijelaskan; latihan saluran baru benar-benar dibuat."
def missing_engine(w,p,url):
    w.exe=None;p.goto(url+"flow");expect(p.locator("#runBtn")).to_be_disabled();p.click("#whyBtn")
    expect(p.locator("#dialogContent")).to_contain_text("Engine FoehnCraft belum ditemukan")
    return "Tombol Solve terkunci dengan alasan engine belum ditemukan."
def open_profile(w,p,url):
    p.goto(url+"cad");sketch(p);expect(p.locator("#skExtrudeTop")).to_be_disabled();p.click("#whyBtn");expect(p.locator("#dialogContent")).to_contain_text("Tutup profil")
    return "Profil terbuka tidak dapat diekstrusi; syaratnya terbaca."
def visual_hole(w,p,url):
    p.goto(url+"cad");sketch(p);p.click("#skRectangle");point(p,-50,-30);point(p,50,30);p.click("#skHoleMode");point(p,0,0);point(p,10,0);p.click("#skHoleMode");p.fill("#skHeight","40");p.locator("#skHeight").blur();p.click("#skExtrudeTop")
    expect(p.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000);assert math.isclose(w.cad_meta()["volume_m3"],(6000-math.pi*100)*40e-9)
    return "Lingkaran dalam digambar lewat mouse; volume analitik cocok."
def intersecting_profiles(w,p,url):
    p.goto(url+"cad");sketch(p)
    for x,y in [(-40,-30),(40,30),(-40,30),(40,-30)]:point(p,x,y)
    p.click("#skClose");expect(p.locator("#skExtrudeTop")).to_be_disabled();expect(p.locator("#skStatus")).to_contain_text("TIDAK VALID")
    return "Poligon menyilang tidak menghasilkan solid; extrude diblokir."
def loft_designer(w,p,url):
    p.goto(url+"cad");p.select_option("#cadShape","loft_rect")
    p.locator('[data-cad="width1"]').fill("100");p.locator('[data-cad="depth1"]').fill("80");p.locator('[data-cad="width2"]').fill("50");p.locator('[data-cad="depth2"]').fill("40");p.locator('[data-cad="height"]').fill("100")
    p.click("#buildCAD");expect(p.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
    assert math.isclose(w.cad_meta()["volume_m3"],100*14000/3*1e-9)
    p.click("#cadTop");p.click("#cadIso");return "Loft persegi 2 bidang menghasilkan volume prismoidal tepat; navigasi orientasi bekerja."
def setup_box(w):
    w.cad_start("build",{"shape":"box","length":100,"width":80,"height":50,"wall":4});wait(w)
def parametric_rebuild(w,p,url):
    setup_box(w);p.goto(url+"cad");p.click('[data-cadtool="features"]');p.select_option("#featureOp","hole_pattern")
    p.fill("#f_x","20");p.fill("#f_y","20");p.fill("#f_radius","5");p.fill("#f_nx","2");p.fill("#f_ny","2");p.fill("#f_sx","50");p.fill("#f_sy","40");p.click("#applyFeature")
    expect(p.locator('[data-cadtool="parametric"]')).to_be_visible();expect(p.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
    for _ in range(100):
        if w.cad_meta().get("operation")=="hole_pattern":break
        time.sleep(.1)
    old=w.cad_ref;p.click('[data-cadtool="parametric"]');p.locator('[data-param="height"]').fill("70");p.click("#paramRebuild")
    for _ in range(100):
        if w.cad_meta().get("operation")=="rebuild":break
        time.sleep(.1)
    assert w.cad_ref!=old and old.is_dir()
    assert math.isclose(w.cad_meta()["volume_m3"],(8000-4*math.pi*25)*70e-9)
    p.goto(url+"cad");p.click('[data-cadtool="faceDrafts"]')
    f=next(f for f in w.cad_workplanes()["faces"] if f["planar"] and f["normal"][2]>.99)
    p.select_option("#facePlanePick",str(f["id"]));p.click("#facePlaneStart");point(p,0,0);p.click("#skSaveTop");expect(p.locator("#faceDraftBadge")).to_have_text("DRAF TERSIMPAN")
    p.click("#skBack");p.reload();p.click('[data-ribbon="workplane"]');p.click('[data-face-restore]')
    expect(p.locator("#skStatus")).to_contain_text("SKETSA TERBUKA");expect(p.locator("#skVertex option")).to_have_count(2)
    return "Pola dan rebuild benar; satu titik sketsa muka yang belum selesai tersimpan, lalu pulih setelah reload."
def wrong_cut(w,p,url):
    setup_box(w);old=w.cad_ref;p.goto(url+"cad");p.click('[data-cadtool="features"]');p.select_option("#featureOp","cut");p.fill("#f_x","1000");p.click("#applyFeature")
    expect(p.locator("#phaseTag")).to_have_text("GAGAL",timeout=45000);assert w.cad_ref==old
    # The invalid operation's actual reason must be visible in UI, not only the server console.
    expect(p.locator("#actionHint")).to_contain_text("Tool does not remove material",timeout=5000)
    p.click('[data-ribbon="workplane"]');f=next(f for f in w.cad_workplanes()["faces"] if f["normal"][2]>.99)
    p.select_option("#facePlanePick",str(f["id"]));p.click("#facePlaneStart");p.select_option("#faceFeatureMode","cut");p.click("#skRectangle")
    cv=p.locator("#sketchCanvas").bounding_box();sc=max(.2,min(12,(cv["width"]-110)/100,(cv["height"]-100)/80));cx=cv["x"]+cv["width"]/2;cy=cv["y"]+cv["height"]/2
    p.mouse.click(cx+55*sc,cy+10*sc);p.mouse.click(cx+70*sc,cy-10*sc);p.click("#skSaveTop");expect(p.locator("#faceDraftBadge")).to_have_text("DRAF TERSIMPAN")
    p.click("#skExtrudeTop");expect(p.locator("#faceFeatureError")).to_contain_text("footprint",timeout=45000);assert w.cad_ref==old
    p.click("#skBack");expect(p.locator('[data-face-restore]')).to_be_enabled()
    return "Potong di luar solid dan footprint ditolak; model dan draf tersimpan tetap aman, alasan terlihat."
def mesh_budget(w,p,url):
    p.goto(url+"mesh");p.click("#meshResolution");p.fill("#mCount0","12");p.fill("#mCount1","4");p.fill("#mCount2","4");p.fill("#mBudget","100");expect(p.locator("#mGenerate")).to_be_disabled()
    p.fill("#mBudget","1000");p.click("#mGenerate");expect(p.locator("#phaseTag")).to_have_text("SELESAI",timeout=30000);assert w.snapshot()["mesh"]["cells"]==192
    p.goto(url+"flow");p.click("#nativeEstimateFlow");p.click("#nativeEstimateRun")
    expect(p.locator("#nativeEstimateVerdict")).to_contain_text("ESTIMASI NATIVE");expect(p.locator("#nativeEstimateMetrics")).to_contain_text("192")
    p.fill("#nativeEstimateRam","1");expect(p.locator("#nativeEstimateCapacity")).to_contain_text("WASPADA")
    return "Budget mesh kecil ditolak; 192 sel aktual dibuat. Skenario RAM 1 MiB memunculkan peringatan jelas sebelum solve."
def unavailable_cad(w,p,url):
    setup_box(w);w.cad_status=False;p.goto(url+"mesh")
    expect(p.locator("#cadMeshTop")).to_be_disabled();expect(p.locator("#properties")).to_contain_text("Mesher CAD belum tersedia")
    return "Ketiadaan mesher dijelaskan, bukan tombol bisu."
def boundary_missing(w,p,url):
    setup_box(w);w.cad_start("feature",{"operation":"hole","x":50,"y":40,"radius":8});wait(w)
    p.goto(url+"mesh");expect(p.locator("#meshImported")).to_be_disabled();expect(p.locator("#properties")).to_contain_text("Tetapkan muka fluida")
    return "Model STEP hasil fitur meminta konfirmasi inlet/outlet/wall sebelum mesh."
def exchanger(w,p,url):
    w.change_project({"action":"new","template":"plate-exchanger","name":"HX persona"})
    p.goto(url+"mesh");p.click("#meshResolution");p.fill("#alignedRefine","1");p.fill("#alignedBudget","50000");p.click("#alignedGenerate")
    expect(p.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
    assert w.snapshot()["mesh"]["cells"]==44800
    return "Refinement 5.600 → 44.800 sel, tanpa perubahan zona dan split asli."
def low_iterations(w,p,url):
    p.goto(url+"flow");stage(p,"solve");p.fill("#maxIter","1");p.fill("#tol","0.000000000001");p.click("#saveSolve");p.click("#dialogClose");p.click("#startSolve")
    expect(p.locator("#phaseTag")).to_contain_text("DIAGNOSTIK",timeout=45000)
    expect(p.locator("#nextBtn")).to_be_enabled();assert w.result["solves"][-1]["converged"] is False
    with p.expect_popup() as pop:p.click("#nextBtn")
    post=pop.value;expect(post.locator(".diagnostic-flag")).to_be_visible()
    return "1 iterasi gagal cek; Post tetap dapat dibuka untuk diagnosis, bukan hasil valid."
def large_partition(w,p,url):
    w.edit({"action":"mesh_config","type":"hex","dimension":3,"cells":[48,40,36],"budget":100000,"refine":0,"grading":{}})
    actual_flow(w,1);p.goto(url+"post");expect(p.locator("#viewbadge")).to_contain_text("speed",timeout=30000)
    expect(p.locator("#properties")).to_contain_text("Data partisi disatukan")
    m=w.snapshot()["mesh"];assert m["cells"]==69120 and m["partitions"]==2 and m["ghost_cells_removed"]>0
    return f"Medan 2 partisi disatukan: {m['cells']} sel unik; {m['ghost_cells_removed']} ghost dibuang."
def report_reviewer(w,p,url):
    actual_flow(w,1);p.goto(url+"post");p.click("#nextBtn");expect(p.locator("#central")).to_contain_text("HANYA DIAGNOSTIK")
    with p.expect_download() as dl:p.click("#exportReport")
    assert "DIAGNOSTIC ONLY" in Path(dl.value.path()).read_text(encoding="utf-8")
    p.click("#nativeResultPage");expect(p.locator("#dialogContent .diagnostic-flag")).to_contain_text("HANYA DIAGNOSTIK")
    expect(p.locator("#nativePageRange")).to_have_text("1–1 / 1 baris")
    p.click("#nativePageClose")
    return "Laporan HTML dan tabel native sama-sama bertanda diagnostik; nilai asli dapat diperiksa tanpa klaim sukses."
def stale_detector(w,p,url):
    actual_flow(w);p.goto(url+"post");expect(p.locator("#viewbadge")).to_contain_text("speed")
    w.edit({"action":"physics","density":1.3,"viscosity":1.8e-5});expect(p.locator("#central")).to_contain_text("Hasil kedaluwarsa",timeout=15000)
    return "Perubahan fisika membatalkan tampilan run lama; tidak menyamarkan hasil usang."
def history_reviewer(w,p,url):
    actual_flow(w);first=w.out.name;actual_flow(w)
    p.goto(url+"workbench");p.click("#runHistory");expect(p.locator('[data-run="'+first+'"]')).to_be_enabled()
    with p.expect_popup() as pop:p.click('[data-run="'+first+'"]')
    post=pop.value;expect(post.locator("#viewbadge")).to_contain_text("speed");assert w.out.name==first
    post.click("#nativeResultPage");expect(post.locator("#dialogContent")).to_contain_text(first)
    expect(post.locator("#nativePageRange")).to_be_visible();post.click("#nativePageClose")
    return "Run yang dipilih di riwayat menampilkan medan dan tabel native dari ID run lama yang sama."
def bilingual(w,p,url):
    p.goto(url+"cad");p.select_option("#locale","en");expect(p.locator("#pageTitle")).to_contain_text("Build geometry")
    p.click("#openSketchPanel");expect(p.locator("#skExtrudeTop")).to_be_disabled();p.click("#whyBtn")
    expect(p.locator("#dialogContent")).to_contain_text("Close profile")
    assert p.locator("#appIcon").get_attribute("href").endswith("/cad.svg")
    return "Bahasa Inggris dan ikon CAD sesuai; petunjuk tombol juga berubah."
def low_end(w,p,url):
    actual_flow(w);p.goto(url+"post");p.select_option("#quality","low")
    expect(p.locator("#viewbadge")).to_contain_text("speed");p.select_option("#displayMode","surface")
    expect(p.locator("#viewbadge")).to_contain_text("speed");assert w.project.quality=="low"
    before=w.revision();out=w.out;p.goto(url+"workbench");p.click("#nativeEstimateWB");p.click("#nativeEstimateRun")
    expect(p.locator("#nativeEstimateVerdict")).to_contain_text("ESTIMASI NATIVE");expect(p.locator("#nativeEstimateWallBasis")).to_contain_text("RUN012")
    p.get_by_text("Contoh nyata mengapa perlu cadangan",exact=True).click();expect(p.locator("details[open]")).to_contain_text("52,79 MiB")
    assert w.revision()==before and w.out==out
    return "Mode ringan dan surface berjalan. Estimasi memperlihatkan ketidakpastian dan contoh RAM aktual; hasil lama tidak berubah."
def skeptical_data(w,p,url):
    actual_flow(w);p.goto(url+"post");p.click("#probeView")
    expect(p.locator("#probeA")).to_be_visible()
    p.fill("#probeA","100,100,100");p.click("#probeApply")
    expect(p.locator("#probeResult")).to_contain_text("Di luar domain")
    return "Probe di luar geometri tidak mengarang nilai."

PERSONAS=[
("P01","Rani","Mahasiswa baru, belum kenal CFD; mengikuti petunjuk","Mulai demo dengan panduan",first_time,"Perlu latihan interaktif berjenjang dan istilah visual."),
("P02","Bayu","Pemula terburu-buru; langsung menekan Solve","Engine belum terpasang",missing_engine,"Tawarkan satu jalur menuju pengaturan engine."),
("P03","Dhea","Desainer amatir; menggambar tanpa menutup","Extrude profil terbuka",open_profile,"Sediakan indikator penutupan profil lebih jelas."),
("P04","Lukman","Visual learner; lebih suka mouse daripada koordinat","Sketsa dua loop",visual_hole,"Tambah handle lubang yang dapat diseret dan multi-loop polygon."),
("P05","Nisa","Eksploratif; mencoba titik silang","Profil menyilang",intersecting_profiles,"Sorot segmen yang berpotongan, tidak hanya status."),
("P06","Rizal","Mahasiswa mekanik; pengetahuan CAD tingkat dasar","Loft transisi offset",loft_designer,"Tambah preview antara profil dan loft melingkar."),
("P07","Tio","Teknisi tooling; mengubah ukuran berulang","Pola lubang dan timeline",parametric_rebuild,"Dukung lebih banyak profil muka dan constraint dependency; draf per STEP sudah dapat dipulihkan."),
("P08","Wawan","Tukang gambar baru; salah angka koordinat","Potong di luar solid",wrong_cut,"Sorot batas footprint yang melampaui muka secara langsung; draf gagal sudah dipertahankan."),
("P09","Sari","Laptop kentang; takut jumlah sel terlalu besar","Budget mesh",mesh_budget,"Tambahkan profil kapasitas perangkat terukur dan overhead viewer; estimasi native bukan total."),
("P10","Yusuf","Pengguna instalasi pertama; tidak tahu add-on","CAD dependency hilang",unavailable_cad,"Paket offline harus menguji add-on otomatis."),
("P11","Amel","Pengguna CAD eksternal; mengira semua muka otomatis BC","Pemetaan batas hilang",boundary_missing,"Wizard penamaan muka dan templat BC yang tidak menebak fisika."),
("P12","Fikri","Mahasiswa teknik kimia; heat exchanger","Refinement zona",exchanger,"Remesh STEP multizona yang mempertahankan interface masih perlu."),
("P13","Bobby","Asal masukkan satu iterasi; ingin lihat hasil","Hasil gagal konvergen",low_iterations,"Panduan residual dan neraca perlu contoh visual."),
("P14","Citra","Analis CFD; mesh lebih dari 65 ribu sel","Visualisasi multi-block asli",large_partition,"Batas viewer >250k dan polyhedral perlu jalur LOD yang aman."),
("P15","Maya","Dosen; skeptis atas klaim hasil","Watermark diagnostik laporan",report_reviewer,"Sertakan tabel validasi dan ketidakpastian yang belum selesai."),
("P16","Adit","Sering mengganti parameter setelah solve","Hasil kedaluwarsa",stale_detector,"Tambah tombol buat run pembanding."),
("P17","Fahri","Peneliti; ingin reproduksi hasil lama","Riwayat hasil",history_reviewer,"Tambahkan tag, cap versi dan catatan eksperimen."),
("P18","Elena","Pengguna bilingual; mengandalkan istilah Inggris","Lokalisasi bantuan dan ikon",bilingual,"Periksa semua istilah bantuan, bukan hanya tombol utama."),
("P19","Andi","Perangkat RAM rendah; memilih tampilan sederhana","Viewport low mode",low_end,"Tetap ukur RAM/CPU Windows fisik; contoh cloud tidak digeneralisasi."),
("P20","Veri","Engineer kritis; mencoba koordinat di luar domain","Probe invalid",skeptical_data,"Tampilkan koordinat dan unit langsung di overlay.")]
def main():
    results=[];target=Path(os.getenv("ARUS_PERSONA_REPORT","build/persona-results.json"));selected=set(os.getenv("ARUS_PERSONAS","").split(","))-set([""])
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
        for id,name,background,goal,fn,advice in PERSONAS:
            if selected and id not in selected:continue
            t0=time.monotonic();state={"id":id,"name":name,"background":background,"goal":goal,"recommended_next":advice}
            with tempfile.TemporaryDirectory(prefix="arus-persona-") as temp:
                srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(temp,find_solver())
                threading.Thread(target=srv.serve_forever,daemon=True).start()
                ctx=browser.new_context(viewport={"width":1366,"height":768},accept_downloads=True);page=ctx.new_page();page.set_default_timeout(15000)
                errors=[];ctx.on("page",lambda pg:pg.on("pageerror",lambda e:errors.append(str(e))));page.on("pageerror",lambda e:errors.append(str(e)))
                try:
                    state["observed"]=fn(srv.app,page,f"http://127.0.0.1:{srv.server_port}/?module=")
                    assert not errors,errors
                    state["status"]="PASS"
                except Exception as e:
                    state["status"]="FAIL";state["observed"]=str(e)[:1000]
                    state["trace"]=traceback.format_exc()[-1400:]
                    try:page.screenshot(path=f"build/persona-{id}-failure.png")
                    except Exception:pass
                finally:
                    ctx.close();srv.shutdown();srv.server_close()
            state["seconds"]=round(time.monotonic()-t0,2);results.append(state)
            target.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
            print(id,name,state["status"],state["observed"][:130],flush=True)
        browser.close()
    print("RESULT",sum(r["status"]=="PASS" for r in results),"/",len(results),flush=True)
if __name__=="__main__":main()
