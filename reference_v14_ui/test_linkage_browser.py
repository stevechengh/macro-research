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
  page=b.new_page(viewport={'width':1440,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(e.message))
  prefix='const testLocation={protocol:"http:",hostname:"127.0.0.1",search:"?country='+country+'",hash:"#linkage"};const fixtures='+json.dumps(fixtures)+''';let failLink=false;window.fetch=async function(url){let o;if(url.includes('/api/health'))o={version:'14.0'};else if(failLink)o={state:'failed',error:'synthetic disconnect'};else if(url.includes('/api/taiwan?'))o=fixtures[url.split('group=')[1].split('&')[0]];else if(url.includes('/api/series?id=')){let id=url.split('id=')[1].split('&')[0],x=buildDemo()[id];o=x?{...x,state:'live',source:'SYNTHETIC TEST / 合成資料',fetched:new Date().toISOString()}:{state:'failed',error:'synthetic missing'}}else o={state:'failed',error:'synthetic missing'};return {ok:true,json:async()=>o}};\n'''
  page.set_content(head+'<script>'+prefix+js,wait_until='load');page.wait_for_function('!busy && !twBusy && !lkBusy',timeout=90000);assert page.locator('#linkage').is_visible();assert page.locator('#countryHeading').inner_text()=='美國 × 台灣總體經濟分析';assert page.locator('aside nav a[href="#linkage"]').is_visible();assert page.locator('#lkPairs button').count()==9
  assert page.evaluate('lkResult.status==="ready"'),(country,page.evaluate('lkResult.evidence'),page.locator('#lkStatus').inner_text());assert page.locator('#lkChart svg').count()==1
  for pair in ['cons','invest','trade','tech','orders','production','prices','rates','gdp']:
   page.locator(f'[data-lkp="{pair}"]').click(); assert page.evaluate('lkResult.pair.id')==pair
   if pair=='orders':assert page.locator('#lkScale').input_value()=='z'
  page.locator('#lkYears').select_option('20'); assert page.evaluate('lkResult.years===20');page.locator('#lkScale').select_option('raw');assert page.evaluate('lkResult.status==="ready"')
  # label synthetic screenshot clearly
  page.evaluate("document.getElementById('lkStatus').textContent='合成測試｜僅展示功能，非真實經濟數據';document.getElementById('status').textContent='合成測試資料，非線上更新';document.getElementById('countryStatus').textContent='合成資料預覽';document.getElementById('lkExport').disabled=true;document.body.classList.add('no-motion');window.scrollTo(0,0)")
  if country=='US':
   page.screenshot(path='/mnt/data/Macro_Research_v14_regression_preview.png',full_page=False)
   page.locator('#lkChart').scroll_into_view_if_needed();page.screenshot(path='/mnt/data/Macro_Research_v14_regression_charts_preview.png',full_page=False)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+2')
  page.evaluate("testLocation.hash='#overview';openPage()");assert page.locator('#lkQuick').is_visible();assert not page.locator('#linkage').is_visible();assert page.locator('#countryHeading').inner_text()==('美國' if country=='US' else '台灣')+'總體經濟分析'
  page.evaluate("testLocation.hash='#scenario';openPage()");assert page.locator('#scenario').is_visible()
  page.evaluate("testLocation.hash='#linkage';openPage();failLink=true");page.locator('#lkRefresh').click();page.wait_for_function('!lkBusy');assert page.evaluate('lkResult.status==="unknown"');assert page.locator('#lkExport').is_disabled();assert page.locator('#lkChart svg').count()==0;assert page.evaluate('Object.values(lkStates).some(s=>s==="fallback_cache")')
  assert not errors,errors;page.close()
 b.close()
print('PASS V12 browser: both country routes, independent dual update, 9 pairs, scales, ranges, mobile, existing page routing, disconnect/cache protection.')
