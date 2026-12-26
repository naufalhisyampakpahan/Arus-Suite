"""Actual native inspector GUI. Native engine, code registry, resolve success/error, and no input mutation."""
import json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   page=b.new_page(viewport={"width":1366,"height":768},accept_downloads=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   url=f"http://127.0.0.1:{srv.server_port}"
   page.goto(url+"/?module=workbench")
   before=w.revision();case=w.project.case;raw=case.read_bytes()
   # No unauthenticated endpoint; no unstamped or stale resolve.
   assert page.request.get(url+"/api/native/inventory").status==403
   assert page.request.get(url+"/api/native/diagnostics").status==403
   assert page.request.post(url+"/api/native/resolve",data={}).status==403
   h={"X-Arus-Token":TOKEN}
   assert page.request.post(url+"/api/native/resolve",data={},headers=h).status==409
   assert page.request.post(url+"/api/native/resolve",data={},headers={**h,"X-Arus-Revision":"stale"}).status==409
   page.click("#nativeInspectorWB")
   expect(page.locator("#nativeFlowBackends")).to_have_text("cpu")
   expect(page.locator("#nativeKernelBackends")).to_contain_text("cpu-native")
   expect(page.locator(".inspector-note")).to_contain_text("Bukan jaminan GPU")
   page.screenshot(path="build/Arus25-engine.png")
   page.click('[data-native-tab="diag"]')
   expect(page.locator("#nativeDiagCount")).to_contain_text("324 / 324")
   expect(page.locator("[data-diag-code]")).to_have_count(40)
   page.click("#nativeDiagNext");expect(page.locator("#nativeDiagCount")).to_contain_text("2 / 9")
   page.fill("#nativeDiagSearch","CASE001");expect(page.locator("[data-diag-code]")).to_have_count(1)
   expect(page.locator('[data-diag-code="CASE001"]')).to_contain_text("Galat")
   expect(page.locator('[data-diag-code="CASE001"]')).to_contain_text("not valid TOML")
   page.select_option("#nativeDiagSeverity","note");expect(page.locator("[data-diag-code]")).to_have_count(0)
   page.select_option("#nativeDiagSeverity","all");page.screenshot(path="build/Arus25-diagnostics.png")
   with page.expect_download() as dl:page.click("#nativeCodesJSON")
   codes=json.loads(Path(dl.value.path()).read_text());assert len(codes["codes"])==324
   page.click('[data-native-tab="case"]')
   page.fill("#nativeOverrideThreads","2");page.fill("#nativeOverrideIterations","120")
   page.click("#nativeResolveRun");expect(page.locator("#nativeResolveVerdict")).to_contain_text("RESOLVE BERHASIL")
   page.fill("#nativeDiffSearch","solver.max_iterations");expect(page.locator('[data-native-path="solver.max_iterations"]')).to_contain_text("120")
   expect(page.locator('[data-native-path="solver.max_iterations"]')).to_contain_text("Berbeda")
   page.fill("#nativeDiffSearch","run.threads");expect(page.locator('[data-native-path="run.threads"]')).to_contain_text("2")
   page.fill("#nativeDiffSearch","");page.select_option("#nativeDiffStatus","changed")
   page.screenshot(path="build/Arus25-resolve.png")
   page.locator("#nativeDiffList").scroll_into_view_if_needed();page.screenshot(path="build/Arus25-diff.png")
   with page.expect_download() as dl:page.click("#nativeResolveTOML")
   assert "max_iterations = 120" in Path(dl.value.path()).read_text()
   with page.expect_download() as dl:page.click("#nativeResolveJSON")
   audit=json.loads(Path(dl.value.path()).read_text());assert audit["native"]["status"]=="finished"
   with page.expect_download() as dl:page.click("#nativeResolveCSV")
   assert "solver.max_iterations" in Path(dl.value.path()).read_text()
   assert w.revision()==before and case.read_bytes()==raw and not (w.project.folder/"runs").exists()
   # An externally changed case invalidates export of the previously resolved snapshot.
   case.write_bytes(raw+b"\n# external edit\n")
   page.click("#nativeResolveJSON")
   expect(page.locator("#nativeResolveStatus")).to_contain_text("Kasus berubah")
   expect(page.locator("#nativeResolveTOML")).to_have_count(0)
   case.write_bytes(raw)
   # Validate range and failure with an actual invalid schema field.
   page.fill("#nativeOverrideThreads","0");page.click("#nativeResolveRun")
   expect(page.locator("#nativeResolveStatus")).to_contain_text("Masukkan bilangan bulat")
   page.click("#nativeClose")
   case.write_bytes(raw+b"\n[unknown_root]\nunsupported = 1\n")
   page.reload();page.click("#nativeInspectorWB");page.click('[data-native-tab="case"]');page.click("#nativeResolveRun")
   expect(page.locator("#nativeResolveVerdict")).to_contain_text("RESOLVE DITOLAK NATIVE")
   expect(page.locator("#nativeResolveOutput")).to_contain_text("CASE002")
   expect(page.locator("#nativeResolveOutput")).to_contain_text(".unknown_root")
   expect(page.locator("#nativeResolveOutput")).to_contain_text("Baris 33")
   expect(page.locator("#nativeResolveOutput")).to_contain_text("Nama parameter tidak dikenal engine")
   expect(page.locator("#nativeResolveTOML")).to_have_count(0)
   page.screenshot(path="build/Arus25-native-reject.png")
   page.click("#nativeExplain0");expect(page.locator('[data-diag-code="CASE002"]')).to_be_visible()
   expect(page.locator('[data-diag-code="CASE002"]')).to_contain_text("nearest key")
   page.click('[data-native-tab="case"]');page.click("#nativeOpenEditor")
   expect(page.locator("#advancedText")).to_have_value(raw.decode()+ "\n[unknown_root]\nunsupported = 1\n")
   page.click("#dialogClose")
   # Actual failed flow precheck exposes native code in the monitor, and one click looks it up.
   page.goto(url+"/?module=flow");page.click("#checkBtn")
   expect(page.locator("#phaseTag")).to_have_text("GAGAL",timeout=25000)
   expect(page.locator(".diagnostic-panel")).to_contain_text("CASE002")
   page.click("#nativeDiagLookup");expect(page.locator('[data-diag-code="CASE002"]')).to_be_visible()
   expect(page.locator("#nativeDiagSearch")).to_have_value("CASE002")
   page.screenshot(path="build/Arus25-flow-lookup.png")
   page.click("#nativeClose");case.write_bytes(raw);w.clear()
   # Direct Flow module access including English locale.
   page.goto(url+"/?module=flow");page.select_option("#locale","en");page.click("#nativeResolveFlow")
   expect(page.locator("#nativePanel")).to_contain_text("Does not validate mesh")
   page.click("#nativeResolveRun");expect(page.locator("#nativeResolveVerdict")).to_contain_text("RESOLVED")
   page.click("#nativeClose")
   w.exe=None;page.goto(url+"/?module=workbench");expect(page.locator("#nativeInspectorWB")).to_be_disabled()
   assert not errors,errors
   b.close()
 finally:srv.shutdown();srv.server_close()
print("PASS native engine/backends, 324-code registry with search/pagination, actual resolver, native rejection→lookup, exports, locale, token/stale and no mutations")
