"""Standalone responsive homepage; deterministic HTML and SVG, no external scripts or CDN."""
import datetime as dt,html,json,math,shutil
from pathlib import Path
import investment_decision as ide
import workspace_ui as wu
E=lambda x:html.escape(str(x),quote=True)
STATES={'EXPANSION':'擴張','RECOVERY':'復甦','CONTRACTION':'收縮','SLOWDOWN':'放緩','TRANSITION':'轉折未明','INSUFFICIENT':'資料不足','IMPROVING':'改善','DETERIORATING':'惡化','MIXED':'訊號分歧','LOW':'低','HIGH':'高','ELEVATED':'偏高','INSUFFICIENT_DATA':'資料不足','UNKNOWN':'未知','STRESS':'逾期壓力上升','EASING':'逾期壓力緩和','LIMITED':'未觸發逾期壓力門檻','RISING':'升溫','FALLING':'降溫','STABLE':'相對平穩','VERY_LOW':'極低','FAIR':'合理','VERY_HIGH':'極高','NO_OBSERVED_ALERT':'未觀察到衝擊警示','ALERT':'衝擊警示','OBSERVED_ALERT':'衝擊警示'}
def state(x):return STATES.get(x,x or '未知')
def fmt(v,n=2):return f'{v:,.{n}f}' if ide.number(v) else '—'


# Independent quarterly phase, separate from the frozen direction model and joint allocation.
CYCLE_STAGES=(
    ('RECOVERY','復甦期','收縮後需求逐步改善，仍處早期。','確認止穩及風險緩和，再評估分批布局。','#69c9ba'),
    ('GROWTH','成長期','收縮後擴張，尚未滿足成熟條件。','核心部位續抱，留意需求及風險。','#67c8ff'),
    ('PROSPERITY','榮景期','成熟擴張，未必高通膨或全面強勢。','續抱並逐步檢查曝險；不因榮景標籤直接賣出。','#f0bd7c'),
    ('CONTRACTION','衰退期','核心實體活動持續弱化。','防禦優先，等待止穩證據。','#e9909b'),
)
CYCLE_SOURCE='https://smart.businessweekly.com.tw/Books/detail2.aspx?id=7000770&s=Books&type=0'

def cycle_stage(r,overall=None):
    key=r.get('cycle',{}).get('current',{}).get('stage')
    return key if key in [x[0] for x in CYCLE_STAGES] else None

