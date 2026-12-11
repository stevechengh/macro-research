"""V15.4b deterministic research presentation; conditional interpretation, no fitting or causal claims."""
import hashlib, json, math
import economic_interpretation as ei
import report_exports as ex
from pathlib import Path
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse
from prediction_archive import target

POLICY='V15.4b-evidence-interpretation-01'
NAMES={'GDPC1':'實質 GDP','PCECC96':'實質個人消費','GPDIC1':'實質私人投資','PAYEMS':'非農就業','RRSFS':'實質零售銷售','UNRATE':'失業率','ICSA':'初領失業救濟金','DGORDER':'名目耐久財新訂單','PRFIC1':'實質住宅投資','T10Y2Y':'10年－2年殖利率差','TW_COIN':'同時指標','TW_LEAD':'領先指標','TW_IP':'工業生產','TW_EXPORT':'新台幣名目出口','TW_GDP':'實質 GDP','TW_CONS':'實質民間消費','TW_PMI':'製造業 PMI','TW_UNEMP':'失業率','TW_HOURS_DIRECT':'台灣工時','TW_PROD_DIRECT':'台灣勞動生產力'}
STATE={'EXPANSION':'擴張','SLOWDOWN':'放緩','CONTRACTION':'收縮','RECOVERY':'復甦','TRANSITION':'轉折／混合','IMPROVING':'改善','DETERIORATING':'惡化','MIXED':'混合／不作二元判定','LOW':'低風險訊號','HIGH':'高風險訊號','ELEVATED':'較高風險訊號','INSUFFICIENT_DATA':'資料不足','NO_OBSERVED_ALERT':'已觀測規則未觸發','SINGLE_DOMAIN_ALERT':'單領域警示','MULTI_DOMAIN_STRESS':'多領域警示','CONFIRMED':'規則確認收縮','NOT_CONFIRMED':'規則未確認收縮','UNKNOWN':'未知'}
GROUP={'regime':'景氣方向與階段','momentum':'景氣動能','shock':'衝擊規則','confirmation':'TD01 收縮確認'}
RULE={'direction':'目前變動率的正負','change':'本期值減比較期值的正負','acceleration':'本期變動率減比較期變動率的正負','rise_03':'差值 ≥ 0.3 個百分點','rise_02':'差值 ≥ 0.2 個百分點','ratio_115':'本期／比較期 ≥ 1.15','fall':'本期值低於比較期','negative':'本期值 < 0','pmi':'PMI < 50','shock_gdp':'季增率 ≤ -2%','shock_labor':'失業率差值 ≥ 1 個百分點','shock_claims':'本期／比較期 ≥ 1.5','shock_retail':'月增率 ≤ -5%','shock_coin':'本期／比較期 ≤ 0.95','shock_ip':'年增率 ≤ -10%','shock_export':'年增率 ≤ -15%'}
OLD_RULE={'UNRATE':'rise_03','ICSA':'ratio_115','DGORDER':'fall','RRSFS':'fall','T10Y2Y':'negative','PRFIC1':'negative','TW_LEAD':'fall','TW_PMI':'pmi','TW_EXPORT':'fall','TW_IP':'fall','TW_UNEMP':'rise_02'}
LIMITS=['正式模型維持 K2；以下皆為研究候選，未獲准替換。','歷史績效使用已檢視的修訂資料，不是獨立即時前瞻驗證。','風險分數是規則訊號彙整，不是收縮機率；LOW 不代表零風險。','四階段、動能及衝擊缺少獨立實證；未觸發不代表沒有衝擊。','資料觀測期、發布及擷取時間不同；本報告只描述所標示的發布快照。','可能傳導與情境僅供條件式研究；不提供已證明因果、情境機率或投資建議。','資料引用檢查不代表獨立驗證官方來源真實性。']

def finite(x): return type(x) in (int,float) and math.isfinite(x)
def sha(b): return hashlib.sha256(b).hexdigest()
def path_for(id,health):
    return next((k for k,v in health.get('sources',{}).items() if k=='us/'+id+'.json' or id in v.get('series_ids',[])),None)
