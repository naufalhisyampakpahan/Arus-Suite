"""Native IF97 steam table through real browser, units, two-phase warnings and exports."""
import tempfile,threading,os,json,csv,math
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(t,find_solver());w=srv.app;digest=w.case_digest();rev=w.revision()
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   ctx=b.new_context(viewport={'width':1366,'height':768},accept_downloads=True);errors=[]
   ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=flow')
   page.click('#flowSteam');expect(page.locator('#steamMode')).to_have_value('satp')
   page.fill('#steam_pressure','0');expect(page.locator('#steamRun')).to_be_disabled();expect(page.locator('#steamHint')).to_contain_text('absolut')
   page.fill('#steam_pressure','1');page.click('#steamRun');expect(page.locator('#steamResult')).to_contain_text('GARIS SATURASI')
   expect(page.locator('#steamResult')).to_contain_text('99,605919 °C');expect(page.locator('#steamResult')).to_contain_text('2.257,513155 kJ/kg')
   page.screenshot(path='build/Arus23-saturation-state.png')
   page.select_option('#steamMode','px');page.fill('#steam_quality','0.4');page.click('#steamRun')
   expect(page.locator('#steamResult')).to_contain_text('Dua fase');expect(page.locator('#steamResult')).to_contain_text('Fraksi massa uap x = 0,4')
   expect(page.locator('#steamResult')).to_contain_text('mcadams');expect(page.locator('#steamResult')).to_contain_text('tidak diberikan sebagai satu nilai tunggal')
   page.screenshot(path='build/Arus23-wet-steam.png')
   with page.expect_download() as dl:page.click('#steamJSON')
   dl.value.save_as('build/Arus23-wet-steam.json')
   s=json.loads(Path('build/Arus23-wet-steam.json').read_text())['native']['state']
   assert s['quality']==.4 and s['viscosity'] is None and s['specific_heat'] is None
   page.select_option('#steamMode','pt');page.fill('#steam_temperature','26.85');page.click('#steamRun')
   expect(page.locator('#steamResult')).to_contain_text('bukan fraksi massa uap fisik')
   page.select_option('#steamMode','ph');page.fill('#steam_pressure','30');page.fill('#steam_enthalpy','115.331273');page.click('#steamRun')
   expect(page.locator('.steam-state-card')).to_contain_text('26,85 °C')
   page.select_option('#steamMode','ps');page.fill('#steam_entropy','0.392294792');page.click('#steamRun')
   expect(page.locator('.steam-state-card')).to_contain_text('26,85 °C')
   page.select_option('#steamMode','tx');page.fill('#steam_temperature','100');page.fill('#steam_quality','0.3');page.click('#steamRun')
   expect(page.locator('#steamResult')).to_contain_text('1,01418 bar abs');expect(page.locator('#steamResult')).to_contain_text('Fraksi massa uap x = 0,3')
   page.select_option('#steamMode','satt');page.click('#steamRun');expect(page.locator('#steamResult')).to_contain_text('GARIS SATURASI')
   page.select_option('#steamMode','ph');page.fill('#steam_pressure','1');page.fill('#steam_enthalpy','-1');page.click('#steamRun')
   expect(page.locator('#steamResult')).to_contain_text('MAT010')
   page.click('#steamTabTable');page.fill('#steamStart','1');page.fill('#steamEnd','10');page.fill('#steamCount','5');page.click('#steamRun')
   expect(page.locator('#steamResult svg')).to_be_visible()
   page.screenshot(path='build/Arus23-steam-table.png')
   with page.expect_download() as dl:page.click('#steamCSV')
   dl.value.save_as('build/Arus23-saturation.csv')
   rows=list(csv.DictReader(open('build/Arus23-saturation.csv')));assert len(rows)==5
   assert float(rows[0]['pressure_bar_abs'])==1 and float(rows[-1]['pressure_bar_abs'])==10
   assert math.isclose(float(rows[0]['h_fg_kJ_kg']),2257.5131550159156,rel_tol=1e-10)
   page.select_option('#steamAxis','temperature');page.fill('#steamStart','40');page.fill('#steamEnd','140');page.fill('#steamCount','3');page.click('#steamRun')
   expect(page.locator('#steamResult svg')).to_be_visible();expect(page.locator('#steamResult')).to_contain_text('140')
   page.click('#dialogClose')
   page.click('#flowMaterial');page.click('#fmSteam');expect(page.locator('#steamMode')).to_have_value('satp')
   page.click('#steamBack');expect(page.locator('#fmMode')).to_be_visible();page.click('#dialogClose')
   assert w.case_digest()==digest and w.revision()==rev
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native IF97 actual GUI, SI conversion, wet steam semantics, saturation plot/table, CSV/JSON, read-only and back')
