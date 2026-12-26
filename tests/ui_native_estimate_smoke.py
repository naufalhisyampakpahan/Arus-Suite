"""Actual native estimate via installed GUI using Chromium, no mocked results."""
import json,os,tempfile,threading,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver,ROOT
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   page=b.new_page(viewport={"width":1366,"height":768},accept_downloads=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   url=f"http://127.0.0.1:{srv.server_port}";page.goto(url+"/?module=workbench")
   before=w.revision();case=w.project.case;raw=case.read_bytes();h={"X-Arus-Token":TOKEN}
   assert page.request.post(url+"/api/native/estimate",data={}).status==403
   assert page.request.post(url+"/api/native/estimate",data={},headers=h).status==409
   assert page.request.post(url+"/api/native/estimate",data={},headers={**h,"X-Arus-Revision":"stale"}).status==409
   page.click("#nativeEstimateWB")
   page.fill("#nativeEstimateIterations","120");page.fill("#nativeEstimateThreads","2");page.click("#nativeEstimateRun")
   expect(page.locator("#nativeEstimateVerdict")).to_contain_text("ESTIMASI NATIVE")
   expect(page.locator("#nativeEstimateMetrics")).to_contain_text("1,536")
   expect(page.locator("#nativeEstimateLevels")).to_contain_text("120")
   expect(page.locator("#nativeEstimateBudget")).to_contain_text("solver.max_iterations")
   expect(page.locator("#nativeEstimateWallBasis")).to_contain_text("RUN012")
   expect(page.locator("#nativeEstimateCapacity")).to_contain_text("DI BAWAH")
   page.screenshot(path="build/Arus26-estimate.png")
   page.fill("#nativeEstimateRam","1");expect(page.locator("#nativeEstimateCapacity")).to_contain_text("WASPADA")
   page.locator("#nativeEstimateCapacity").scroll_into_view_if_needed();page.get_by_text("Contoh nyata mengapa perlu cadangan",exact=True).click();expect(page.locator("details[open]")).to_contain_text("52,79 MiB");page.screenshot(path="build/Arus26-capacity.png")
   page.get_by_text("Contoh nyata mengapa perlu cadangan",exact=True).click();page.fill("#nativeEstimateRam","0");expect(page.locator("#nativeEstimateCapacity")).to_contain_text("kapasitas positif")
   page.fill("#nativeEstimateRam","1024");page.locator("#nativeEstimateFiles").scroll_into_view_if_needed();page.screenshot(path="build/Arus26-output.png")
   with page.expect_download() as dl:page.click("#nativeEstimateJSON")
   audit=json.loads(Path(dl.value.path()).read_text());r=audit["native"]["result"]
   assert r["cells"]==1536 and r["steps"]==[120] and r["device_memory"]==0 and r["wall_time"] is None
   with page.expect_download() as dl:page.click("#nativeEstimateCSV")
   assert "fields.vtkhdf" in Path(dl.value.path()).read_text()
   assert w.revision()==before and case.read_bytes()==raw and not (w.project.folder/"runs").exists()
   case.write_bytes(raw+b"\n# external edit\n");page.click("#nativeEstimateJSON");expect(page.locator("#nativeEstimateStatus")).to_contain_text("Proyek berubah");expect(page.locator("#nativeEstimateFiles")).to_have_count(0)
   case.write_bytes(raw);page.click("#nativeClose")
   # Native error, lookup, and oversized preview guard.
   case.write_bytes(raw+b"\n[unknown_root]\nunsupported = 1\n");page.reload();page.click("#nativeEstimateWB");page.click("#nativeEstimateRun")
   expect(page.locator("#nativeEstimateVerdict")).to_contain_text("ESTIMASI DITOLAK NATIVE")
   expect(page.locator("#nativeEstimateOutput")).to_contain_text("CASE002");expect(page.locator("#nativeEstimateFiles")).to_have_count(0)
   page.click("#nativeEstimateExplain0");expect(page.locator('[data-diag-code="CASE002"]')).to_be_visible()
   page.click("#nativeClose");case.write_text(raw.decode().replace("24, 8, 8","512, 512, 512"));page.reload();page.click("#nativeEstimateWB");page.click("#nativeEstimateRun")
   expect(page.locator("#nativeEstimateStatus")).to_contain_text("250,000-cell preview limit");page.click("#nativeClose")
   case.write_bytes(raw);page.goto(url+"/?module=flow");page.click("#nativeEstimateFlow");page.fill("#nativeEstimateThreads","0");page.click("#nativeEstimateRun")
   expect(page.locator("#nativeEstimateStatus")).to_contain_text("Masukkan bilangan bulat");page.click("#nativeClose")
   # Actual transient with fixed time-step count.
   case.write_bytes((ROOT/"examples/heated-transient.toml").read_bytes());w.clear();page.goto(url+"/?module=flow");page.select_option("#locale","en");page.click("#nativeEstimateFlow");page.click("#nativeEstimateRun")
   expect(page.locator("#nativeEstimateOutput")).to_contain_text("Configured time-step count")
   expect(page.locator("#nativeEstimateLevels")).to_contain_text("8");expect(page.locator("#nativeEstimateBudget")).to_have_count(0)
   expect(page.locator("#nativeEstimateWallBasis")).to_contain_text("no benchmark")
   page.screenshot(path="build/Arus26-transient.png")
   page.click("#nativeClose");case.write_bytes(raw);w.clear()
   w.phase="running";page.goto(url+"/?module=workbench");page.click("#nativeEstimateWB");expect(page.locator("#nativeEstimateRun")).to_be_disabled();expect(page.locator("#nativePanel")).to_contain_text("Wait until the current run")
   page.click("#nativeClose");w.phase="idle";w.exe=None;page.reload();expect(page.locator("#nativeEstimateWB")).to_be_disabled()
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print("PASS actual native cost preview, budgets, transient count, outputs/exports, stale identity, token/idle, diagnostic and oversized rejection, locale/no solver")