def unit_mode(e):
    id=e['id']; mode=e.get('mode'); compare=e.get('comparison_periods')
    if mode in ('default','catalog_default'):
        mode='yoy' if id in ('TW_IP','TW_EXPORT','DGORDER','RRSFS') else 'level'
    if compare=='3m change vs preceding 3m change': return '兩段三個月指數變化','指數點','指數點'
    if id in ('TW_GDP','TW_CONS'):return '官方年增率','%','百分點'
    if mode in ('mom','qoq','yoy'):return {'mom':'月增率','qoq':'季增率（未年化）','yoy':'年增率'}[mode],'%','百分點'
    if id in ('UNRATE','TW_UNEMP'):return '失業率','%','百分點'
    if id=='T10Y2Y':return '殖利率差','百分點','百分點'
    if id=='ICSA':return '週資料四週平均（模型口徑）','人','人'
    if id in ('TW_LEAD','TW_COIN','TW_PMI'):return '指數水準','指數點','指數點'
    return '原模型口徑','未確認','未確認'
def classify(role,e):
    s=e.get('signal'); adverse=role.startswith('risk:') or role=='shock'
    if s is None:return 'UNKNOWN'
    if adverse:return {1:'ADVERSE',0:'NOT_TRIGGERED'}.get(s,'INVALID')
    return {1:'POSITIVE',-1:'NEGATIVE',0:'NEUTRAL'}.get(s,'INVALID')
def source_meta(id,health,qa):
    p=path_for(id,health); h=health.get('sources',{}).get(p,{}); q=qa.get('series',{}).get(id,{})
    return {'path':p,'sha256':qa.get('payload_sha256',{}).get(p),'source':h.get('source',''),'url':h.get('url',''),'fetched':h.get('fetched',''),'collection_state':q.get('collection_state'),'quality_status':q.get('quality_status'),'current_eligible':q.get('current_data_eligible') is True,'latest_period':q.get('last'),'reason_code':h.get('reason_code','')}
def evidence(role,version,e,health,qa,key):
    mode,unit,du=unit_mode(e); rule=e.get('rule') or (OLD_RULE.get(e['id']) if version=='V15.3b' else None)
    return {'key':key,'id':e['id'],'name':NAMES.get(e['id'],e['id']),'classification':classify(role,e),'date':e.get('date'),'value':e.get('value'),'previous':e.get('previous'),'delta':e.get('delta'),'signal':e.get('signal'),'mode':mode,'unit':unit,'delta_unit':du,'comparison_periods':e.get('comparison_periods'),'frequency':e.get('frequency') or ('Q' if e['id'] in ('GDPC1','PCECC96','GPDIC1','PRFIC1','TW_GDP','TW_CONS') else 'D' if e['id']=='T10Y2Y' else 'W' if e['id']=='ICSA' else 'M'),'rule':rule,'rule_text':RULE.get(rule,'未提供可核對規則'),'operands':e.get('operands'),'source':source_meta(e['id'],health,qa)}
def buckets(items):return {k:[x['key'] for x in items if x['classification'] in v] for k,v in {'support':('POSITIVE','ADVERSE'),'counter':('NEGATIVE','NOT_TRIGGERED'),'neutral':('NEUTRAL',),'missing':('UNKNOWN',)}.items()}
def metrics(h,version):
    g=h.get('regression',{}); selected=g.get('old' if version=='V15.3b' else 'new',{}); base=g.get('baseline',{})
    keys=('n','positives','negatives','coverage','recall','precision','balanced_accuracy_penalized','fp')
    return {'selected':{k:selected.get(k) for k in keys},'baseline':{k:base.get(k) for k in keys},'regression':g.get('status'),'scope':'配對歷史探索；不是獨立驗證'}