def cycle_card(name,r,overall):
    cy=r.get('cycle',{});cur=cy.get('current',{});active=cycle_stage(r);entry=next((x for x in CYCLE_STAGES if x[0]==active),None)
    paths=('M12 76 Q37 78 88 48','M88 48 Q124 12 168 9','M168 9 Q216 2 248 32','M248 32 Q282 68 324 76')
    graph=['<svg class="cycle-svg" viewBox="0 0 336 113" role="img" aria-label="景氣四週期示意；'+E(entry[1]+'候選' if entry else '尚未定位')+'">','<path d="M12 48H324" stroke="#8499ad" stroke-opacity=".35" stroke-dasharray="3 4"/>']
    for i,(key,label,_,__,color) in enumerate(CYCLE_STAGES):
        x=10+i*80;on=key==active
        if on:graph.append(f'<rect x="{x}" y="1" width="79" height="107" rx="7" fill="{color}" fill-opacity=".11"/>')
        graph.append(f'<path d="{paths[i]}" stroke="{color if on else "#8198ae"}" stroke-opacity="{1 if on else .55}" stroke-width="{4 if on else 2}" fill="none" stroke-linecap="round"/>')
        graph.append(f'<text x="{x+39}" y="99" text-anchor="middle" font-size="12" fill="{color if on else "#9fb8cf"}" font-weight="{700 if on else 400}">{label}</text>')
    graph.append('</svg>')
    heading=entry[1]+'候選' if entry else '週期待確認';definition=cur.get('reason','尚無合格共同季度資料。');action=entry[3] if entry else '保留彈性，等待有效訊號。'
    if cur.get('pending'):definition+='；新階段待連續兩季確認，暫保留既有階段。'
    if r.get('negative',0):definition+=f' 即時模型另有{r["negative"]}項負向證據。'
    if r.get('risk_3m')!='LOW':action='風險尚未確認偏低；優先保留彈性，不因景氣標籤單獨加碼。'
    if overall=='UNKNOWN':action='整體配置品質門檻未通過，暫不提供新配置。'
    legend=''.join(f'<div class="cycle-definition"><strong style="color:{color}">{label}</strong><span>{E(desc)}</span></div>' for _,label,desc,__,color in CYCLE_STAGES)
    vals=cur.get('values',[None]*3);age=cur.get('age_quarters');over={'WATCH':'過熱觀察','NOT_TRIGGERED':'未觸發過熱門檻','UNKNOWN':'過熱資料不足'}.get(cy.get('overheat_watch'),'過熱資料不足')
    hist=''.join(f'<tr><td>{E(z["quarter"])}</td><td>{E(next((x[1] for x in CYCLE_STAGES if x[0]==z["stage"]),"待確認"))}</td><td>{fmt(z["values"][0])}%</td><td>{fmt(z["values"][1])}%</td><td>{fmt(z["values"][2])}%</td></tr>' for z in cy.get('history',[])[-12:])
    comp=cy.get('comparison',{});comparison=f"{comp.get('label','無標籤')}；樣本 {comp.get('n',0)}，TP {comp.get('tp',0)}／FN {comp.get('fn',0)}／FP {comp.get('fp',0)}／未知 {comp.get('unknown',0)}（其中收縮 {comp.get('unknown_positive',0)}）。非獨立四週期準確率。"
    return f'<div class="kpi cycle-card" data-cycle="{active or "UNKNOWN"}"><small>{E(name)}景氣 · 四週期判讀</small><div class="live" hidden><b>{E(heading)}</b><small>原模型：{E(state(r.get("state")))} · 動能 {E(state(r.get("momentum")))} · 3M風險 {E(state(r.get("risk_3m")))}</small>{"".join(graph)}<p class="cycle-note">季度 {E(cur.get("quarter","未知"))} · 收縮錨點 {E(cur.get("anchor") or "未知")} · 經過 {E(age if age is not None else "未知")} 季（非官方週期年數）</p><p class="cycle-note">GDP {fmt(vals[0])}% · 消費 {fmt(vals[1])}% · 投資 {fmt(vals[2])}%（YoY）</p><p class="cycle-note">通膨 {E(state(cy.get("inflation_direction")))} · {E(over)} · 就業年變化 {fmt(cur.get("labor_delta_yoy_pp"))} pp（失業率）</p><p class="cycle-note">{E(definition)}</p><p class="cycle-action"><strong>操作方向</strong> {E(action)}</p><details><summary>近12季歷史路徑及標籤比較</summary><div style="overflow:auto"><table><thead><tr><th>季度</th><th>候選</th><th>GDP</th><th>消費</th><th>投資</th></tr></thead><tbody>{hist}</tbody></table></div><small>{E(comparison)}</small></details></div><small class="cycle-note">曲線為分類示意；區域週期不等於配置結論。</small><details><summary>四週期定義與來源</summary>{legend}<small>參考 <a href="{E(CYCLE_SOURCE)}" target="_blank" rel="noopener">愛榭克《景氣循環投資》</a>；自主季度候選規則，非作者原始演算法。四階段獨立實證尚未完成。</small></details></div>'

CYCLE_CSS="""main .kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.cycle-card{grid-column:auto}.cycle-svg{display:block;width:100%;height:auto;max-height:170px;margin:8px auto 5px}.cycle-note{font-size:12px;line-height:1.55;color:#a9bfd3;margin:5px 0}.cycle-action{font-size:13px;color:#e2f6ff;border-top:1px solid #35506b;padding-top:8px;margin:8px 0 4px}.cycle-action strong{color:#72e3bf;margin-right:4px}.cycle-definition{display:grid;grid-template-columns:4em 1fr;gap:8px;font-size:12px;margin:8px 0;color:#a9bfd3}.cycle-card details{margin-top:8px}.cycle-card summary{font-size:12px}.cycle-card .cycle-note{display:block}@media(max-width:700px){.cycle-card{grid-column:1/-1}}"""

