"""Standalone responsive homepage; deterministic HTML and SVG, no external scripts or CDN."""
import datetime as dt,html,json,math,shutil
from pathlib import Path
import investment_decision as ide
import taiex_valuation as tv
import valuation_river as vr
import workspace_ui as wu
E=lambda x:html.escape(str(x),quote=True)
STATES={'EXPANSION':'擴張','RECOVERY':'復甦','CONTRACTION':'收縮','SLOWDOWN':'放緩','TRANSITION':'轉折未明','INSUFFICIENT':'資料不足','IMPROVING':'改善','DETERIORATING':'惡化','MIXED':'訊號分歧','LOW':'低','HIGH':'高','UNKNOWN':'未知','STRESS':'逾期壓力上升','EASING':'逾期壓力緩和','LIMITED':'未觸發逾期壓力門檻','RISING':'升溫','FALLING':'降溫','STABLE':'相對平穩','VERY_LOW':'極低','FAIR':'合理','VERY_HIGH':'極高','NO_OBSERVED_ALERT':'未觀察到衝擊警示','ALERT':'衝擊警示','OBSERVED_ALERT':'衝擊警示'}
def state(x):return STATES.get(x,x or '未知')
def fmt(v,n=2):return f'{v:,.{n}f}' if ide.number(v) else '—'


# Display-only interpretation of the existing frozen research model. Not a new classifier.
CYCLE_STAGES=(
    ('RECOVERY','復甦期','經濟活動仍偏弱，但動能改善，可能逐步止穩。','觀察止穩是否持續；確認風險緩和後才評估分批布局。','#69c9ba'),
    ('GROWTH','成長期','經濟活動偏正向，動能改善，需求與生產可望支撐擴張。','核心部位以續抱為研究方向；拉回時仍須檢查風險及估值。','#67c8ff'),
    ('OVERHEAT','榮景期','擴張已進入可能過熱的階段；需有通膨壓力與廣泛強勢證據。','控制追高與集中風險；依綜合配置規則評估逐步降曝險。','#f0bd7c'),
    ('CONTRACTION','衰退期','經濟活動偏負向且動能惡化，需留意收縮擴散。','以防禦、保留流動性為研究方向，等待止穩證據。','#e9909b'),
)
CYCLE_SOURCE='https://smart.businessweekly.com.tw/Books/detail2.aspx?id=7000770&s=Books&type=0'

def cycle_stage(r,overall):
    if not r.get('usable') or overall=='UNKNOWN':return None
    st=r.get('state');mom=r.get('momentum');score=r.get('score')
    if not ide.number(score):return None
    if st=='RECOVERY' and score<0 and mom=='IMPROVING':return 'RECOVERY'
    if st=='CONTRACTION' and score<0 and mom=='DETERIORATING':return 'CONTRACTION'
    if st=='EXPANSION' and score>0 and mom=='IMPROVING':return 'OVERHEAT' if overall=='OVERHEAT' else 'GROWTH'
    # A positive but slowing economy is not automatically a late-cycle boom.
    return None

