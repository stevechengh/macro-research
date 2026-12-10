"""Browser DOM tests using synthetic data and a mocked transport, no actual network."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json, datetime
from reliability import TW_SOURCES
source=Path('index.html').read_text()
# Replace browser address in JS only for test because actual loopback navigation is blocked in build environment.
head,js=source.split('<script>',1);js=js.replace('location.','testLocation.')
now=datetime.date.today(); rows=[]
for y in range(1990,now.year+1):
 for m in range(1,13):
  d=datetime.date(y,m,1)
  if d<=now: rows.append([d.isoformat(),100+(y-1990)*.8+m*.05])
fixtures={}
for g,(_,_,_,ids) in TW_SOURCES.items():
 data={}
 for id in ids:
  rr=rows if g not in ('gdp','exp') else [r for r in rows if r[0][5:7] in ('01','04','07','10')]
  data[id]=[[d,28 if id=='TW_SCORE' else 52 if id in ('TW_PMI','TW_NMI') else 3 if id in ('TW_GDP','TW_CONS','TW_INV','TW_CPI','TW_UNEMP') else v] for d,v in rr]
 fixtures[g]={'state':'live','source':'synthetic test only','fetched':datetime.datetime.now(datetime.timezone.utc).isoformat(),'series':data}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);
 for country in ('US','TW'):
  page=b.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(e.stack))
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#overview"}; const fixtures='+json.dumps(fixtures)+'; window.fetch=async function(url){let o=url.includes("/api/health")?{version:"12.0"}:url.includes("/api/taiwan?")?fixtures[url.split("group=")[1].split("&")[0]]:{state:"failed",error:"synthetic failure"};return {ok:true,json:async()=>o}};\n'
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_timeout(1500);print(country,errors,page.locator("#status").inner_text(),flush=True);assert not errors,errors
  assert page.locator('#countryHeading').inner_text()==('美國' if country=='US' else '台灣')+'總體經濟分析'
  if country=='TW':
   assert page.locator('#twCharts article').count()==20; assert page.locator('#twHome #calLive').count()==1
   page.evaluate('renderTW()');assert page.locator('#calLive').count()==1
  page.evaluate("testLocation.hash='#calibration';openPage()")
  assert page.locator('#calibration').is_visible();assert not page.locator('#twHome').is_visible()
  if country=='TW':
   page.locator('#calStart').fill('2012-01');page.locator('#calSplit').fill('2017-01');page.locator('#calEnd').fill('2023-04');page.locator('#calRun').click();page.wait_for_function("document.getElementById('calStatus').textContent.startsWith('完成') || document.getElementById('calStatus').textContent.startsWith('未完成')",timeout=30000);assert page.locator('#calStatus').inner_text().startswith('完成'),page.locator('#calStatus').inner_text();assert page.locator('#calCandidates tr').count()==3;assert page.locator('#calTimeline svg').count()==1;page.screenshot(path='/mnt/data/Macro_Research_v14_regression_regression_regression_regression_calibration_preview.png',full_page=False)
  assert not errors,errors;page.close()
 b.close()
print('PASS inherited V8 DOM smoke with mocked address / transport: country views, diagnostics, TW repeat render, calibration timeline / controls.')