def plain_chart(rows,key,date_key,label):
    if not rows:return '<div class="empty">尚無可繪製的指數資料</div>'
    rows=rows[-120:];W,H=900,220;L,R,T,B=75,24,15,40
    dates=[dt.date.fromisoformat(r[date_key]+('-01' if date_key=='month' else '')) for r in rows];n=[r[key] for r in rows];lo=min(n);hi=max(n);pad=max((hi-lo)*.12,hi*.005,1);lo=max(0,lo-pad);hi+=pad
    X=lambda i:L+(dates[i]-dates[0]).days/max(1,(dates[-1]-dates[0]).days)*(W-L-R) if len(n)>1 else W/2
    Y=lambda y:T+(hi-y)/(hi-lo)*(H-T-B)
    o=[f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(label)}">']
    for i in range(5):
        y=lo+(hi-lo)*i/4;yp=Y(y);o.append(f'<path d="M{L} {yp:.2f} H{W-R}" stroke="#dbe3eb" stroke-dasharray="3 4"/><text x="{L-8}" y="{yp+4:.2f}" text-anchor="end" font-size="12" fill="#64748b">{y:,.0f}</text>')
    for i in range(1,len(rows)):
        if date_key=='date' and (dates[i]-dates[i-1]).days>7:continue
        o.append(f'<path d="M{X(i-1):.2f} {Y(n[i-1]):.2f} L{X(i):.2f} {Y(n[i]):.2f}" stroke="#24658e" stroke-width="2.5" fill="none"/>')
    for i,r in enumerate(rows):
        o.append(f'<circle cx="{X(i):.2f}" cy="{Y(n[i]):.2f}" r="3" fill="#24658e"><title>{E(r[date_key])}｜{fmt(n[i])}</title></circle>')
        if i%max(1,math.ceil(len(rows)/7))==0 or i==len(rows)-1:o.append(f'<text x="{X(i):.2f}" y="{H-15}" text-anchor="middle" font-size="12" fill="#64748b">{E(r[date_key])}</text>')
    return ''.join(o)+'</svg>'

def daily_panel(v):
    d=v.get('daily_index',{});last=d.get('latest');status=d.get('status');date=last['date'] if last else '—'
    label={'TODAY_CLOSE':'當日收盤指數','LATEST_CLOSE':'最近可取得交易日收盤指數','STALE':'舊資料｜最近可取得收盤指數','UNAVAILABLE':'最新收盤指數尚未取得'}.get(status,'最新收盤指數尚未取得')
    return f'<div class="valnums"><div><small>{label}</small><b>{fmt(last["close"] if last else None)}</b><p class="sub">交易日期 {E(date)}</p></div><div><small>資料來源</small><p><a href="https://data.gov.tw/dataset/11755">臺灣證券交易所（每日盤後）</a></p><p class="sub">{E(d.get("error") or "依發布排程更新；非盤中即時行情")}</p></div></div>'+(f'<details><summary>最近月份每日收盤走勢</summary>{plain_chart(d.get("rows",[]),"close","date","每日收盤指數")}</details>' if last else '')