def cycle_card(name,r,overall):
    active=cycle_stage(r,overall);entry=next((x for x in CYCLE_STAGES if x[0]==active),None)
    # Curve is schematic only; highlighted segment represents a category, never exact timing or a measured index.
    paths=('M12 76 Q37 78 88 48','M88 48 Q124 12 168 9','M168 9 Q216 2 248 32','M248 32 Q282 68 324 76')
    graph=['<svg class="cycle-svg" viewBox="0 0 336 113" role="img" aria-label="景氣四週期示意；'+E(entry[1]+'候選' if entry else '尚未定位')+'">','<path d="M12 48H324" stroke="#8499ad" stroke-opacity=".35" stroke-dasharray="3 4"/>']
    for i,(key,label,_,__,color) in enumerate(CYCLE_STAGES):
        x=10+i*80;on=key==active
        if on:graph.append(f'<rect x="{x}" y="1" width="79" height="107" rx="7" fill="{color}" fill-opacity=".11"/>')
        graph.append(f'<path d="{paths[i]}" stroke="{color if on else "#8198ae"}" stroke-opacity="{1 if on else .55}" stroke-width="{4 if on else 2}" fill="none" stroke-linecap="round"/>')
        graph.append(f'<text x="{x+39}" y="99" text-anchor="middle" font-size="12" fill="{color if on else "#9fb8cf"}" font-weight="{700 if on else 400}">{label}</text>')
    graph.append('</svg>')
    if entry:
        definition=entry[2];action=entry[3];heading=entry[1]+'候選'
        if active=='GROWTH':definition+=' 榮景或過熱尚未確認。'
        if active in ('GROWTH','RECOVERY') and r.get('risk_3m')!='LOW':action='風險尚未確認偏低；優先保留彈性，不因景氣標籤單獨加碼。'
        if r.get('negative',0)>0:definition+=f' 仍有{r["negative"]}項負向證據。'
    else:
        heading='週期待確認';definition='正向擴張但動能減弱，不足以確認榮景期。' if r.get('state')=='SLOWDOWN' and r.get('usable') and overall!='UNKNOWN' else '資料不足、訊號分歧或研究品質門檻未通過，暫不定位四週期。';action='保留彈性，等待有效訊號，不因單一指標調整持股。'
    if overall=='UNKNOWN':action='核心資料或研究品質門檻未通過，暫不提供新配置。'
    legend=''.join(f'<div class="cycle-definition"><strong style="color:{color}">{label}</strong><span>{E(desc)}</span></div>' for _,label,desc,__,color in CYCLE_STAGES)
    return f'<div class="kpi cycle-card" data-cycle="{active or "UNKNOWN"}"><small>{E(name)}景氣 · 四週期判讀</small><div class="live" hidden><b>{E(heading)}</b><small>原模型：{E(state(r.get("state")))} · 動能 {E(state(r.get("momentum")))} · 3M風險 {E(state(r.get("risk_3m")))}</small>{"".join(graph)}<p class="cycle-note">{E(definition)}</p><p class="cycle-action"><strong>操作方向</strong> {E(action)}</p></div><small class="cycle-note">分類示意，非實際時間序列；區域提示不取代首頁統一配置。</small><details><summary>四週期定義與來源</summary>{legend}<small>參考 <a href="{E(CYCLE_SOURCE)}" target="_blank" rel="noopener">愛榭克《景氣循環投資》</a>；此處為工具自行設計的候選對照與策略，非作者原始判定規則。四週期尚無獨立實證，區域提示不取代首頁統一配置。</small></details></div>'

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
        if date_key=='month' and tv.ordinal(rows[i][date_key])-tv.ordinal(rows[i-1][date_key])!=1:continue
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