def build(health,qa,model):
    regions={}; con=model.get('consolidation',{}); generated=health['generated']
    for region in ('US','TW'):
        r=con.get('regions',{}).get(region,{}); groups=[]
        for entry in r.get('evidence_contract',[]):
            role=entry['role']; version=entry['model']; items=[]
            if role!='confirmation':
                items=[evidence(role,version,e,health,qa,f'{region}:{role}:{i+1}') for i,e in enumerate(entry.get('evidence',[]))]
            group={'role':role,'model':version,'state':entry.get('state'),'score':entry.get('score'),'as_of':entry.get('as_of'),'scope':entry.get('scope'),'items':items,**buckets(items)}
            if role=='regime':
                live=model.get(region,{}).get('live_research',{}).get('regime',{});group['direction']=live.get('direction');group['consistency']=live.get('consistency')
            if role=='confirmation':group['note']='僅報告 TD01 原始規則狀態；其自由文字數值未納入數值引用 QA。';group['confirmation_sources']=[source_meta(x,health,qa) for x in ('TW_LEAD','TW_COIN')]
            if role.startswith('risk:'):
                h=r.get('horizons',{}).get(role.split(':')[1],{}); group['role_status']=h.get('role_status');group['performance']=metrics(h,version);group['target_period']=target(entry['as_of'],region,role.split(':')[1]) if entry.get('as_of') else None;group['target_definition']='指定季度實質 GDP 負季增率（非 NBER 衰退）' if region=='US' else '指定月份 NDC 收縮狀態'
                t=h.get('turning_point',{}); v=t.get('candidate',{}); ev=h.get('event_level') or {}
                group['onset_research']={'model':'V15.3c','precision':v.get('precision'),'fp':v.get('fp'),'longest_false_alert_run':v.get('longest_false_alert_run'),'detected_events':ev.get('detected_events'),'eligible_events':ev.get('eligible_events'),'scope':'另項研究：既有 V15.3c 訊號的轉折驗證，非指定期收縮或獨立預測'}
            groups.append(group)
        missing=[{'id':id,'name':NAMES.get(id,id),'source':source_meta(id,health,qa)} for id,v in qa.get('series',{}).items() if id.startswith('TW_')==(region=='TW') and v.get('historical_data_eligible') and not v.get('current_data_eligible')]
        regions[region]={'groups':groups,'historical_only':missing,'limitations':LIMITS+(['美國目標為指定季度實質 GDP 負季增率，並非 NBER 官方衰退。'] if region=='US' else ['台灣 NDC 景氣循環標籤僅確認至 '+str(model.get('label_source',{}).get('TW_last_confirmed','未知'))+'；TD01 指標與認定依據部分重疊。'])}
    report={'schema_version':2,'policy':POLICY,'patch':health['patch'],'generated':generated,'production_model':con.get('production_model'),'promotion_gate':con.get('promotion_gate'),'archive_configured':health.get('archive_configured',False),'point_in_time_ready':False,'model_hashes':con.get('model_hashes',{}),'input_payload_sha256':model.get('input_payload_sha256',{}),'regions':regions}
    report['interpretation']=ei.build(report)
    return report

def fmt(v,unit=''):
    return '—' if v is None else (f'{v:,.0f}' if unit=='人' else f'{v:,.4f}')+(' '+unit if unit else '')
def pct(v):return '—' if v is None else f'{100*v:.1f}%'
CLASS={'POSITIVE':'正向','NEGATIVE':'負向','NEUTRAL':'中性','UNKNOWN':'未知／缺資料','ADVERSE':'警示觸發','NOT_TRIGGERED':'警示未觸發'}
def comparison_text(e):
    f=e['frequency']; n=e['comparison_periods']
    if f=='W':return '最近4週平均 vs 前4週平均'
    if f=='D':return '前20筆交易日觀測（45日內）'
    if n=='3m change vs preceding 3m change':return '兩段連續3個月'
    return '前1季' if f=='Q' else '前1個月' if n==1 else '前3個月'
def evidence_text(e):
    return '｜'.join((e['name']+' ('+e['id']+')',e['date'] or '無有效觀測期',e['mode'], '本期 '+fmt(e['value'],e['unit']), '比較期 '+fmt(e['previous'],e['unit']), '差值 '+fmt(e['delta'],e['delta_unit']), '比較間隔 '+comparison_text(e),e['rule_text'],CLASS.get(e['classification'],'不明訊號')))
