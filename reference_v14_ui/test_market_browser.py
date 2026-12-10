"""Synthetic HTTP fixtures only; tests both country routes and independent fetch."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from reliability import TW_SOURCES
import datetime,json,math
now=datetime.date.today();rows=[]
for y in range(1990,now.year+1):
 for m in range(1,13):
  d=datetime.date(y,m,1)
  if d<=now:rows.append([d.isoformat(),100+(y-1990)*.8+m*.05+math.sin(m*.8+y)*3])
fixtures={}
for g,(_,_,_,ids) in TW_SOURCES.items():
 data={}
 for id in ids:
  rr=rows if g not in ('gdp','exp') else [r for r in rows if r[0][5:7] in ('01','04','07','10')]
  data[id]=[[d,28+round(math.sin(i/4)*4) if id=='TW_SCORE' else 52+math.sin(i/4)*3 if id in ('TW_PMI','TW_NMI','TW_ORDER') else 3+math.sin(i/4) if id in ('TW_GDP','TW_CONS','TW_INV','TW_CPI','TW_UNEMP','TW_RATE') else v] for i,(d,v) in enumerate(rr)]
 fixtures[g]={'state':'live','source':'SYNTHETIC TEST / 合成資料','fetched':datetime.datetime.now(datetime.timezone.utc).isoformat(),'series':data}
source=Path('index.html').read_text();head,js=source.split('<script>',1);js=js.replace('location.','testLocation.')
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 for country in ['US','TW']:
  page=b.new_page(viewport={'width':1440,'height':1100});page.set_default_timeout(30000);errors=[];page.on('pageerror',lambda e:errors.append(e.message))
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#market"};const fixtures='+json.dumps(fixtures)+''';let failMarket=false;window.fetch=async function(url){let o;if(url.includes('/api/health'))o={version:'14.0'};else if(failMarket)o={state:'failed',error:'synthetic disconnect'};else if(url.includes('/api/taiwan?'))o=fixtures[url.split('group=')[1].split('&')[0]];else if(url.includes('/api/twse?')){let q=new URLSearchParams(url.split('?')[1]),symbol=q.get('symbol'),month=q.get('month'),rows=[];let base=new Date(month+'-01T00:00:00Z');for(let d=1;d<=31;d++){let x=new Date(base);x.setUTCDate(d);if(x.toISOString().slice(0,7)!==month||x>new Date()||[0,6].includes(x.getUTCDay()))continue;rows.push([x.toISOString().slice(0,10),(symbol==='TAIEX'?21000:50)+Math.sin(d*.4)*3+(x.getUTCMonth()+1)*2]);}o={symbol,month,rows,state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:new Date().toISOString()}}else if(url.includes('/api/series?id=')){let id=url.split('id=')[1].split('&')[0],x=buildDemo()[id];if(['SP500','NASDAQCOM','DGS10','DGS2','BAMLH0A0HYM2','DTWEXBGS','DEXTAUS','DCOILWTICO'].includes(id)){let rows=[];let base=new Date();for(let i=420;i>=0;i--){let d=new Date(base);d.setUTCDate(d.getUTCDate()-i);if([0,6].includes(d.getUTCDay()))continue;let v=({SP500:5400,NASDAQCOM:17500,DGS10:4,DGS2:3.8,BAMLH0A0HYM2:3.2,DTWEXBGS:120,DEXTAUS:32,DCOILWTICO:70})[id];rows.push([d.toISOString().slice(0,10),v*(1+.0005*(420-i)+.015*Math.sin(i/14))]);}x={rows}}o=x?{...x,state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:new Date().toISOString()}:{state:'failed',error:'synthetic missing'}}else o={state:'failed',error:'synthetic missing'};return {ok:true,json:async()=>o}};\n'''
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy && !mkBusy',timeout=30000);assert page.locator('#market').is_visible(),errors
  assert page.locator('#countryHeading').inner_text()==('美國' if country=='US' else '台灣')+'金融市場與 ETF 研究';assert page.locator('aside nav a[href="#market"]').is_visible()
  assert page.locator('#mkCards button').count()>=6;assert page.evaluate('mkResults.some(x=>x.valid)'),page.evaluate('mkResults')
  assert page.locator('#mkDetail svg').count()==1
  for key in ['bonds','fx','commodity','stocks']:page.locator(f'[data-mkpath="{key}"]').click();assert page.evaluate('mkPath')==key
  page.evaluate("document.getElementById('mkEPS').value=-20;document.getElementById('mkPE').value=-40;mkLab()")
  assert '-52' in page.locator('#mkEquity').inner_text();page.locator('#mkReset').click();assert '0' in page.locator('#mkEquity').inner_text()
  page.locator('#mkEtfFetch').click();page.wait_for_function('!mkEtfBusy');assert page.evaluate('mkETF.symbol==="0050" && mkETF.rows.length>20'),page.locator('#mkEtfStatus').inner_text();assert '未調整收盤價' in page.locator('#mkEtfResult').inner_text()
  page.locator('#mkImportKind').evaluate("e=>e.closest('details').open=true");page.locator('#mkImportKind').select_option('ETF');today=datetime.date.today();csv='date,value\n'+(today-datetime.timedelta(days=91)).isoformat()+',100\n'+today.isoformat()+',105\n';page.locator('#mkFile').set_input_files({'name':'total.csv','mimeType':'text/csv','buffer':csv.encode()});page.locator('#mkImport').click();page.wait_for_function('!!mkManual.ETF_0050');assert '手動含息總報酬指數' in page.locator('#mkEtfResult').inner_text()
  page.locator('#mkClear').click();assert page.evaluate('!mkManual.ETF_0050');page.locator('#mkSpan').select_option('365');page.wait_for_function('!mkBusy');assert page.evaluate('mkResults.some(x=>x.valid)');page.locator('#mkSpan').select_option('90');
  page.evaluate("document.getElementById('mkStatus').textContent='合成測試｜僅展示功能，非真實經濟數據';document.getElementById('status').textContent='合成測試資料，非線上更新';document.getElementById('countryStatus').textContent='合成資料預覽';document.getElementById('mkExport').disabled=true;document.body.classList.add('no-motion');window.scrollTo(0,0);document.querySelector('main').scrollTop=0;document.querySelector('#market').scrollIntoView({block:'start'});")
  page.evaluate("document.querySelector('#market').scrollIntoView({block:'start',behavior:'instant'});");page.wait_for_timeout(700);page.screenshot(path=f'/mnt/data/Macro_Research_v14_{country}_preview.png',full_page=False)
  if country=='TW':
   page.evaluate("document.querySelector('#mkEtfStatus').textContent='合成測試｜非真實 ETF 收盤價';document.querySelector('#mkEtfResult h4').textContent+='（合成測試資料）'");page.locator('#mkEtfResult').scroll_into_view_if_needed();page.screenshot(path='/mnt/data/Macro_Research_v14_ETF_preview.png',full_page=False)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'),page.evaluate('document.documentElement.scrollWidth')
  page.evaluate("testLocation.hash='#linkage';openPage()");assert page.locator('#linkage').is_visible() and not page.locator('#market').is_visible();page.wait_for_function('!lkBusy')
  page.evaluate("testLocation.hash='#market';openPage();failMarket=true");page.locator('#mkRefresh').click();page.wait_for_function('!mkBusy');assert page.evaluate('mkResults.every(x=>!x.valid)');assert page.locator('#mkExport').is_disabled();assert not errors,errors
  page.close()
 b.close()
print('PASS V14 browser: both countries, actual chart rendering, ETF mock prices and CSV, sensitivity controls, 365-day extension, mobile, prior linkage route, failure handling.')