CSS='''*{box-sizing:border-box}body{margin:0;background:#f3f6f9;color:#1a344b;font:15px/1.55 system-ui,-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif}a{color:#176291;text-decoration:none}a:hover{text-decoration:underline}header{background:#fff;border-bottom:1px solid #d9e3ec}nav{max-width:1260px;margin:auto;padding:15px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}nav strong{letter-spacing:.05em;color:#16364e;margin-right:auto}nav a{font-size:13px}main{max-width:1260px;margin:auto;padding:22px 24px 36px}h1,h2,h3,p{margin:0}h1{font-size:28px;letter-spacing:.01em}h2{font-size:18px;margin-bottom:12px}h3{font-size:15px}small,.muted{color:#64768a;font-size:12px}.sub{color:#64768a;margin-top:3px}section{background:#fff;border:1px solid #dce4eb;border-radius:12px;padding:19px;min-width:0}section+section{margin-top:14px}.top{display:grid;grid-template-columns:1.25fr 1fr;gap:14px;margin:18px 0 14px}.top section{margin:0}.hero{background:#15334d;color:white;border:0}.hero .muted{color:#b6cbdc}.hero h2{font-size:29px;margin:10px 0;line-height:1.3}.hero p{color:#d8e6ef}.eyebrow{font-size:11px;letter-spacing:.12em;font-weight:700;color:#6f8597}.hero .eyebrow{color:#b7c9d7}.alloc{display:flex;gap:16px;align-items:center}.donut{width:120px;height:120px;border-radius:50%;flex:none;display:grid;place-items:center}.donut b{background:#fff;border-radius:50%;width:90px;height:90px;display:grid;place-content:center;text-align:center;font-size:30px;line-height:1.1}.donut small{display:block;font-size:11px;margin-top:4px;font-weight:400}.alloclist{flex:1}.alloclist div{display:flex;align-items:center;gap:8px;border-bottom:1px solid #edf0f3;padding:7px 0}.alloclist b{margin-left:auto;font-size:23px}.dot,.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;flex:none}.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0}.kpi{background:#fff;border:1px solid #dce4eb;border-radius:10px;padding:14px;min-width:0}.kpi b{display:block;font-size:21px;margin:3px 0;overflow-wrap:anywhere}.kpi small{display:block}.split{display:grid;grid-template-columns:1fr 1fr;gap:14px}.split section{margin:0}ul{padding-left:20px;margin:6px 0}li{margin:5px 0}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:#53667a}.legend span{display:flex;align-items:center;gap:5px}.valnums{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:10px 0}.valnums b{display:block;font-size:25px}.valnums>div{min-width:0;overflow-wrap:anywhere}.empty{padding:26px;text-align:center;background:#f5f7fa;color:#64768a;border-radius:8px;margin:10px 0}.warn{border-left:3px solid #c78422;background:#fff7e6;color:#78501f;padding:12px 14px;border-radius:4px;margin:12px 0}.ok{color:#1e725b}.negative{color:#a65136}details{margin-top:12px}summary{cursor:pointer;color:#176291;font-weight:600}table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}th,td{padding:7px 6px;text-align:left;border-bottom:1px solid #e4eaf0;vertical-align:top}.river-controls,.river-multiples{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}.river-controls>div{flex:1;min-width:125px}.river-controls label,.river-multiples label{display:block;font-size:12px;color:#64768a}.river-controls select,.river-multiples input,.river-multiples button{font:inherit;color:inherit;border:1px solid #cbd5e1;border-radius:6px;background:#fff;padding:7px 10px;width:100%}.river-multiples input{width:78px}.river-multiples button{width:auto;align-self:end;cursor:pointer}footer{padding:16px 0;color:#64768a;font-size:12px}.live[hidden]{display:none!important}.banner{margin-top:12px}.chart{overflow-x:auto}.chart svg{display:block;width:100%;height:auto;min-width:530px}.metric-date{font-size:12px;color:#64768a}.links{display:flex;gap:16px;flex-wrap:wrap}@media(max-width:760px){main{padding:14px}nav{padding:12px 14px;gap:10px}h1{font-size:23px}.top,.split{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.hero h2{font-size:24px}.valnums b{font-size:19px}.valnums{grid-template-columns:repeat(2,minmax(0,1fr))}section{padding:15px}.chart svg{min-width:480px}.alloclist b{font-size:21px}}'''

