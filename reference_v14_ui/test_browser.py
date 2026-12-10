"""Optional browser smoke test (requires Playwright and Chromium). Mock data only."""
from playwright.sync_api import sync_playwright
import datetime, os
from pathlib import Path
from reliability import TW_SOURCES
p=Path('index.html').read_text()
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
 def route(r):
  u=r.request.url
  if '/api/health' in u:r.fulfill(json={'version':'9.0','proxy_configured':False,'archive_configured':False})
  elif '/api/taiwan?' in u:
   group=u.split('group=')[1].split('&')[0];ids=TW_SOURCES[group][3];rows=[[f'{y}-{m:02d}-01',100+(y-2020)*12+m] for y in range(2020,2027) for m in (range(1,13) if group not in ('gdp','exp') else [1,4,7,10]) if datetime.date(y,m,1)<=datetime.date.today()];r.fulfill(json={'state':'live','source':'合成測試','fetched':datetime.datetime.now(datetime.timezone.utc).isoformat(),'series':{i:rows for i in ids}})
  elif '/api/series?' in u:r.fulfill(json={'state':'failed','error':'Synthetic network failure'})
  else:r.fulfill(status=200,content_type='text/html',body=p)
 page.route('http://127.0.0.1:8765/**',route)
 page.goto('http://127.0.0.1:8765/?country=US');page.wait_for_function("document.getElementById('status').textContent.includes('更新結束')",timeout=10000);assert page.locator('#countryHeading').inner_text()=='美國總體經濟分析';assert page.locator('#diagRows tr').count()==43;page.locator('a[href="#diagnostics"]').first.click();assert page.locator('#diagnostics').is_visible()
 page.locator('#countryTW').click();page.wait_for_function("document.getElementById('status').textContent.includes('更新結束')",timeout=10000);assert page.locator('#countryHeading').inner_text()=='台灣總體經濟分析';assert page.locator('#twCharts article').count()==20;assert not page.locator('#engine').is_visible();assert not page.locator('#cycleHero').is_visible();assert page.locator('#twHome').is_visible();assert page.locator('#diagRows tr').count()==20
 page.goto('file://'+str(Path('index.html').resolve()));page.wait_for_function("document.getElementById('status').textContent.includes('未連線')",timeout=10000);assert not page.locator('#refresh').is_disabled();assert not errs,errs
 print('PASS browser: US 43 diagnostics, simulated failure finishes, TW 20 cards + separate view, file startup terminates. Synthetic data only.');b.close()
