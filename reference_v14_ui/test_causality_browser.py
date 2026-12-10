"""Browser tests: synthetic transport only, no live economic observations."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from reliability import TW_SOURCES
import datetime,json,math
source=Path('index.html').read_text();head,js=source.split('<script>',1);js=js.replace('location.','testLocation.')
now=datetime.date.today();rows=[]
for y in range(2015,now.year+1):
 for m in range(1,13):
  d=datetime.date(y,m,1)
  if d<=now: rows.append([d.isoformat(),100+(y-2015)*.8+m*.05+math.sin(m*.8+y)*3])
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
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#causality"}; const fixtures='+json.dumps(fixtures)+'; window.fetch=async function(url){let o=url.includes("/api/health")?{version:"12.0"}:url.includes("/api/taiwan?")?fixtures[url.split("group=")[1].split("&")[0]]:{state:"failed",error:"synthetic failure"};return {ok:true,json:async()=>o}};\n'
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy');assert page.locator('#causality').is_visible();assert page.locator('#causeTabs button').count()==4;assert page.locator('#causeFlow button').count()==5
  assert page.locator('#causeCountry').inner_text().startswith('美國' if country=='US' else '台灣')
  if country=='US':
   assert page.locator('#causeExport').is_disabled();assert page.locator('#causeFlow button[data-state=unknown]').count()==5
   # Feed synthetic data through the normal acceptance state to exercise the chart and export UI.
   page.evaluate('''()=>{let x=buildDemo(); for(let d of defs)acceptUS(d,{...x[d.id],state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:now()});render();}''')
   assert page.locator('#causeDetail svg').count()>0
  else: assert page.locator('#causeDetail svg').count()>0
  for i in range(4):
   page.locator(f'#causeTabs button[data-path="{i}"]').click();assert page.locator('#causeFlow button').count()==5
   page.locator('#causeNext').click();assert page.locator('#causeStep').inner_text().startswith('2 / 5')
   page.locator('#causePrev').click();assert page.locator('#causeStep').inner_text().startswith('1 / 5')
   page.locator('#causeFlow button[data-node="4"]').click();assert page.locator('#causeNext').is_disabled()
  page.locator('#causeTabs button[data-path="0"]').click();page.locator('#causePlay').click();page.wait_for_function('causeIndex===1',timeout=6000);page.locator('#causePlay').click();assert page.evaluate('causeTimer===null');
  page.locator('#causeTabs button[data-path="0"]').click();page.evaluate("document.getElementById('causeStatus').textContent='合成測試資料｜僅展示畫面，非實際經濟數據。'")
  page.screenshot(path=f'/mnt/data/Macro_Research_v14_regression_regression_regression_regression_{country}_preview.png',full_page=True)
  page.locator('#motion').click();assert page.locator('#causePlay').is_disabled();page.locator('#motion').click();assert not page.locator('#causePlay').is_disabled();
  page.set_viewport_size({'width':390,'height':844});assert page.locator('#causeFlow button').count()==5;assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
  page.evaluate("testLocation.hash='#overview';openPage()");assert page.locator('#causeQuick').is_visible();assert not page.locator('#causality').is_visible()
  assert not errors,errors;page.close()
 b.close()
print('PASS V9: US/TW paths, live-failure protection, mock chart evidence, navigation, autoplay/pause, responsive layout and overview.')
