"""Original native result tables in actual Chromium, including diagnostic run."""
import csv,json,os,tempfile,time,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver,ROOT
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
def wait(w):
 for _ in range(600):
  if w.phase!="running":break
  time.sleep(.05)
 assert w.phase in ("done","diagnostic"),list(w.logs)
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   page=b.new_page(viewport={"width":1440,"height":900},accept_downloads=True);errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   url=f"http://127.0.0.1:{srv.server_port}";page.goto(url+"/?module=post")
   expect(page.locator("#nativeResultPage")).to_be_disabled()
   h={"X-Arus-Token":TOKEN};path=url+"/api/native/result-page"
   assert page.request.post(path,data={}).status==403
   assert page.request.post(path,data={},headers=h).status==409
   assert page.request.post(path,data={},headers={**h,"X-Arus-Revision":"old"}).status==409
   w.start("flow",2);wait(w);assert w.phase=="done";page.reload()
   page.click("#nativeResultPage");expect(page.locator("#nativePageRange")).to_have_text("1–25 / 29 baris")
   page.select_option("#nativePageLimit","10");expect(page.locator("#nativePageRange")).to_have_text("1–10 / 29 baris")
   page.screenshot(path="build/Arus28-residuals.png")
   page.click("#nativePageNext");expect(page.locator("#nativePageRange")).to_have_text("11–20 / 29 baris")
   page.click("#nativePageNext");expect(page.locator("#nativePageRange")).to_have_text("21–29 / 29 baris");expect(page.locator("#nativePageNext")).to_be_disabled()
   with page.expect_download() as dl:page.click("#nativePageJSON")
   r=json.loads(Path(dl.value.path()).read_text());assert r["native"]["result"]["first"]==20 and len(r["native"]["result"]["rows"])==9
   with page.expect_download() as dl:page.click("#nativePageCSV")
   assert len(list(csv.reader(Path(dl.value.path()).read_text().splitlines())))==10
   page.click("#nativePagePrev");expect(page.locator("#nativePageRange")).to_have_text("11–20 / 29 baris")
   page.select_option("#nativePageSeries","record");page.select_option("#nativePageType","iteration");expect(page.locator("#nativePageRange")).to_have_text("1–10 / 29 baris")
   page.locator(".result-page-table details summary").first.click();expect(page.locator(".result-page-table details[open] pre")).to_contain_text('"momentum"')
   page.screenshot(path="build/Arus28-record.png")
   page.select_option("#nativePageSeries","boundaries");expect(page.locator("#nativePageRange")).to_have_text("1–6 / 6 baris")
   expect(page.locator(".result-page-table")).to_contain_text("mass_flow")
   page.screenshot(path="build/Arus28-boundaries.png")
   # Source mutation must prevent export, even when project revision unchanged.
   f=w.out/"boundaries.csv";raw=f.read_bytes();f.write_bytes(raw+b"\n")
   page.click("#nativePageJSON");expect(page.locator("#nativePageStatus")).to_contain_text("Result sources changed");expect(page.locator("#nativePageRange")).to_have_count(0);f.write_bytes(raw)
   page.click("#nativePageClose")
   # No 3D data still permits native result catalogue.
   w.grid=None;page.reload();expect(page.locator("#nativeResultPage")).to_be_enabled();page.click("#nativeResultPage");expect(page.locator("#nativePageRange")).to_have_text("1–25 / 29 baris");page.click("#nativePageClose")
   page.click("#nextBtn");expect(page.locator("#nativeResultPage")).to_be_enabled();page.click("#nativeResultPage");expect(page.locator("#nativePageRange")).to_have_text("1–25 / 29 baris");page.click("#nativePageClose")
   w.edit({"action":"solve","iterations":1,"tolerance":1e-8});w.start("flow",2);wait(w);assert w.phase=="diagnostic"
   page.reload();page.click("#nativeResultPage");expect(page.locator("#dialogContent .diagnostic-flag")).to_contain_text("HANYA DIAGNOSTIK");expect(page.locator("#nativePageRange")).to_have_text("1–1 / 1 baris")
   page.screenshot(path="build/Arus28-diagnostic.png")
   with page.expect_download() as dl:page.click("#nativePageCSV")
   assert "diagnostic" in dl.value.suggested_filename and w.out.name in dl.value.suggested_filename
   case=w.project.case;raw=case.read_bytes();case.write_bytes(raw+b"\n# external edit\n")
   page.click("#nativePageJSON");expect(page.locator("#nativePageStatus")).to_contain_text("berubah");expect(page.locator("#nativePageRange")).to_have_count(0)
   case.write_bytes(raw);page.click("#nativePageClose")
   case.write_bytes((ROOT/"examples/heated-transient.toml").read_bytes());w.clear();w.start("flow",2);wait(w);assert w.phase=="done"
   page.reload();page.select_option("#locale","en");page.click("#nativeResultPage")
   expect(page.locator("#nativePageSeries")).to_have_value("history")
   expect(page.locator("#nativePageRange")).to_have_text("1–8 / 8 rows")
   page.select_option("#nativePageSeries","record");page.select_option("#nativePageType","step")
   expect(page.locator("#nativePageRange")).to_have_text("1–8 / 8 rows")
   page.screenshot(path="build/Arus28-transient.png")
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print("PASS native pages, 29-row pagination, record filter/object, exports, no 3D, report, diagnostic and stale source/revision")
