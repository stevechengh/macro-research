"""Optional Chromium UI regression; static fixture replay with intercepted fetch.
Run: python test_workspace_browser.py --site _site
No real HTTPS/PWA certification is implied by this test.
"""
import argparse,json,re
from pathlib import Path
from playwright.sync_api import sync_playwright

def run(site,preview=None):
    site=Path(site);raw=(site/'index.html').read_text(encoding='utf-8');fixtures={str(f.relative_to(site)).replace('\\','/'):f.read_text(encoding='utf-8') for f in (site/'data').rglob('*.json')}
    fixtures.update({n:(site/n).read_text(encoding='utf-8') for n in ('research_report.html','release_acceptance.html')})
    # This environment blocks direct page navigation; substitute URL and response fixtures only.
    raw=re.sub(r'(<script[^>]*>)(.*?)(</script>)',lambda m:m[0] if 'application/json' in m[1] else m[1]+m[2].replace('location.','testLocation.')+m[3],raw,flags=re.S)
    def content(country):
        prefix='<script>const testLocation={protocol:"https:",hostname:"macro.test",origin:"https://macro.test",href:"https://macro.test/site/",search:"?country='+country+'",hash:"#home"};const fixtures='+json.dumps(fixtures,ensure_ascii=False).replace('</','<\\/')+''';let offlineMode=false;let requests=[];window.fetch=async function(url){let k=new URL(url,'https://macro.test/site/').pathname.replace('/site/','');requests.push(k);let v=fixtures[k];return {ok:v!==undefined,status:v!==undefined?200:404,json:async()=>JSON.parse(v),text:async()=>v,headers:new Headers(offlineMode?{'X-Macro-Offline':'1'}:{})}};</script>'''
        return raw.replace('<head>','<head><base href="https://macro.test/site/">'+prefix,1)
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
        for country,width,height in [('US',1440,1000),('TW',390,844)]:
            ctx=b.new_context(viewport={'width':width,'height':height},is_mobile=width<800,has_touch=width<800);page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(8000)
            page.set_content(content(country),wait_until='load');page.wait_for_function("document.querySelector('#mr-home-host').shadowRoot.getElementById('snapshot-status').textContent.includes('快照已確認')")
            assert page.locator('iframe').count()==0
            assert page.locator('#mr-home-host .cycle-card').count()==2
            assert page.locator('#mr-home-host .cycle-card .cycle-svg').count()==2
            assert page.locator('#mr-home-host .cycle-card .live').first.is_visible()
            page.locator('#mr-home-host .cycle-card summary').first.click();assert page.locator('#mr-home-host .cycle-definition').first.is_visible();page.locator('#mr-home-host .cycle-card summary').first.click()
            assert page.evaluate("typeof country==='undefined'"), 'legacy research should not start on home'
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),page.evaluate('[document.documentElement.scrollWidth,innerWidth]')
            # Real controls, with the historical valuation available in the fixture or empty guarded state.
            original=page.locator('#river-message').inner_text();page.locator('#river-freq').select_option('WEEK');assert page.locator('#river-message').inner_text();page.locator('#river-freq').select_option('MONTH');assert page.locator('#river-message').inner_text()==original
            page.locator('#river-mode').select_option('percentile');assert page.locator('#river-message').inner_text();page.locator('#river-mode').select_option('fixed')
            if '3 筆實際觀測' in original:assert page.locator('#river-plot polygon').count()>=10
            # Local data stays in the browser; user-selected CSV must not modify the published allocation.
            page.locator('summary').filter(has_text='本機匯入已獲准使用的估值 CSV').click()
            page.locator('#river-local-permission').check()
            page.locator('#river-local-month').set_input_files({'name':'local.csv','mimeType':'text/csv','buffer':b'date,close,pe\n2024-10-31,20000,20\n2024-11-30,21000,21\n2024-12-31,22000,22\n'})
            page.locator('#river-local-load').click();page.wait_for_function("document.querySelector('#mr-home-host').shadowRoot.getElementById('river-local-status').textContent.includes('匯入成功')")
            assert page.locator('#river-plot polygon').count()==10
            assert '本機估值 CSV' in page.locator('#river-source-label').inner_text()
            page.locator('#river-local-reset').click();assert page.locator('#river-message').inner_text()==original
            if preview and country=='US':
                page.evaluate("document.querySelector('#mr-home-host').shadowRoot.querySelector('.section-heading .market-line').textContent='歷史發布資料重播 · 非即時行情'")
                page.locator('#mr-home-host .kpis').screenshot(path=str(preview),animations='disabled')
            page.locator('[data-mr-route=report]').click();page.locator('#mr-static-host h1').wait_for(state='visible');assert '證據式總體經濟研究報告' in page.locator('#mr-static-host h1').inner_text()
            assert page.locator('[data-mr-route=report]').get_attribute('aria-current')=='page'
            page.locator('[data-mr-route=qa]').click();page.wait_for_function("document.querySelector('#mr-static-host').shadowRoot.querySelector('h1')?.textContent.includes('版本驗收中心')")
            # Same document research route; country-specific engine initialized only once.
            page.locator('[data-mr-route='+country.lower()+']').click();page.wait_for_function("document.body.dataset.mrView==='research'&&typeof country!=='undefined'");assert page.evaluate('country')==country
            assert page.locator('#countryHeading').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),page.evaluate('[document.documentElement.scrollWidth,innerWidth]')
            page.locator('[data-mr-route=home]').click();assert page.locator('#mr-home-host').is_visible();assert page.locator('#river-message').inner_text()==original
            page.locator('[data-mr-route='+country.lower()+']').click();assert page.evaluate('country')==country
            page.locator('[data-mr-route=home]').click();page.evaluate("offlineMode=true;window.dispatchEvent(new Event('offline'))");assert not page.locator('#mr-home-host .top.live').is_visible();assert '離線' in page.locator('#snapshot-status').inner_text()
            assert not page.locator('#mr-home-host .cycle-card .live').first.is_visible()
            assert not errors,errors
            print('PASS',country,width,'home, river controls, static report/QA, same-document research, offline guard');ctx.close()
        b.close()
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--site',required=True,type=Path);a.add_argument('--preview',type=Path);x=a.parse_args();run(x.site,x.preview)
