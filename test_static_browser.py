"""Intercepted static HTTP subpath, synthetic fixtures only. No external HTTP requests."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import http.server, threading, tempfile, datetime as dt, json, math, re, functools
import publish_web as pw
now=dt.datetime.now(dt.timezone.utc); date=now.date(); fetched=now.isoformat()

def rows(freq,id):
    values=[]
    for y in range(date.year-12,date.year+1):
        for m in range(1,13):
            if freq=='Q' and m not in [1,4,7,10]:continue
            d=dt.date(y,m,1)
            if d>=date.replace(day=1):continue
            n=len(values);v=100+n*.8+math.sin(n/3)*4
            if id in ('TW_SCORE',):v=28+round(math.sin(n/4)*5)
            if id in ('TW_PMI','TW_NMI','TW_ORDER'):v=52+math.sin(n/4)*3
            if id in ('TW_GDP','TW_CONS','TW_INV','TW_CPI','TW_UNEMP','TW_RATE','UNRATE'):v=3+math.sin(n/4)
            values.append([d.isoformat(),v])
    if freq in ('D','W'):
        values=[[(date-dt.timedelta(days=i)).isoformat(),100+(500-i)*.1+math.sin(i/7)] for i in range(500,0,-(7 if freq=='W' else 1))]
    return values
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);site=root/'macro-research';pw.build(site,False)
    html=(site/'research.html').read_text();defs=dict(re.findall(r"\['([A-Z0-9]+)','[^']*','([QMWD])'",html));
    health=json.loads((site/'data/health.json').read_text());health.update(generated=fetched,counts={'live':67,'failed':0,'fallback_cache':0},approved_fred=['GDPC1'],approved_twse=[]);health['qa_summary']['generated']=fetched;health['model_validation_summary']['generated']=fetched;health['research_report_summary']['generated']=fetched
    # Synthetic summary solely for presentation regression, not empirical evidence.
    for region in ('US','TW'):
        health['model_validation_summary']['regions'][region]['optimization']={'status':'WARN','date':'2020-01-31','states':{'regime':'SLOWDOWN','momentum':'DETERIORATING','risk':'ELEVATED','shock':'NO_OBSERVED_ALERT'},'promotion_gate':{'status':'BLOCKED','eligible':False},'horizons':{'3m':{'candidate':{'n':10,'coverage':.8,'all_sample_recall':.6,'balanced_accuracy_penalized':.7},'baseline':{'balanced_accuracy_penalized':.6},'prospective':{'status':'BLOCKED'}}}}
        health['model_validation_summary']['regions'][region]['live_research']={'date':date.isoformat(),'direction':'POSITIVE','phase':'SLOWDOWN','consistency':'DISAGREEMENT','momentum':'DETERIORATING','risk':{'3m':'ELEVATED'},'evidence_qa':{'status':'PASS'}}
    health['archive_receipt']={'status':'NOT_ENABLED'}
    pw.save(site/'data/health.json',health)
    for f in (site/'data/us').glob('*.json'):
        id=f.stem;pw.save(f,{'state':'live','rows':rows(defs.get(id,'D'),id),'source':'SYNTHETIC TEST / 合成資料','fetched':fetched})
    for g,(_,_,_,ids) in pw.rel.TW_SOURCES.items():pw.save(site/'data/tw'/f'{g}.json',{'state':'live','series':{id:rows('Q' if g in ('gdp','exp') else 'M',id) for id in ids},'source':'SYNTHETIC TEST / 合成資料','fetched':fetched})
    fixtures={str(f.relative_to(site)):json.loads(f.read_text()) for f in (site/'data').rglob('*.json')}
    head,script=html.split('<script>',1);head=head.replace('<head>','<head><base href="https://macro.test/macro-research/">',1);script=script.replace('location.','testLocation.')
    with sync_playwright() as p:
      b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
      for c in ('US','TW'):
        ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(15000)
        prefix='const testLocation={protocol:"https:",hostname:"macro.test",search:"?country='+c+'",hash:"#overview"};const fixtures='+json.dumps(fixtures,ensure_ascii=False)+';let offlineMode=false;let requests=[];window.fetch=async function(url){let p=new URL(url,document.baseURI).pathname;requests.push(p);let x=fixtures[p.replace("/macro-research/","")];return {ok:!!x,status:x?200:404,json:async()=>x,headers:new Headers(offlineMode?{"X-Macro-Offline":"1"}:{})}};'
        page.set_content(head+'<script>'+prefix+script,wait_until='load');page.wait_for_function('!busy&&!twBusy&&!rxOtherBusy&&rxOtherAttempted',timeout=45000)
        assert page.evaluate('isWeb&&!isLocal'),errors
        assert page.locator('#webQA').is_visible()
        assert page.locator('#webResearchReport').is_visible()
        assert page.locator('#webResearchLink').is_visible()
        assert page.locator('#webResearchLink').get_attribute('href')=='research_report.html'
        assert 'BLOCKED' in page.locator('#webResearchStatus').inner_text()
        page.locator('#webQASummary').click();assert 'QA-01' in page.locator('#webQAItems').inner_text();assert 'QA-07' in page.locator('#webQAItems').inner_text();assert 'V15.3d' in page.locator('#webQAItems').inner_text();assert '候選覆蓋率' in page.locator('#webQAItems').inner_text();assert '固定規則診斷' in page.locator('#webQAItems').inner_text();assert '景氣狀態：放緩' in page.locator('#webQAItems').inner_text();assert '正式模型升級：BLOCKED' in page.locator('#webQAItems').inner_text();assert '長期封存：NOT_ENABLED' in page.locator('#webQAItems').inner_text();assert '方向 POSITIVE' in page.locator('#webQAItems').inner_text();assert page.locator('#webQAItems a[href="data/prediction_ledger.json"]').is_visible();assert '3m｜探索樣本 10' in page.locator('#webQAItems').inner_text();assert page.locator('#webQAItems a[href="data/model_validation.json"]').is_visible();page.locator('#webQASummary').click()
        # Explicitly prove stale history can be read but not used by today's rules.
        if c=='US':
            assert page.evaluate('''(()=>{let old=data.ICSA, diag=diagnostics.ICSA, a=webHealth.us_series_audit.ICSA, gate=webHealth.qa_eligibility.ICSA;let d=defs.find(x=>x.id==='ICSA'), date=new Date(Date.now()-28*86400000).toISOString().slice(0,10);let r={rows:[[date,200000],[new Date(Date.parse(date)+7*86400000).toISOString().slice(0,10),201000]],fetched:now(),source:'fixture'};let last=r.rows.at(-1)[0];webHealth.us_series_audit.ICSA={last,policy:'fixture',recent_observation:false};webHealth.qa_eligibility.ICSA={last,count:2,collection_state:'live',historical_data_eligible:true,current_data_eligible:false};acceptUS(d,{...r,state:'live'});let ok=historyOnlyClaims('ICSA')&&!current('ICSA')&&!fresh.has('ICSA');webHealth.offline=true;ok=ok&&!historyOnlyClaims('ICSA');webHealth.offline=false;data.ICSA=old;diagnostics.ICSA=diag;webHealth.us_series_audit.ICSA=a;webHealth.qa_eligibility.ICSA=gate;if(['live','recent_cache'].includes(diag.state))fresh.add('ICSA');return ok})()''')
        assert page.locator('#webQuality').is_visible()
        page.locator('#webQualitySummary').click();assert page.locator('#webQualityItems').is_visible()
        assert '歷史覆蓋不足' in page.locator('#webQualityItems').inner_text()
        page.locator('#webQualitySummary').click()
        assert page.evaluate("JSON.stringify(transforms([['2024-01-01',100],['2025-01-01',110],['2025-02-01',120]],'M','yoy').map(r=>r[0]))===JSON.stringify(['2025-01-01'])")
        assert page.evaluate("transforms([['2025-01-01',100],['2025-03-01',120]],'M','mom').length===0")

        assert page.evaluate("rxRead('GDPC1').valid&&rxRead('TW_GDP').valid"),page.locator('#rxStatus').inner_text()
        assert page.locator('#mobileDock').is_visible();assert not page.locator('aside nav').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),page.evaluate('[document.documentElement.scrollWidth,innerWidth]')
        assert page.evaluate("document.querySelector('#btMode option[value=vintage]').disabled")
        page.evaluate("document.getElementById('webStatus').textContent='合成測試資料｜非真實經濟狀況';document.getElementById('status').textContent='合成測試資料｜僅供畫面驗證'")
        
        if c=='TW':
            assert page.evaluate("twDefs.length===27 && twDefs.every(d=>twValid(d))"),page.locator('#countryStatus').inner_text()
            assert page.evaluate("mcRead('TW_PROD_DIRECT').valid && !mcRead('TW_PROD_DIRECT').manual && mcRead('TW_WORKAGE_DIRECT').valid && mcRead('TW_GOV_DIRECT').valid")
            assert page.evaluate("requests.some(r=>r.endsWith('/data/tw/population.json')) && requests.some(r=>r.endsWith('/data/tw/productivity.json')) && requests.some(r=>r.endsWith('/data/tw/hours.json'))")
            page.evaluate("testLocation.hash='#multiCycle';openPage();window.dispatchEvent(new Event('hashchange'));mcSelected=2;mcRender()")
            assert page.locator('#multiCycle').is_visible()
            assert '老年人口占比' in page.locator('#mcDetail').inner_text()
            # no persistent screenshot in regression tests
            page.evaluate("testLocation.hash='#overview';openPage();window.dispatchEvent(new Event('hashchange'))")
        page.locator('#mobileMore').click();assert page.locator('#mobileMenu').is_visible();assert page.locator('#webMenuLinks a[href="#multiCycle"]').is_visible();page.locator('#webMenuClose').click();assert not page.locator('#mobileMenu').is_visible()
        page.evaluate("testLocation.hash='#linkage';openPage();window.dispatchEvent(new Event('hashchange'))");assert page.locator('#linkage').is_visible();page.wait_for_function('!lkBusy&&lkAttempted',timeout=45000)
        page.locator('.web-chart-open:visible').first.click();assert page.locator('#webChartDialog').is_visible();page.locator('#webChartClose').click()
        page.evaluate("testLocation.hash='#market';openPage();window.dispatchEvent(new Event('hashchange'))")
        page.wait_for_function('!mkBusy&&mkAttempted',timeout=45000)
        assert page.locator('#market').is_visible()
        page.evaluate("""(()=>{let rows=Array.from({length:101},(_,i)=>[new Date(Date.now()-(101-i)*86400000).toISOString().slice(0,10),100+i]);mkManual.ETF_0050={rows};mkManual.ETF_0052={rows:rows.map(([d,v])=>[d,300-v])};$('mkCompareConfirm').checked=true;mkCompareRender()})()""")
        assert '共同期間' in page.locator('#mkCompareResult').inner_text(),page.locator('#mkCompareResult').inner_text()
        assert page.locator('#mkCompareResult svg').is_visible()
        page.evaluate("$('mkCompareConfirm').checked=false;mkCompareRender()")
        assert '請確認' in page.locator('#mkCompareResult').inner_text()
        page.evaluate("testLocation.hash='#overview';openPage();offlineMode=true;country==='TW'?refreshTW():refresh()");page.wait_for_function('!busy&&!twBusy&&!rxOtherBusy',timeout=45000)
        assert not page.evaluate("rxRead('TW_GDP').valid"), 'offline marked current'
        assert page.locator('#webOffline').is_visible(),page.locator('#rxStatus').inner_text()
        assert not page.locator('#webResearchLink').is_visible()
        assert '離線' in page.locator('#webStatus').inner_text()
        assert not errors,errors
        assert page.evaluate("requests.every(r=>r.startsWith('/macro-research/data/'))")
        ctx.close()
      rp=b.new_page(viewport={'width':390,'height':844});rp.set_content((site/'research_report.html').read_text());assert '證據式總體經濟研究報告' in rp.locator('h1').inner_text();assert 'BLOCKED' in rp.locator('body').inner_text();assert rp.locator('a[href="verification_bundle.zip"][download]').count()==1;assert rp.locator('a[href="research_evidence.csv"][download]').count()==1;assert rp.locator('#linkage').count()==1;assert rp.evaluate('document.documentElement.scrollWidth<=innerWidth+2');rp.close()
      ap=b.new_page(viewport={'width':390,'height':844});ap.set_content((site/'release_acceptance.html').read_text());assert '版本驗收中心' in ap.locator('h1').inner_text();assert 'BLOCKED' in ap.locator('body').inner_text();assert ap.locator('a[href="verification_bundle.zip"][download]').count()==1;assert ap.evaluate('document.documentElement.scrollWidth<=innerWidth+2');ap.close()
      b.close()
print('PASS simulated static US/TW subpath, mobile menu and chart zoom, disabled ALFRED, offline response handling and no live classification. Real service worker navigation requires deployed HTTPS test.')
