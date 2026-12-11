"""RC release gates and deterministic standalone dashboard. Not a model promotion gate."""
import argparse,html,json,re
from pathlib import Path
from prediction_archive import encoded,read
import model_identity as mi

PATCH='16.2'
SUPPORTED=('16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2')

def build(h,q,m,l,rr,receipt,market):
    checks=[]
    def add(id,status,detail):checks.append({'id':id,'status':status,'detail':detail})
    patch=h.get('patch');same=patch in SUPPORTED and all(x.get('patch')==patch and x.get('generated')==h.get('generated') for x in (q,m,l,rr,receipt))
    add('snapshot','PASS' if same else 'FAIL','同一次發布的資料、模型、報告及封存確認')
    add('publisher_qa','FAIL' if q['counts']['FAIL'] else 'PASS','發布端無 FAIL；不代表全部 QA 完成')
    add('report',rr['status'],'新版證據式報告及條件驗證')
    ident=m.get('model_identity');add('model_identity','PASS' if mi.valid(ident) and l.get('model_identity')==ident else 'FAIL','核心可執行模型及輸入資格識別，與 UI 雜湊分離')
    c=m.get('consolidation',{});add('model_protection','PASS' if c.get('production_model')=='K2' and c.get('promotion_gate')=='BLOCKED' else 'FAIL','K2 正式模型維持，研究候選禁止自動升級')
    w=receipt.get('workflow') or {};run=receipt.get('run');final=receipt.get('finalized') is True and isinstance(run,str) and run==f"{w.get('run_id')}-{w.get('run_attempt')}" and bool(re.fullmatch(r'.+/.+/.github/workflows/publish\.yml@refs/heads/main',w.get('ref') or '')) and bool(re.fullmatch('[0-9a-f]{40}',w.get('sha') or ''))
    add('workflow','PASS' if final else 'BLOCKED','必須由 main 的 .github/workflows/publish.yml 完成最終封裝；僅網站更新不足')
    expected=h.get('archive_configured') is True
    status=receipt.get('status');integrity=receipt.get('integrity') or {}
    archived=final and expected and status=='VERIFIED_REMOTE_COMMIT' and integrity.get('status')=='PASS' and integrity.get('run')==run and bool(re.fullmatch('[0-9a-f]{40}',receipt.get('commit') or ''))
    add('archive','PASS' if archived else 'BLOCKED','遠端封存確認（由發布端回報，非第三方簽章）；未啟用、未執行或失敗均未驗收')
    bad=[k for k,v in q['series'].items() if v.get('historical_data_eligible') and not v.get('current_data_eligible')]
    missing=h.get('collection_summary',{}).get('failed_configured',0)
    add('source_freshness','WARN' if bad or missing or h['counts'].get('fallback_cache',0) else 'PASS','不合格即時資料：'+(', '.join(bad) or '無')+f'；啟用但缺失來源 {missing}')
    add('market_arithmetic',market['status'],'已發布市場資料區間變化獨立公式交叉比對；ETF 含息報酬尚未驗證')
    add('independent_labels','NOT_TESTED','NBER、動能及衝擊獨立標籤未完成實證')
    add('prospective','BLOCKED','尚無成熟且獨立驗證的前瞻樣本')
    add('full_site','NOT_TESTED','真實 HTTPS / 排程 / PWA / 全站原有文字需外部驗收')
    add('etf_total_return','NOT_TESTED','未取得已授權且獨立核實的 ETF 含息報酬資料')
    add('causal_validity','NOT_TESTED','經濟因果、情境預測及跨國傳導仍為研究假設')
    if patch in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        d=next((c for c in q['checks'] if c['id']=='QA-05.4'),{})
        v=next((c for c in q['checks'] if c['id']=='QA-06.3'),{})
        add('investment_decision',d.get('status','BLOCKED'),'統一配置規則與資料追溯；未驗證投資報酬')
        if patch not in ('16.1h','16.2'):add('taiex_valuation',v.get('status','WARN'),'月資料估值；缺資料不調整配置')
        else:add('taiex_daily',next((c['status'] for c in q['checks'] if c['id']=='QA-06.4'),'WARN'),'每日收盤行情，僅供展示')
    if patch in ('16.1c','16.1e','16.1f','16.1g'):
        rv=next((c for c in q['checks'] if c['id']=='QA-06.5'),{})
        add('taiex_river',rv.get('status','WARN'),'河流圖數值驗證；短期固定倍率不代表長期估值有效')
    if patch=='16.2':add('cycle_empirical','NOT_TESTED','四週期歷史重播及收縮代理比較，不具備獨立四階段標籤')
    critical={'snapshot','publisher_qa','report','model_identity','model_protection','workflow','market_arithmetic'}
    if patch in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):critical.add('investment_decision')
    tech='FAIL' if any(x['status']=='FAIL' for x in checks) else 'BLOCKED' if any(x['status']!='PASS' for x in checks if x['id'] in critical) else 'PASS'
    return {'schema_version':1,'patch':patch,'generated':h['generated'],'software_gate':tech,'release_gate':'FAIL' if tech=='FAIL' else 'REVIEW_REQUIRED' if tech=='PASS' and archived else 'BLOCKED','economic_certification':'BLOCKED','production_model':'K2','promotion_gate':'BLOCKED','checks':checks,'archive_status':status,'workflow_finalized':final,'market':market,'model_identity':ident,'scope':'RC engineering gate only; no automatic stable release or economic certification; archive and data rights require operator review'}