def river(v):
    pts=v['points'][-120:];known=[p for p in pts if p['bands']]
    if not known:
        rows=v.get('index_history') or [{'month':p['month'],'index':p['index']} for p in pts]
        return '<p class="sub">已取得的月末加權指數走勢（非估值河流圖）</p>'+plain_chart(rows,'index','month','月末加權指數走勢')+'<div class="warn">估值帶尚未具備足夠資料：過去120個月至少108筆同月配對，且最近12個月連續。已取得的指數仍正常顯示，不以假資料補畫估值帶。</div>'
    xmin=tv.ordinal(pts[0]['month']);xmax=tv.ordinal(pts[-1]['month']);W,H=900,310;L,R,T,B=72,20,15,42
    ymax=max(max(p['bands'] or [0])+0.0 for p in pts);ymax=max(ymax,max(p['index'] for p in pts))*1.08
    X=lambda p:L+(tv.ordinal(p['month'])-xmin)/max(1,xmax-xmin)*(W-L-R)
    Y=lambda n:T+(1-n/ymax)*(H-T-B)
    xy=lambda p,n:f'{X(p):.2f},{Y(n):.2f}'
    def runs(items,eligible):
        result=[];cur=[]
        for p in items:
            if not eligible(p) or (cur and tv.ordinal(p['month'])!=tv.ordinal(cur[-1]['month'])+1):
                if cur:result.append(cur);cur=[]
            if eligible(p):cur.append(p)
        if cur:result.append(cur)
        return result
    out=[f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="加權指數及歷史本益比估值帶，月資料">']
    for i in range(5):
        n=ymax*i/4;y=Y(n);out.append(f'<path d="M{L} {y:.2f} H{W-R}" stroke="#dbe3eb" stroke-dasharray="3 4"/><text x="{L-8}" y="{y+4:.2f}" text-anchor="end" font-size="12" fill="#64748b">{n:,.0f}</text>')
    # Five valuation regions, median separately dashed. Missing months never connected.
    bounds=[lambda p:0,lambda p:p['bands'][0],lambda p:p['bands'][1],lambda p:p['bands'][3],lambda p:p['bands'][4],lambda p:ymax]
    for run in runs(pts,lambda p:bool(p['bands'])):
        for i,c in enumerate(('#c9e7d8','#dcefe5','#e5e9ef','#fae4b7','#f4c8c3')):
            top=' '.join(xy(p,bounds[i+1](p)) for p in run);bottom=' '.join(xy(p,bounds[i](p)) for p in reversed(run));out.append(f'<polygon points="{top} {bottom}" fill="{c}" opacity=".85"/>')
        for i in range(5):
            line=' '.join(xy(p,p['bands'][i]) for p in run);out.append(f'<polyline points="{line}" fill="none" stroke="#6c7f8b" stroke-width=".8" '+('stroke-dasharray="5 4"' if i==2 else '')+'/>')
    for run in runs(pts,lambda p:True):
        out.append('<polyline points="'+' '.join(xy(p,p['index']) for p in run)+'" fill="none" stroke="#152f49" stroke-width="2.6" stroke-linejoin="round"/>')
    for p in pts:
        # Native SVG title is accessible without JS and works for desktop tooltips.
        out.append(f'<circle cx="{X(p):.2f}" cy="{Y(p["index"]):.2f}" r="3" fill="#152f49" opacity=".45"><title>{E(p["month"])}｜指數 {fmt(p["index"])}｜PE {fmt(p["pe"])}｜百分位 {fmt(p["rank"],1)}</title></circle>')
    for p in pts[::max(1,math.ceil(len(pts)/8))]:out.append(f'<text x="{X(p):.2f}" y="{H-15}" text-anchor="middle" font-size="12" fill="#64748b">{E(p["month"])}</text>')
    out.append('</svg><div class="legend">'+''.join(f'<span><i style="background:{c}"></i>{n}</span>' for c,n in zip(('#c9e7d8','#dcefe5','#e5e9ef','#fae4b7','#f4c8c3'),('極低 < P10','偏低 P10–30','合理 P30–70','偏高 P70–90','極高 ≥ P90')))+'<span><i style="background:#152f49"></i>加權指數</span></div>')
    return ''.join(out)

CSS='''*{box-sizing:border-box}body{margin:0;background:#f3f6f9;color:#1a344b;font:15px/1.55 system-ui,-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif}a{color:#176291;text-decoration:none}a:hover{text-decoration:underline}header{background:#fff;border-bottom:1px solid #d9e3ec}nav{max-width:1260px;margin:auto;padding:15px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}nav strong{letter-spacing:.05em;color:#16364e;margin-right:auto}nav a{font-size:13px}main{max-width:1260px;margin:auto;padding:22px 24px 36px}h1,h2,h3,p{margin:0}h1{font-size:28px;letter-spacing:.01em}h2{font-size:18px;margin-bottom:12px}h3{font-size:15px}small,.muted{color:#64768a;font-size:12px}.sub{color:#64768a;margin-top:3px}section{background:#fff;border:1px solid #dce4eb;border-radius:12px;padding:19px;min-width:0}section+section{margin-top:14px}.top{display:grid;grid-template-columns:1.25fr 1fr;gap:14px;margin:18px 0 14px}.top section{margin:0}.hero{background:#15334d;color:white;border:0}.hero .muted{color:#b6cbdc}.hero h2{font-size:29px;margin:10px 0;line-height:1.3}.hero p{color:#d8e6ef}.eyebrow{font-size:11px;letter-spacing:.12em;font-weight:700;color:#6f8597}.hero .eyebrow{color:#b7c9d7}.alloc{display:flex;gap:16px;align-items:center}.donut{width:120px;height:120px;border-radius:50%;flex:none;display:grid;place-items:center}.donut b{background:#fff;border-radius:50%;width:90px;height:90px;display:grid;place-content:center;text-align:center;font-size:30px;line-height:1.1}.donut small{display:block;font-size:11px;margin-top:4px;font-weight:400}.alloclist{flex:1}.alloclist div{display:flex;align-items:center;gap:8px;border-bottom:1px solid #edf0f3;padding:7px 0}.alloclist b{margin-left:auto;font-size:23px}.dot,.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;flex:none}.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0}.kpi{background:#fff;border:1px solid #dce4eb;border-radius:10px;padding:14px;min-width:0}.kpi b{display:block;font-size:21px;margin:3px 0;overflow-wrap:anywhere}.kpi small{display:block}.split{display:grid;grid-template-columns:1fr 1fr;gap:14px}.split section{margin:0}ul{padding-left:20px;margin:6px 0}li{margin:5px 0}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:#53667a}.legend span{display:flex;align-items:center;gap:5px}.valnums{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:10px 0}.valnums b{display:block;font-size:25px}.valnums>div{min-width:0;overflow-wrap:anywhere}.empty{padding:26px;text-align:center;background:#f5f7fa;color:#64768a;border-radius:8px;margin:10px 0}.warn{border-left:3px solid #c78422;background:#fff7e6;color:#78501f;padding:12px 14px;border-radius:4px;margin:12px 0}.ok{color:#1e725b}.negative{color:#a65136}details{margin-top:12px}summary{cursor:pointer;color:#176291;font-weight:600}table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}th,td{padding:7px 6px;text-align:left;border-bottom:1px solid #e4eaf0;vertical-align:top}.river-controls,.river-multiples{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}.river-controls>div{flex:1;min-width:125px}.river-controls label,.river-multiples label{display:block;font-size:12px;color:#64768a}.river-controls select,.river-multiples input,.river-multiples button{font:inherit;color:inherit;border:1px solid #cbd5e1;border-radius:6px;background:#fff;padding:7px 10px;width:100%}.river-multiples input{width:78px}.river-multiples button{width:auto;align-self:end;cursor:pointer}footer{padding:16px 0;color:#64768a;font-size:12px}.live[hidden]{display:none!important}.banner{margin-top:12px}.chart{overflow-x:auto}.chart svg{display:block;width:100%;height:auto;min-width:530px}.metric-date{font-size:12px;color:#64768a}.links{display:flex;gap:16px;flex-wrap:wrap}@media(max-width:760px){main{padding:14px}nav{padding:12px 14px;gap:10px}h1{font-size:23px}.top,.split{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.hero h2{font-size:24px}.valnums b{font-size:19px}.valnums{grid-template-columns:repeat(2,minmax(0,1fr))}section{padding:15px}.chart svg{min-width:480px}.alloclist b{font-size:21px}}'''

def render_legacy(d):
    a=d['allocation'];v=d['valuation'];u,t=(d['regions'][r] for r in ('US','TW'));latest=v['latest'] or {};gen=d['generated'];timestamp=dt.datetime.fromisoformat(gen.replace('Z','+00:00')).astimezone(dt.timezone(dt.timedelta(hours=8))).strftime('%Y/%m/%d %H:%M:%S')
    kpis=[('美國景氣',state(u['state']),f"動能 {state(u['momentum'])} · 3M風險 {state(u['risk_3m'])}"),('台灣景氣',state(t['state']),f"動能 {state(t['momentum'])} · 3M風險 {state(t['risk_3m'])}"),('信用壓力代理',state(d['credit']['state']),'僅銀行逾期率，不是信用利差／情緒'),('台股估值',{'VERY_LOW':'極低','LOW':'偏低','FAIR':'合理','HIGH':'偏高','VERY_HIGH':'極高','UNKNOWN':'未知'}[v['valuation']],('月資料 '+latest.get('month','')) if latest else '缺少同月資料')]
    if a:
        alloc=f'<div class="alloc"><div class="donut" style="background:conic-gradient(#24658e 0 {a["stock"]}%,#58a293 {a["stock"]}% {a["stock"]+a["bond"]}%,#a7b4c0 0)"><b>{a["stock"]}%<small>股票參考</small></b></div><div class="alloclist">'+''.join(f'<div><i class="dot" style="background:{c}"></i>{n}<b>{a[k]}%</b></div>' for k,n,c in [('stock','股票','#24658e'),('bond','債券','#58a293'),('cash','現金','#a7b4c0')])+f'</div></div><p class="muted">基準 {a["base_stock"]}% · 估值調整 {a["applied_valuation_adjustment"]:+d} pp · 最終差異 {a["net_stock_change"]:+d} pp</p>'
    else:alloc='<div class="empty">核心資料或報告 QA 不足，暫不提供新比例。</div>'
    notes=''.join('<li>'+E(x)+'</li>' for x in d['limitations'])
    reasons=''.join('<li>'+E(x)+'</li>' for x in d['reasons'])
    evidence=[]
    for region,x in [('美國',u),('台灣',t)]:
        for sign,items in [('正向',x['positive_evidence']),('負向',x['negative_evidence'])]:
            for p in items:evidence.append(f'<tr><td>{region}</td><td>{E(p["name"])}</td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>{E(p["date"])}／{E(p["mode"])}</td><td>{sign}</td></tr>')
    for p in d['credit']['metrics']+d['inflation']['metrics']:evidence.append(f'<tr><td>代理</td><td>{E(p["id"])}</td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>{E(p["date"] or "未知")}</td><td>比較差 {fmt(p["delta"])}</td></tr>')
    vals=''.join(f'<div><small>{name}</small><b>{value}</b></div>' for name,value in [('估值配對月末指數',fmt(latest.get('index'))),('市場本益比',fmt(latest.get('pe'))+' 倍' if latest else '—'),('歷史百分位',fmt(latest.get('rank'),1)+'%' if v['status']=='VALID' else '未知')])
    band=''
    if latest.get('bands'):
        band='<p class="sub">本期參考估值線（不是目標價）：'+ ' · '.join(f'P{q} {fmt(x,0)}' for q,x in zip((10,30,50,70,90),latest['bands']))+'</p>'
    warning='<div class="warn">估值資料目前不可用於配置：'+E('；'.join(v['reasons']))+'</div>' if v['status']!='VALID' else ''
    diag=v.get('diagnostics',{});cross=v.get('crosscheck',{})
    source_details='<details><summary>估值資料來源與歷史覆蓋</summary><p>'+E(diag.get('history_gate',''))+'</p><table><thead><tr><th>來源</th><th>狀態</th><th>月份範圍</th><th>筆數</th></tr></thead><tbody>'+''.join(f'<tr><td>{E(k)}</td><td>{E(x["state"])}</td><td>{E(x["first"] or "—")}～{E(x["last"] or "—")}</td><td>{x["count"]}</td></tr><tr><td colspan="4">{E((x.get("query_mode") or "")+" "+(x.get("error") or "")+" "+(x.get("full_table_error") or "")+" "+(x.get("pagination_note") or "")+" "+(x.get("metadata_error") or "")+" "+(x.get("seed_error") or ""))}</td></tr>' for k,x in sorted(diag.items()) if isinstance(x,dict))+'</tbody></table><p>'+E('；'.join(f'{k}: {x["overlap"]} 個重疊月，{len(x["mismatches"])} 個不符，{x["status"]}' for k,x in sorted(cross.items())))+'</p></details>'
    # Live controls hidden until current health+decision snapshot verification. Never replay action offline.
    js='''<script>(async()=>{const el=document.getElementById('snapshot-status');try{if(!navigator.onLine)throw Error('offline');let [h,d]=await Promise.all(['data/health.json','data/investment_decision.json'].map(async p=>{let r=await fetch(p,{cache:'no-store'});if(!r.ok||r.headers.get('X-Macro-Offline')==='1')throw Error('offline');return r.json()}));let g=document.body.dataset.generated,age=Date.now()-Date.parse(g);if(h.generated!==g||d.generated!==g||h.patch!=='16.1g'||d.patch!=='16.1g'||h.investment_decision_summary?.status==='FAIL'||!Number.isFinite(age)||age>86400000||age< -300000)throw Error('stale');document.querySelectorAll('.live').forEach(n=>n.hidden=false);let archive=h.archive_receipt?.status;el.textContent='本次發布快照已確認 · 非即時交易訊號'+(archive==='VERIFIED_REMOTE_COMMIT'?'':' · 長期封存尚未確認');el.className=archive==='VERIFIED_REMOTE_COMMIT'?'sub ok':'sub';}catch(e){el.textContent='離線、快照逾期或版本不一致：暫不顯示新配置；請重新連線更新。';el.className='warn';}if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});})();</script>'''
    return f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Macro Research｜資產配置決策中心</title><link rel="manifest" href="manifest.webmanifest"><style>{CSS+CYCLE_CSS}</style></head><body data-generated="{E(gen)}"><header><nav><strong>MACRO RESEARCH <small>V16.1g</small></strong><a href="research.html?country=US#overview">美國研究</a><a href="research.html?country=TW#overview">台灣研究</a><a href="research_report.html">完整報告</a><a href="release_acceptance.html">驗收中心</a></nav></header><main><h1>資產配置決策中心</h1><p class="sub">更新 {timestamp}（台灣時間）｜統一研究策略・非個人化投資建議</p><div id="snapshot-status" class="warn">正在確認發布快照，尚不顯示配置。</div><noscript><p class="warn">需啟用 JavaScript 以確認資料時效；不顯示配置。</p></noscript><div class="top live" hidden><section class="hero"><div class="eyebrow">市場策略 / MARKET OUTLOOK</div><h2>{E(d['action'])}</h2><p>{E(d['regime_label'])} · 美國 {E(state(u['state']))}／台灣 {E(state(t['state']))} · 通膨方向 {E(state(d['inflation']['state']))}</p><p class="muted" style="margin-top:10px">研究規則，尚無獨立投資報酬驗證；非交易指令。</p></section><section><div class="eyebrow">參考資產配置 / ALLOCATION</div><h2>股票・債券・現金</h2>{alloc}</section></div><div class="kpis">{cycle_card('美國',u,d.get('regime','UNKNOWN'))}{cycle_card('台灣',t,d.get('regime','UNKNOWN'))}{''.join(f'<div class="kpi"><small>{E(n)}</small><b>{E(s)}</b><small>{E(desc)}</small></div>' for n,s,desc in kpis[2:])}</div><section><div class="eyebrow">TAIEX VALUATION</div><h2>台灣加權指數本益比河流圖</h2><p class="sub">月資料 · 最近配對 {E(latest.get('month','無'))} · 公告日期 {E(latest.get('announced') or '未提供')} · 資料可確認日 {E(latest.get('available_on','無'))} · 前120個月有效樣本 {E(latest.get('prior_paired_count',0))} 筆同月配對</p>{daily_panel(v)}<p class="sub">估值來源：{E('Goodinfo!（獨立口徑）' if v.get('active_source')=='GOODINFO' else '官方 FSC／DGBAS')}</p><h3 style="margin-top:16px">月度估值（與每日收盤分開）</h3><div class="valnums">{vals}</div>{warning}{vr.render(v,gen)}{band}{source_details}<p class="muted">市場本益比依目前選定來源計算，兩種口徑不混接；同月月末指數 ÷ 本益比得隱含指數盈餘。歷史帶使用當月以前120個月本益比分位（至少108筆同月配對且最近12月連續），修訂資料非真正時點回測。每日收盤僅供展示及來源核對；配置仍依完整月度估值。資料：<a href="https://data.gov.tw/dataset/104039">證期局 t24</a> · <a href="https://data.gov.tw/dataset/103937">t36 備援</a> · <a href="https://data.gov.tw/dataset/104142">t30</a> · <a href="https://nstatdb.dgbas.gov.tw/dgbasAll/webMain.aspx?sys=210&amp;funid=A110401010">主計總處本益比</a> · <a href="https://nstatdb.dgbas.gov.tw/dgbasAll/webMain.aspx?sys=210&amp;funid=A110501010">股價指數</a> · <a href="https://data.gov.tw/license">政府資料開放授權條款第1版</a>。</p></section><div class="split" style="margin-top:14px"><section><h2>為什麼這樣配置？</h2><ul class="live" hidden>{reasons}</ul><details><summary>展開主要數據與反向證據</summary><table><thead><tr><th>區域</th><th>指標</th><th>數值</th><th>日期／口徑</th><th>訊號</th></tr></thead><tbody>{''.join(evidence)}</tbody></table></details></section><section><h2>什麼時候調整？</h2><h3 class="ok">增加持股的觀察條件</h3><p>{E(d['triggers']['increase'])}</p><h3 class="negative" style="margin-top:12px">降低持股的觀察條件</h3><p>{E(d['triggers']['decrease'])}</p><p class="muted">條件未必互斥，不是預測機率；缺少關鍵資料時禁止強力買賣訊號。</p></section></div><section style="margin-top:14px"><h2>重要限制</h2><ul>{notes}</ul><details><summary>資料與驗收</summary><div class="links"><a href="data/investment_decision.json">配置證據 JSON</a><a href="data/investment_decision_qa.json">配置 QA</a><a href="verification_bundle.zip" download>完整驗收 ZIP</a><a href="data/archive_receipt.json">封存確認</a></div></details></section><footer>Macro Research · {E(d['policy'])} · 正式模型 K2 維持不變。所有數字是發布快照，不提供個人持股或風險偏好輸入。</footer></main>{js}</body></html>'''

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
    for name,obj in [('taiex_valuation_inputs',doc),('investment_decision',result),('investment_decision_qa',qa)]: (data/(name+'.json')).write_bytes(ide.encode(obj))
    return qa
