"""Browser tests: synthetic transport only, no live economic observations."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from reliability import TW_SOURCES
import datetime,json,math
source=Path('index.html').read_text();head,js=source.split('<script>',1);js=js.replace('location.','testLocation.')
now=datetime.date.today();rows=[]
for y in range(1985,now.year+1):
 for m in range(1,13):
  d=datetime.date(y,m,1)
  if d<=now: rows.append([d.isoformat(),100+(y-1985)*.8+m*.05+math.sin(m*.8+y)*3])
fixtures={}
for g,(_,_,_,ids) in TW_SOURCES.items():
 data={}
 for id in ids:
  rr=rows if g not in ('gdp','exp') else [r for r in rows if r[0][5:7] in ('01','04','07','10')]
  data[id]=[[d,28+round(math.sin(i/4)*4) if id=='TW_SCORE' else 52+math.sin(i/4)*3 if id in ('TW_PMI','TW_NMI') else 3+math.sin(i/4) if id in ('TW_GDP','TW_CONS','TW_INV','TW_CPI','TW_UNEMP') else v] for i,(d,v) in enumerate(rr)]
 fixtures[g]={'state':'live','source':'SYNTHETIC TEST / 合成資料','fetched':datetime.datetime.now(datetime.timezone.utc).isoformat(),'series':data}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 for country in ['US','TW']:
  page=b.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(e.message))
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#scenario"}; const fixtures='+json.dumps(fixtures)+'; window.fetch=async function(url){let o=url.includes("/api/health")?{version:"12.0"}:url.includes("/api/taiwan?")?fixtures[url.split("group=")[1].split("&")[0]]:{state:"failed",error:"synthetic failure"};return {ok:true,json:async()=>o}};\n'
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy');assert page.locator('#scenario').is_visible()
  assert page.locator('#scCountry').inner_text().startswith('美國' if country=='US' else '台灣')
  if country=='US':
   assert page.locator('#scExport').is_disabled();assert page.evaluate('scResult.status==="unknown"')
   page.evaluate('''()=>{let x=buildDemo(); x.Y694RC1Q027SBEA.rows=x.GDP.rows.map(([d,v],i)=>[d,v*(.022+i*.00008)]); for(let d of defs)acceptUS(d,{...x[d.id],state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:now()});render();}''')
  assert page.evaluate('scResult.status==="ready"'),(country,page.evaluate('scResult.evidence'),page.locator('#scStatus').inner_text())
  assert page.locator('#scPaths svg').count()==1
  page.locator('#scCount').select_option('5');assert page.evaluate('scResult.matches.length===5')
  page.locator('#scPaths button[data-horizon="3"]').click();assert page.evaluate('scHorizon===3')
  page.locator('#scMatches button[data-match="1"]').click();assert page.evaluate('scSelected===1');assert page.locator('#scMatchDetail article').count()==6
  page.locator('#scPaths button[data-horizon="12"]').click();page.locator('#scCount').select_option('8')
  page.evaluate("document.getElementById('scStatus').textContent='合成測試資料｜僅展示畫面，非實際經濟數據。'; document.getElementById('countryStatus').textContent='合成測試｜僅作功能示範'; document.getElementById('status').textContent='合成資料已載入（非線上更新）'; document.getElementById('scExport').disabled=true;")
  page.evaluate("document.body.classList.add('no-motion');window.scrollTo(0,0)");page.wait_for_timeout(400)
  page.screenshot(path=f'/mnt/data/Macro_Research_v14_regression_regression_{country}_preview.png',full_page=False)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
  page.evaluate("testLocation.hash='#overview';openPage()");assert page.locator('#scQuick').is_visible();assert not page.locator('#scenario').is_visible()
  page.evaluate("testLocation.hash='#multiCycle';openPage()");assert page.locator('#multiCycle').is_visible()
  if country=='US':
   page.evaluate('demo=true;demoData=buildDemo();render()');assert page.evaluate('scResult.status==="unknown"')
  assert not errors,errors;page.close()
 b.close()
print('PASS V11 browser: both countries, missing data, synthetic fixtures, horizon, analog count, evidence detail, responsive layout, overview, demo exclusion.')