def render_legacy(d):
    a=d['allocation'];u,t=(d['regions'][r] for r in ('US','TW'));gen=d['generated'];timestamp=dt.datetime.fromisoformat(gen.replace('Z','+00:00')).astimezone(dt.timezone(dt.timedelta(hours=8))).strftime('%Y/%m/%d %H:%M:%S')
    kpis=[('美國景氣',state(u['state']),f"動能 {state(u['momentum'])} · 3M風險 {state(u['risk_3m'])}"),('台灣景氣',state(t['state']),f"動能 {state(t['momentum'])} · 3M風險 {state(t['risk_3m'])}"),('信用壓力代理',state(d['credit']['state']),'僅銀行逾期率，不是信用利差／情緒')]
    if a:
        alloc=f'<div class="alloc"><div class="donut" style="background:conic-gradient(#24658e 0 {a["stock"]}%,#58a293 {a["stock"]}% {a["stock"]+a["bond"]}%,#a7b4c0 0)"><b>{a["stock"]}%<small>股票參考</small></b></div><div class="alloclist">'+''.join(f'<div><i class="dot" style="background:{c}"></i>{n}<b>{a[k]}%</b></div>' for k,n,c in [('stock','股票','#24658e'),('bond','債券','#58a293'),('cash','現金','#a7b4c0')])+f'</div></div><p class="muted">基準 {a["base_stock"]}% · 最終差異 {a["net_stock_change"]:+d} pp</p>'
    else:alloc='<div class="empty">核心資料或報告 QA 不足，暫不提供新比例。</div>'
    notes=''.join('<li>'+E(x)+'</li>' for x in d['limitations'])
    reasons=''.join('<li>'+E(x)+'</li>' for x in d['reasons'])
    evidence=[]
    for region,x in [('美國',u),('台灣',t)]:
        for sign,items in [('正向',x['positive_evidence']),('負向',x['negative_evidence'])]:
            for p in items:evidence.append(f'<tr><td>{region}</td><td>{E(p["name"])}</td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>{E(p["date"])}／{E(p["mode"])}</td><td>{sign}</td></tr>')
    for p in d['credit']['metrics']+d['inflation']['metrics']:evidence.append(f'<tr><td>代理</td><td>{E(p["id"])}</td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>{E(p["date"] or "未知")}</td><td>比較差 {fmt(p["delta"])}</td></tr>')
    # Live controls hidden until current health+decision snapshot verification. Never replay action offline.
    js='''<script>(async()=>{const el=document.getElementById('snapshot-status');try{if(!navigator.onLine)throw Error('offline');let [h,d]=await Promise.all(['data/health.json','data/investment_decision.json'].map(async p=>{let r=await fetch(p,{cache:'no-store'});if(!r.ok||r.headers.get('X-Macro-Offline')==='1')throw Error('offline');return r.json()}));let g=document.body.dataset.generated,age=Date.now()-Date.parse(g);if(h.generated!==g||d.generated!==g||h.patch!=='16.2'||d.patch!=='16.2'||h.investment_decision_summary?.status==='FAIL'||!Number.isFinite(age)||age>86400000||age< -300000)throw Error('stale');document.querySelectorAll('.live').forEach(n=>n.hidden=false);let archive=h.archive_receipt?.status;el.textContent='本次發布快照已確認 · 非即時交易訊號'+(archive==='VERIFIED_REMOTE_COMMIT'?'':' · 長期封存尚未確認');el.className=archive==='VERIFIED_REMOTE_COMMIT'?'sub ok':'sub';}catch(e){el.textContent='離線、快照逾期或版本不一致：暫不顯示新配置；請重新連線更新。';el.className='warn';}if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});})();</script>'''
    return f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Macro Research｜資產配置決策中心</title><link rel="manifest" href="manifest.webmanifest"><style>{CSS+CYCLE_CSS}</style></head><body data-generated="{E(gen)}"><header><nav><strong>MACRO RESEARCH <small>V16.2</small></strong><a href="research.html?country=US#overview">美國研究</a><a href="research.html?country=TW#overview">台灣研究</a><a href="research_report.html">完整報告</a><a href="release_acceptance.html">驗收中心</a></nav></header><main><h1>資產配置決策中心</h1><p class="sub">更新 {timestamp}（台灣時間）｜統一研究策略・非個人化投資建議</p><div id="snapshot-status" class="warn">正在確認發布快照，尚不顯示配置。</div><noscript><p class="warn">需啟用 JavaScript 以確認資料時效；不顯示配置。</p></noscript><div class="top live" hidden><section class="hero"><div class="eyebrow">市場策略 / MARKET OUTLOOK</div><h2>{E(d['action'])}</h2><p>{E(d['regime_label'])} · 美國 {E(state(u['state']))}／台灣 {E(state(t['state']))} · 通膨方向 {E(state(d['inflation']['state']))}</p><p class="muted" style="margin-top:10px">研究規則，尚無獨立投資報酬驗證；非交易指令。</p></section><section><div class="eyebrow">參考資產配置 / ALLOCATION</div><h2>股票・債券・現金</h2>{alloc}</section></div><div class="kpis">{cycle_card('美國',u,d.get('regime','UNKNOWN'))}{cycle_card('台灣',t,d.get('regime','UNKNOWN'))}{''.join(f'<div class="kpi"><small>{E(n)}</small><b>{E(s)}</b><small>{E(desc)}</small></div>' for n,s,desc in kpis[2:])}</div><section><div class="eyebrow">TAIEX MARKET CLOSE</div><h2>台灣加權指數</h2>{daily_panel(d)}<p class="sub">每日收盤行情僅供市場觀察，不參與資產配置計算。</p></section><div class="split" style="margin-top:14px"><section><h2>為什麼這樣配置？</h2><ul class="live" hidden>{reasons}</ul><details><summary>展開主要數據與反向證據</summary><table><thead><tr><th>區域</th><th>指標</th><th>數值</th><th>日期／口徑</th><th>訊號</th></tr></thead><tbody>{''.join(evidence)}</tbody></table></details></section><section><h2>什麼時候調整？</h2><h3 class="ok">增加持股的觀察條件</h3><p>{E(d['triggers']['increase'])}</p><h3 class="negative" style="margin-top:12px">降低持股的觀察條件</h3><p>{E(d['triggers']['decrease'])}</p><p class="muted">條件未必互斥，不是預測機率；缺少關鍵資料時禁止強力買賣訊號。</p></section></div><section style="margin-top:14px"><h2>重要限制</h2><ul>{notes}</ul><details><summary>資料與驗收</summary><div class="links"><a href="data/investment_decision.json">配置證據 JSON</a><a href="data/investment_decision_qa.json">配置 QA</a><a href="verification_bundle.zip" download>完整驗收 ZIP</a><a href="data/archive_receipt.json">封存確認</a></div></details></section><footer>Macro Research · {E(d['policy'])} · 正式模型 K2 維持不變。所有數字是發布快照，不提供個人持股或風險偏好輸入。</footer></main>{js}</body></html>'''

def render(d,research=None):
    if research is None:research=Path(__file__).with_name('index.html').read_text(encoding='utf-8')
    return wu.compose(render_legacy(d),research,d['generated'],d)

def publish(site,h,q,m,report,rqa,doc):
    site=Path(site);data=site/'data'
    result=ide.build(site,h,q,m,report,rqa,doc);qa=ide.audit(site,h,q,m,report,rqa,doc,result)
    if qa['status']=='FAIL':raise ValueError('investment decision QA failed: '+str(qa['errors']))
    # Original source HTML remains untouched. Published research.html retains exact model hash.
    shutil.copyfile(site/'index.html',site/'research.html')
    content=render(result,(site/'research.html').read_bytes().decode('utf-8')).encode();(site/'index.html').write_bytes(content)
    qa['homepage_sha256']=ide.sha(content);qa['research_html_sha256']=ide.sha((site/'research.html').read_bytes())
    for name,obj in [('taiex_daily_inputs',doc),('investment_decision',result),('investment_decision_qa',qa)]: (data/(name+'.json')).write_bytes(ide.encode(obj))
    return qa
