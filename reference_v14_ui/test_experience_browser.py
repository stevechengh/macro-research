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
  page=b.new_page(viewport={'width':1440,'height':1100});page.set_default_timeout(7000);errors=[];page.on('pageerror',lambda e:errors.append(e.message))
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#overview"};const fixtures='+json.dumps(fixtures)+''';let failMarket=false;window.fetch=async function(url){let o;if(url.includes('/api/health'))o={version:'14.0'};else if(failMarket)o={state:'failed',error:'synthetic disconnect'};else if(url.includes('/api/taiwan?'))o=fixtures[url.split('group=')[1].split('&')[0]];else if(url.includes('/api/twse?')){let q=new URLSearchParams(url.split('?')[1]),symbol=q.get('symbol'),month=q.get('month'),rows=[];let base=new Date(month+'-01T00:00:00Z');for(let d=1;d<=31;d++){let x=new Date(base);x.setUTCDate(d);if(x.toISOString().slice(0,7)!==month||x>new Date()||[0,6].includes(x.getUTCDay()))continue;rows.push([x.toISOString().slice(0,10),(symbol==='TAIEX'?21000:50)+Math.sin(d*.4)*3+(x.getUTCMonth()+1)*2]);}o={symbol,month,rows,state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:new Date().toISOString()}}else if(url.includes('/api/series?id=')){let id=url.split('id=')[1].split('&')[0],x=buildDemo()[id];if(['SP500','NASDAQCOM','DGS10','DGS2','BAMLH0A0HYM2','DTWEXBGS','DEXTAUS','DCOILWTICO'].includes(id)){let rows=[];let base=new Date();for(let i=420;i>=0;i--){let d=new Date(base);d.setUTCDate(d.getUTCDate()-i);if([0,6].includes(d.getUTCDay()))continue;let v=({SP500:5400,NASDAQCOM:17500,DGS10:4,DGS2:3.8,BAMLH0A0HYM2:3.2,DTWEXBGS:120,DEXTAUS:32,DCOILWTICO:70})[id];rows.push([d.toISOString().slice(0,10),v*(1+.0005*(420-i)+.015*Math.sin(i/14))]);}x={rows}}o=x?{...x,state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:new Date().toISOString()}:{state:'failed',error:'synthetic missing'}}else o={state:'failed',error:'synthetic missing'};return {ok:true,json:async()=>o}};\n'''
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy && !rxOtherBusy && rxOtherAttempted',timeout=30000);assert not errors,errors
  assert page.locator('#rxHome').is_visible();assert not page.locator('#rxPro').is_visible();assert page.locator('#rxDual .rx-nation').count()==2;assert page.locator('#rxCards .rx-card').count()==6
  assert page.evaluate("rxRead('GDPC1').valid && rxRead('TW_GDP').valid"),page.locator('#rxStatus').inner_text()
  assert page.evaluate("period(rxRead('GDPC1').latest[0],'Q')<period(now(),'Q') && period(rxRead('TW_GDP').latest[0],'Q')<period(now(),'Q')")
  assert not page.locator('#cycleHero').is_visible() and not page.locator('#twHome').is_visible()
  assert not page.locator('aside nav a[href="#calibration"]').is_visible()
  page.evaluate("document.getElementById('status').textContent='合成測試資料｜非真實經濟狀況';document.getElementById('countryStatus').textContent='合成測試｜介面展示';document.body.classList.add('no-motion');")
  page.screenshot(path=f'/mnt/data/Macro_Research_v14_{country}_preview.png',full_page=False)
  page.locator('[data-rx-mode="advanced"]').click();assert page.evaluate('rxMode==="advanced"');assert page.locator('#rxHome').is_visible();assert page.locator('#twHome' if country=='TW' else '#cycleHero').is_visible();assert page.locator('aside nav a[href="#scenario"]').is_visible();assert not page.locator('aside nav a[href="#calibration"]').is_visible()
  page.locator('[data-rx-mode="pro"]').click();assert page.locator('#rxPro').is_visible() and not page.locator('#rxHome').is_visible();assert page.locator('#rxAuditRows tr').count()==(20 if country=='TW' else 43);assert page.locator('aside nav a[href="#calibration"]').is_visible();assert not page.locator('#rxExport').is_disabled()
  page.screenshot(path=f'/mnt/data/Macro_Research_v14_{country}_pro_preview.png',full_page=False)
  page.locator('[data-rx-mode="basic"]').click();assert page.locator('#rxHome').is_visible();assert not page.locator('#rxPro').is_visible();assert not page.locator('#twHome').is_visible() and not page.locator('#cycleHero').is_visible()
  page.evaluate("testLocation.hash='#scenario';openPage()");assert page.locator('#scenario').is_visible() and not page.locator('#rxHome').is_visible();assert page.evaluate('rxMode==="advanced"')
  page.evaluate("testLocation.hash='#calibration';openPage()");assert page.locator('#calibration').is_visible() and page.evaluate('rxMode==="pro"')
  page.evaluate("testLocation.hash='#overview';openPage()");page.locator('[data-rx-mode="basic"]').click();page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'),page.evaluate('document.documentElement.scrollWidth')
  page.evaluate("failMarket=true");page.locator('#rxRefresh').click();page.wait_for_function('!busy && !twBusy && !rxOtherBusy',timeout=30000);assert page.evaluate("!rxRead('GDPC1').valid && !rxRead('TW_GDP').valid");assert '缺少有效 GDP' in page.locator('#rxConclusion').inner_text();assert page.locator('#rxCards .rx-card strong').all_text_contents()==['—']*6
  assert not errors,errors
  page.close()
 b.close()
print('PASS V14 both countries: dual summary, 3 reading modes, routes, data evidence, mobile, and simulated disconnect.')