def _render_original(r):
    e=lambda x:html.escape(str(x),quote=True)
    rows=''.join(f'<tr><th scope="row">{e(x["id"])}</th><td class="{e(x["status"])}">{e(x["status"])}</td><td>{e(x["detail"])}</td></tr>' for x in r['checks'])
    return '<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Macro Research · Release Acceptance</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#172b40;background:#f5f7fa;margin:0}main{max-width:960px;margin:auto;padding:20px}a{color:#135ea1}h1{font-size:28px}section{background:white;border:1px solid #dce3eb;border-radius:12px;padding:16px;margin:16px 0}table{width:100%;border-collapse:collapse;overflow-wrap:anywhere}th,td{text-align:left;padding:10px 6px;border-bottom:1px solid #dce3eb;vertical-align:top}td.PASS{color:#17663a}td.FAIL{color:#b32626}td.BLOCKED,td.WARN{color:#8a5200}@media(max-width:550px){main{padding:10px}th,td{font-size:13px;padding:6px 3px}}</style><main><nav><a href="index.html">返回首頁</a> · <a href="research_report.html">研究報告</a> · <a href="verification_bundle.zip" download>完整驗收 ZIP</a></nav><h1>'+('V16.0 RC1' if r['patch']=='16.0-rc1' else 'V'+e(r['patch']))+'｜版本驗收中心</h1><p>發布 '+e(r['generated'])+' · 此頁為發布時快照，非即時外部驗證。</p><section><h2>工程驗收：'+e(r['software_gate'])+'</h2><p>正式發布：'+e(r['release_gate'])+' ｜ 經濟模型認證：BLOCKED ｜ 正式模型 K2</p><p>研究模型尚未取得獨立前瞻驗證，不允許自動升級。</p></section><section><h2>驗收明細</h2><table><thead><tr><th>項目</th><th>狀態</th><th>說明</th></tr></thead><tbody>'+rows+'</tbody></table></section><p><a href="data/release_acceptance.json">結構化驗收結果</a> · <a href="data/archive_receipt.json">封存確認</a></p></main></html>'


def render(r):
    raw=_render_original(r)
    if r.get('patch') in ('16.1e','16.1f','16.1g','16.1h','16.2'):
        from workspace_ui import theme_static
        return theme_static(raw)
    return raw

def publish(site):
    site=Path(site);d=site/'data';args=[read(d/(n+'.json')) for n in ('health','qa','model_validation','prediction_ledger','research_report_qa','archive_receipt','market_verification')];r=build(*args)
    (d/'release_acceptance.json').write_bytes(encoded(r));(site/'release_acceptance.html').write_text(render(r),encoding='utf-8');return r

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,default=Path('_site'));a=p.parse_args();r=publish(a.site);print(r['software_gate'],r['release_gate']);raise SystemExit(1 if r['software_gate']=='FAIL' else 0)