def safe_url(s):return isinstance(s,str) and urlparse(s).scheme=='https' and bool(urlparse(s).netloc)
def _render_original(report, status):
    e=lambda x:escape(str(x),quote=True)
    out=['<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Macro Research｜證據式研究報告</title><style>body{font:16px/1.65 system-ui,sans-serif;background:#f5f7fa;color:#172536;margin:0}main{max-width:1000px;margin:auto;padding:24px}section,article{background:white;border:1px solid #dbe2ea;border-radius:10px;padding:20px;margin:14px 0}h1,h2,h3{line-height:1.3}h1{font-size:30px}h2{font-size:23px}h3{font-size:18px}small,.muted{color:#526174}a{color:#205a9e}li{margin:8px 0;overflow-wrap:anywhere}details{margin:10px 0}summary{cursor:pointer;font-weight:600}.pill{display:inline-block;border:1px solid #ccd6df;padding:2px 8px;border-radius:6px;font-size:13px}.adverse{color:#9f3030}.positive{color:#176248}nav a{margin-right:18px}code{overflow-wrap:anywhere}@media(max-width:600px){main{padding:12px}section,article{padding:12px}}@media print{body{background:white}article{break-inside:avoid}}</style></head><body><main>', '<nav><a href="index.html">返回總覽</a><a href="#US">美國</a><a href="#TW">台灣</a><a href="data/research_report.json">完整證據 JSON</a><a href="data/research_report_qa.json">報告 QA</a><a href="verification_bundle.zip" download>完整驗收 ZIP</a><a href="#linkage">美台關聯</a></nav>', '<h1>證據式總體經濟研究報告</h1>', '<p>發布快照：'+e(report['generated'])+'｜'+e(report['patch'])+'｜報告 QA：'+e(status)+'。此頁為固定發布快照，不代表瀏覽時最新資料。</p>']
    if status=='FAIL':return ''.join(out+['<p>證據驗證失敗，研究結論已隱藏。</p></main></body></html>'])
    out.append('<p><a href="research_report.md" download>匯出 Markdown</a>｜<a href="research_evidence.csv" download>匯出證據 CSV</a>｜使用瀏覽器列印可另存 PDF（請先展開所有細節）。</p>')
    for region,r in report['regions'].items():
        out.append('<section id="'+region+'"><h2>'+('美國' if region=='US' else '台灣')+'｜研究摘要</h2>')
        for g in r['groups']:
            if g['role'] in ('regime','momentum'):
                out.append('<p><strong>'+e(GROUP[g['role']])+'：</strong>'+e(STATE.get(g['state'],'未知'))+'；正向 '+str(len(g['support']))+'、負向 '+str(len(g['counter']))+'、中性 '+str(len(g['neutral']))+'、未知 '+str(len(g['missing']))+' 項。以上僅為候選規則判斷。</p>')
        for g in r['groups']:
            role=g['role']; name=GROUP.get(role,'指定期收縮風險 '+role.split(':')[-1].upper()); title=STATE.get(g['state'],'未知')
            if g.get('role_status')=='COMPARATOR_ONLY': name+='（僅比較）'
            out.append('<article><h3>'+e(name)+'</h3><p><span class="pill">'+e(g['model'])+'</span> <strong data-state="'+e(region+':'+role)+'">'+e(title)+'</strong>｜規則分數 '+e(fmt(g['score']))+'｜分析日 '+e(g['as_of'])+'</p>')
            if role=='regime':out.append('<p>景氣方向：'+e(g.get('direction') or '未知')+'；訊號一致性：'+e(g.get('consistency') or '未知')+'。</p>')
            if role.startswith('risk:'):out.append('<p>驗證目標：'+e(g['target_period'] or '未知')+'｜'+e(g['target_definition'])+'。</p>')
            if role.startswith('risk:') or role=='shock':out.append('<p>觸發與未觸發僅指本規則；未知訊號不等於未觸發。</p>')
            for k,label in [('support','正向／支持假設'),('counter','反向／未觸發'),('neutral','中性'),('missing','未知／缺資料')]:
                if role.startswith('risk:') or role=='shock':label={'support':'警示觸發','counter':'警示未觸發','neutral':'中性','missing':'未知／缺資料'}[k]
                elif role in ('regime','momentum'):label={'support':'正向證據','counter':'負向證據','neutral':'中性','missing':'未知／缺資料'}[k]
                if role=='confirmation':continue
                out.append('<h4>'+label+'</h4><ul>')
                for item in g['items']:
                    if item['key'] not in g[k]:continue
                    s=item['source'];out.append('<li><span id="ev-'+e(item['key'])+'" data-evidence="'+e(item['key'])+'">'+e(evidence_text(item))+'</span><br><small>'+e(s['source'] or '來源尚未確認')+'｜擷取 '+e(s['fetched'] or '未知')+'｜QA '+e(s['quality_status'] or '未知')+'｜'+e(s['collection_state'] or '未知'))
                    if item['classification']=='UNKNOWN':out.append('｜'+e('來源未通過即時 QA' if not s['current_eligible'] else '來源合格，但此模型規則無有效比較值'))
                    if s['reason_code']:out.append('｜原因碼 '+e(s['reason_code']))
                    if safe_url(s['url']):out.append('｜<a href="'+e(s['url'])+'">官方來源</a>')
                    if s['path']:out.append('｜<a href="data/'+e(s['path'])+'">當次發布資料</a>')
                    out.append('</small></li>')
                if not g[k]:out.append('<li>本類別無列出的訊號</li>')
                out.append('</ul>')
            if role=='confirmation':
                out.append('<p>'+e(g['note'])+'</p>')
                for src in g.get('confirmation_sources',[]):
                    if src['path']:out.append('<p><a href="data/'+e(src['path'])+'">TD01 發布資料來源</a>｜'+e(src['source'])+'</p>')
            if 'performance' in g:
                p=g['performance'];a=p['selected'];b=p['baseline']; t=g['onset_research'];out.append('<details open><summary>歷史績效與預警代價（非前瞻驗證）</summary><p>配對樣本 '+e(a['n'])+'；正樣本 '+e(a['positives'])+'；覆蓋率 '+pct(a['coverage'])+'；收縮辨識率 '+pct(a['recall'])+'；Precision '+pct(a['precision'])+'；含未知懲罰平衡準確率 '+pct(a['balanced_accuracy_penalized'])+'（基準 '+pct(b['balanced_accuracy_penalized'])+'）；錯誤警示 '+e(a['fp'])+'。版本退步比較：'+e(p['regression'])+'。</p><p>另項 V15.3c 轉折研究：事件 '+e(t['detected_events'])+' / '+e(t['eligible_events'])+'；逐期 Precision '+pct(t['precision'])+'；錯誤警示 '+e(t['fp'])+'；最長連續錯誤警示 '+e(t['longest_false_alert_run'])+' 期。並非上述指定期收縮預測的績效。</p></details>')
            out.append('</article>')
        if not r['groups']:out.append('<p>沒有可用的研究模型輸出，不能判斷景氣。</p>')
        out.append(ei.render(report,region))
        out.append('<h3>資料與研究限制</h3><ul>')
        for x in r['historical_only']:out.append('<li>'+e(x['id'])+'：歷史資料可用，即時排除；'+e(x['source']['quality_status'])+' / '+e(x['source']['collection_state'])+'</li>')
        for x in r['limitations']:out.append('<li>'+e(x)+'</li>')
        out.append('</ul></section>')
    out.append(ei.render(report))
    out.append('<p class="muted">正式模型：K2｜模型升級：BLOCKED｜長期封存狀態請另查 <a href="data/archive_receipt.json">archive receipt</a>。</p></main></body></html>')
    return ''.join(out)

