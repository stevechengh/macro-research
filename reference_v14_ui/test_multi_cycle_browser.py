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
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#multiCycle"}; const fixtures='+json.dumps(fixtures)+'; window.fetch=async function(url){let o=url.includes("/api/health")?{version:"12.0"}:url.includes("/api/taiwan?")?fixtures[url.split("group=")[1].split("&")[0]]:{state:"failed",error:"synthetic failure"};return {ok:true,json:async()=>o}};\n'
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy');assert page.locator('#multiCycle').is_visible();assert page.locator('#mcAxes button').count()==6
  assert page.locator('#mcCountry').inner_text().startswith('美國' if country=='US' else '台灣')
  if country=='US':
   assert page.locator('#mcExport').is_disabled();assert page.evaluate('mcResult.axes.every(a=>a.coverage===0)')
   page.evaluate('''()=>{let x=buildDemo(); x.Y694RC1Q027SBEA.rows=x.GDP.rows.map(([d,v],i)=>[d,v*(.022+i*.00008)]); for(let d of defs)acceptUS(d,{...x[d.id],state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:now()});render();}''')
  assert page.locator('#mcDetail svg').count()>0
  for i in range(6):
   page.locator(f'#mcAxes button[data-axis="{i}"]').click();assert page.locator('#mcDetail article').count()>0
  page.locator('#mcYears button[data-years="1"]').click();assert page.evaluate('mcResult.years===1')
  page.locator('#mcAxes button[data-axis="1"]').click()
  if country=='TW':
   assert page.evaluate('mcResult.axes[1].label==="僅有輔助證據"')
   page.locator('#mcImport summary').click();page.locator('#mcManualId').select_option('TW_PROD_DIRECT');raw='date,value\n'+'\n'.join(d+','+str(v) for d,v in rows);page.locator('#mcFile').set_input_files({'name':'test.csv','mimeType':'text/csv','buffer':raw.encode()});page.locator('#mcLoad').click();page.wait_for_function('!!mcManual.TW_PROD_DIRECT');assert page.evaluate('mcResult.axes[1].items[0].manual && mcResult.axes[1].items[0].state!=="unknown"');page.locator('#mcClear').click();assert page.evaluate('mcResult.axes[1].items[0].state==="unknown"');page.locator('#mcImport summary').click()
  page.locator('#mcYears button[data-years="5"]').click();page.evaluate("document.getElementById('mcStatus').textContent='合成測試資料｜僅展示畫面，非實際經濟數據。'; document.getElementById('countryStatus').textContent='合成測試｜僅作功能示範'; document.getElementById('status').textContent='合成資料已載入（非線上更新）'")
  page.screenshot(path=f'/mnt/data/Macro_Research_v14_regression_regression_regression_{country}_preview.png',full_page=True)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
  page.evaluate("testLocation.hash='#overview';openPage()");assert page.locator('#mcQuick').is_visible();assert not page.locator('#multiCycle').is_visible()
  assert not errors,errors;page.close()
 b.close()
print('PASS V10 browser: both countries, data-failure handling, charts, six tabs, window selection, manual import and removal, responsive layout, overview.')