class Extract(HTMLParser):
    def __init__(self):super().__init__();self.values={};self.states={};self.current=None;self.errors=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        for k,d in [('data-evidence',self.values),('data-state',self.states)]:
            if k in a:
                key=a[k]
                if key in d:self.errors.append('duplicate rendered key '+key)
                d[key]='';self.current=(tag,d,key)
    def handle_data(self,data):
        if self.current:self.current[1][self.current[2]]+=data
    def handle_endtag(self,tag):
        if self.current and self.current[0]==tag:self.current=None


def render(report, status):
    raw=_render_original(report, status)
    if report.get('patch') in ('16.1e','16.1f','16.1g','16.1h','16.2'):
        from workspace_ui import theme_static
        return theme_static(raw)
    return raw

def readiness(report,data_dir):
    valid=[sum(i['signal'] is not None for g in r['groups'] for i in g['items']) for r in report['regions'].values()]
    return 'BLOCKED' if not any(valid) else 'WARN' if data_dir is None or not all(valid) else 'PASS'

def audit(report,health,qa,model,data_dir=None,html=None):
    errors=[];checked=0; hashes=0; raw_checks=0; values={};states={}
    def err(msg):errors.append(msg)
    if any(x.get('patch')!=report['patch'] or x.get('generated')!=report['generated'] for x in (health,qa,model)):err('mixed snapshot')
    if report['input_payload_sha256']!=qa.get('payload_sha256') or report['input_payload_sha256']!=model.get('input_payload_sha256'):err('payload manifest mismatch')
    if report['production_model']!='K2' or report['promotion_gate']!='BLOCKED':err('model promotion boundary')
    expected=build(health,qa,model)
    if report!=expected:err('report differs from canonical source contract')
    payloads={}
    if data_dir is not None:
        for p,d in report['input_payload_sha256'].items():
            try:
                raw=(Path(data_dir)/p).read_bytes()
                if sha(raw)!=d:err('payload SHA mismatch '+p);continue
                payloads[p]=json.loads(raw);hashes+=1
            except (OSError,ValueError):err('payload missing or invalid '+p)
    for region,r in report['regions'].items():
        for g in r['groups']:
            role=g['role'];states[region+':'+role]=STATE.get(g['state'],'未知')
            if g['state'] not in STATE and g['state'] is not None:err('unknown state '+str(g['state']))
            if g['score'] is not None and (not finite(g['score']) or abs(g['score'])>1 or ((role.startswith('risk:') or role=='shock') and g['score']<0)):err('score range '+role)
            if role.startswith('risk:') and (g['score'] is None or finite(g['score'])):
                score=g['score'];expected_state='INSUFFICIENT_DATA' if score is None else 'ELEVATED' if score>=.6 else 'LOW' if score<=.4 else 'MIXED'
                if g['state']!=expected_state:err('risk score/state mismatch '+region+role)
            keys=[i['key'] for i in g['items']];assigned=sum((g[k] for k in ('support','counter','neutral','missing')),[])
            if sorted(keys)!=sorted(assigned) or len(set(keys))!=len(keys):err('evidence partition '+region+role)
            for i in g['items']:
                key=i['key'];values[key]=evidence_text(i);s=i['source']; checked+=1
                if i['classification']=='INVALID':err('signal invalid '+key)
                if i['signal'] is None:continue
                if not s['current_eligible'] or not s['path'] or not s['sha256']:err('unapproved live evidence '+key)
                if not all(finite(i[k]) for k in ('value','previous','delta')) or not math.isclose(i['value']-i['previous'],i['delta'],rel_tol=1e-9,abs_tol=1e-8):err('arithmetic '+key);continue
                if not i['date'] or not s['latest_period'] or i['date']>s['latest_period'] or i['date']>g['as_of']:err('date '+key)
                if i['unit']=='未確認' or i['rule'] not in RULE:err('unit or formula '+key)
                if i['classification']!=classify(role,i):err('classification '+key)
                # Independent arithmetic and predicate replay against exact published rows.
                a,b,d=i['value'],i['previous'],i['delta'];rule=i['rule']
                sign=lambda x:(x>0)-(x<0)
                tests={'direction':lambda:sign(a),'change':lambda:sign(d),'acceleration':lambda:sign(d),'rise_03':lambda:int(d>=.3),'rise_02':lambda:int(d>=.2),'ratio_115':lambda:int(a/b>=1.15) if b>0 else None,'fall':lambda:int(d<0),'negative':lambda:int(a<0),'pmi':lambda:int(a<50),'shock_gdp':lambda:int(a<=-2),'shock_labor':lambda:int(d>=1),'shock_claims':lambda:int(a/b>=1.5) if b>0 else None,'shock_retail':lambda:int(a<=-5),'shock_coin':lambda:int(a/b<=.95) if b>0 else None,'shock_ip':lambda:int(a<=-10),'shock_export':lambda:int(a<=-15)}
                if rule not in tests or tests[rule]()!=i['signal']:err('predicate mismatch '+key)
                if s['path'] in payloads:
                    obj=payloads[s['path']]; rs=obj.get('rows',[]) if s['path'].startswith('us/') else obj.get('series',{}).get(i['id'],[]); by=dict(rs)
                    def shifted(d,n):
                        d=date.fromisoformat(d); y,m=divmod(d.year*12+d.month-1+n,12);return date(y,m+1,1).isoformat()
                    try:
                        cur=i['date']; f=i['frequency']; n=i['comparison_periods']; mode=i['mode']
                        def transform(period):
                            x=by[period]
                            if mode in ('月增率','季增率（未年化）','年增率'):
                                base=by[shifted(period,{'月增率':-1,'季增率（未年化）':-3,'年增率':-12}[mode])]
                                if base<=0 or x<=0:raise ValueError('invalid growth base')
                                return (x/base-1)*100
                            return x
                        if i['operands']:
                            a,b,c=i['operands'];val=by[c[0]]-by[b[0]];prev=by[b[0]]-by[a[0]]
                            if not all(math.isclose(by[d],v,abs_tol=1e-8) for d,v in (a,b,c)):err('operand mismatch '+key)
                        elif f=='W':
                            ds=[(date.fromisoformat(cur)-timedelta(days=7*j)).isoformat() for j in range(8)];val=sum(by[z] for z in ds[:4])/4;prev=sum(by[z] for z in ds[4:])/4
                        elif f=='D':
                            ds=sorted(z for z in by if z<=cur);val=by[cur];prev=by[ds[-21]]
                            if (date.fromisoformat(cur)-date.fromisoformat(ds[-21])).days>45:raise ValueError('daily comparison gap')
                        else:
                            step=3 if f=='Q' else 1; k=1 if f=='Q' or n==1 else 3
                            vals=[transform(shifted(cur,-step*j)) for j in range(k+1)];val=vals[0];prev=vals[-1]
                        if not math.isclose(val,i['value'],rel_tol=1e-8,abs_tol=1e-8) or not math.isclose(prev,i['previous'],rel_tol=1e-8,abs_tol=1e-8):err('source numeric mismatch '+key)
                        raw_checks+=1
                    except (KeyError,TypeError,ValueError,ZeroDivisionError,IndexError):err('source numeric unavailable '+key)
    if html is not None:
        parser=Extract();parser.feed(html)
        if parser.errors or parser.values!=values or parser.states!=states:err('rendered evidence or state mismatch')
        if html!=render(report,readiness(report,data_dir)):
            # Exact deterministic rendering catches omitted caveats, changed performance text, added claims.
            err('rendered document differs from verified template')
    interpretation_qa=ei.audit(report)
    errors.extend(interpretation_qa['errors'])
    valid=sum(i['signal'] is not None for r in report['regions'].values() for g in r['groups'] for i in g['items'])
    return {'status':'FAIL' if errors else readiness(report,data_dir) if html is not None else 'BLOCKED' if not valid else 'WARN','checked_evidence':checked,'valid_evidence':valid,'verified_payload_hashes':hashes,'source_numeric_checks':raw_checks,'rendered_checked':html is not None,'interpretation_qa':interpretation_qa,'errors':errors,'scope':'bounded template, source traceability, numeric, rule and conditional interpretation checks; no causal or model certification; TD01 free text excluded from independent numeric check'}

def publish(out,health,qa,model):
    out=Path(out);report=build(health,qa,model); pre=audit(report,health,qa,model,out/'data'); status='FAIL' if pre['errors'] else readiness(report,out/'data'); html=render(report,status)
    result=pre if status=='FAIL' else audit(report,health,qa,model,out/'data',html)
    if result['status']=='FAIL':html=render(report,'FAIL')
    exports=ex.exports(report,result['status'],html)
    result['artifact_sha256']={'research_report.html':sha(html.encode()),**{name:sha(raw) for name,raw in exports.items()}}
    result.update(patch=report['patch'],generated=report['generated'],policy=POLICY,report_sha256=sha(json.dumps(report,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()),html_sha256=sha(html.encode()))
    for name,obj in [('research_report.json',report),('research_report_qa.json',result)]: (out/'data'/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    (out/'research_report.html').write_text(html,encoding='utf-8')
    for name,raw in exports.items():(out/name).write_bytes(raw)
    return result
