"""Standalone responsive homepage; deterministic HTML and SVG, no external scripts or CDN."""
import datetime as dt,html,shutil,math
from pathlib import Path
import investment_decision as ide
import taiex_valuation as tv
import valuation_river as vr
E=lambda x:html.escape(str(x),quote=True)
STATES={'EXPANSION':'擴張','RECOVERY':'復甦','CONTRACTION':'收縮','SLOWDOWN':'放緩','TRANSITION':'轉折未明','INSUFFICIENT':'資料不足','IMPROVING':'改善','DETERIORATING':'惡化','MIXED':'訊號分歧','LOW':'低','HIGH':'高','UNKNOWN':'未知','STRESS':'逾期壓力上升','EASING':'逾期壓力緩和','LIMITED':'未觸發逾期壓力門檻','RISING':'升溫','FALLING':'降溫','STABLE':'相對平穩','VERY_LOW':'極低','FAIR':'合理','VERY_HIGH':'極高','NO_OBSERVED_ALERT':'未觀察到衝擊警示','ALERT':'衝擊警示','OBSERVED_ALERT':'衝擊警示'}
def state(x):return STATES.get(x,x or '未知')
def fmt(v,n=2):return f'{v:,.{n}f}' if ide.number(v) else '—'

def plain_chart(rows,key,date_key,label):
    if not rows:return '<div class="empty">尚無可繪製的指數資料</div>'
    rows=rows[-120:];W,H=900,220;L,R,T,B=75,24,15,40
    dates=[dt.date.fromisoformat(r[date_key]+('-01' if date_key=='month' else '')) for r in rows];n=[r[key] for r in rows];lo=min(n);hi=max(n);pad=max((hi-lo)*.12,hi*.005,1);lo=max(0,lo-pad);hi+=pad
    X=lambda i:L+(dates[i]-dates[0]).days/max(1,(dates[-1]-dates[0]).days)*(W-L-R) if len(n)>1 else W/2
    Y=lambda y:T+(hi-y)/(hi-lo)*(H-T-B)
    o=[f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(label)}">']
    for i in range(5):
        y=lo+(hi-lo)*i/4;yp=Y(y);o.append(f'<path d="M{L} {yp:.2f} H{W-R}" stroke="#36506c" stroke-dasharray="3 4" opacity=".4"/><text x="{L-8}" y="{yp+4:.2f}" text-anchor="end" font-size="12" fill="#8aa3bb">{y:,.0f}</text>')
    for i in range(1,len(rows)):
        if date_key=='month' and tv.ordinal(rows[i][date_key])-tv.ordinal(rows[i-1][date_key])!=1:continue
        if date_key=='date' and (dates[i]-dates[i-1]).days>7:continue
        o.append(f'<path d="M{X(i-1):.2f} {Y(n[i-1]):.2f} L{X(i):.2f} {Y(n[i]):.2f}" stroke="#57b6ff" stroke-width="2.8" fill="none"/>')
    for i,r in enumerate(rows):
        o.append(f'<circle cx="{X(i):.2f}" cy="{Y(n[i]):.2f}" r="3" fill="#7ee6ff"><title>{E(r[date_key])}｜{fmt(n[i])}</title></circle>')
        if i%max(1,math.ceil(len(rows)/7))==0 or i==len(rows)-1:o.append(f'<text x="{X(i):.2f}" y="{H-15}" text-anchor="middle" font-size="12" fill="#8aa3bb">{E(r[date_key])}</text>')
    return ''.join(o)+'</svg>'

def daily_panel(v):
    d=v.get('daily_index',{});last=d.get('latest');status=d.get('status');date=last['date'] if last else '—'
    label={'TODAY_CLOSE':'當日收盤指數','LATEST_CLOSE':'最近可取得交易日收盤指數','STALE':'舊資料｜最近可取得收盤指數','UNAVAILABLE':'最新收盤指數尚未取得'}.get(status,'最新收盤指數尚未取得')
    chart=f'<details class="subpanel"><summary>最近月份每日收盤走勢</summary><div class="chart">{plain_chart(d.get("rows",[]),"close","date","每日收盤指數")}</div></details>' if last else ''
    return f'<div class="glass-card market-live"><div><small>{label}</small><b>{fmt(last["close"] if last else None)}</b><p class="metric-date">交易日期 {E(date)}</p></div><div><small>資料來源</small><p><a href="https://data.gov.tw/dataset/11755">臺灣證券交易所（每日盤後）</a></p><p class="sub">{E(d.get("error") or "依發布排程更新；非盤中即時行情")}</p></div></div>{chart}'

CSS='''
*{box-sizing:border-box}
:root{
  --bg:#07111d;--bg2:#0b1a2b;--surface:rgba(15,28,44,.84);--surface2:rgba(18,34,54,.92);--line:rgba(130,170,210,.16);
  --text:#e8f3ff;--muted:#91a9c2;--accent:#6fe6ff;--accent2:#7f7bff;--good:#67ffcb;--warn:#f8c67c;--bad:#ff8f8f;
  --glow:0 0 0 1px rgba(124,220,255,.08),0 18px 40px rgba(0,0,0,.32);--radius:18px;
}
html{scroll-behavior:smooth}
body{margin:0;color:var(--text);font:14px/1.65 system-ui,-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif;background:radial-gradient(circle at 15% 20%,#10314d 0,#07111d 42%),linear-gradient(180deg,#07111d,#091524 45%,#0b1625);min-height:100vh}
body::before,body::after{content:"";position:fixed;inset:auto auto 0 0;pointer-events:none;z-index:-1}
body::before{width:38vw;height:38vw;left:-10vw;top:-8vw;border-radius:50%;background:radial-gradient(circle,#1f6ea455,transparent 65%);filter:blur(8px)}
body::after{width:28vw;height:28vw;right:-8vw;top:10vh;border-radius:50%;background:radial-gradient(circle,#7f7bff30,transparent 68%);filter:blur(10px)}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
button,input,select{font:inherit}
.app{display:grid;grid-template-columns:280px minmax(0,1fr);min-height:100vh}
.sidebar{position:sticky;top:0;height:100vh;padding:22px 18px 20px;background:linear-gradient(180deg,#0b1627,#09121f 55%,#08111d);border-right:1px solid rgba(123,154,185,.12);display:flex;flex-direction:column;gap:18px}
.brand{display:flex;gap:14px;align-items:center;padding:8px 10px 14px;border-bottom:1px solid rgba(255,255,255,.08)}
.brand-badge{width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,#53c0ff,#7068ff);box-shadow:0 12px 35px rgba(80,138,255,.35);display:grid;place-items:center;font-weight:800;color:#fff}
.brand h1{margin:0;font-size:18px;line-height:1.2;letter-spacing:.02em}
.brand p{margin:2px 0 0;color:var(--muted);font-size:11px;letter-spacing:.08em}
.nav-group{display:grid;gap:5px}
.nav-title{font-size:10px;letter-spacing:.18em;color:#7f93ab;padding:0 10px;text-transform:uppercase}
.nav-group a,.nav-group button{display:flex;align-items:center;gap:12px;width:100%;padding:11px 12px;border-radius:12px;color:#bed1e4;background:transparent;border:1px solid transparent;text-align:left;cursor:pointer}
.nav-group a:hover,.nav-group button:hover,.nav-group a.active,.nav-group button.active{background:linear-gradient(180deg,rgba(97,176,255,.16),rgba(111,230,255,.06));border-color:rgba(111,230,255,.16);text-decoration:none;color:#f5fbff}
.nav-ico{width:20px;text-align:center;color:#7ed8ff;font-size:13px;flex:none}
.sidebar-foot{margin-top:auto;padding:12px 10px;border-top:1px solid rgba(255,255,255,.08);color:var(--muted);font-size:12px}
.content{padding:22px 26px 44px;max-width:1800px}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:18px}
.topbar .heading small{display:block;color:#7da0bf;letter-spacing:.18em;font-weight:700;font-size:11px;text-transform:uppercase}
.topbar .heading h2{margin:3px 0 0;font-size:34px;line-height:1.12;letter-spacing:-.04em}
.topbar .heading p{margin:8px 0 0;color:var(--muted)}
.top-actions{display:flex;gap:10px;flex-wrap:wrap}
.pill,.top-actions a,.top-actions button,.toolbar-btn{display:inline-flex;align-items:center;gap:8px;padding:10px 14px;border-radius:12px;background:rgba(255,255,255,.03);border:1px solid var(--line);color:var(--text);box-shadow:var(--glow)}
.top-actions a:hover,.top-actions button:hover,.toolbar-btn:hover{text-decoration:none;border-color:rgba(111,230,255,.28)}
#snapshot-status{margin:0}
#snapshot-status.ok{color:#bbfff0;background:rgba(55,130,108,.2);border:1px solid rgba(103,255,203,.22);padding:10px 14px;border-radius:12px;box-shadow:var(--glow)}
#snapshot-status.warn{color:#ffd7a6;background:rgba(116,77,25,.28);border:1px solid rgba(248,198,124,.18);padding:10px 14px;border-radius:12px;box-shadow:var(--glow)}
.grid{display:grid;gap:16px}
.hero-grid{grid-template-columns:1.18fr 1fr 370px;align-items:stretch}
.glass-card,.section{background:linear-gradient(180deg,rgba(17,30,47,.88),rgba(12,22,36,.92));border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--glow);min-width:0}
.hero{padding:24px;position:relative;overflow:hidden}
.hero::after{content:"";position:absolute;inset:auto -18% -35% auto;width:260px;height:260px;border-radius:50%;background:radial-gradient(circle,rgba(111,230,255,.18),transparent 66%)}
.eyebrow{font-size:11px;letter-spacing:.18em;color:#8fb6d7;font-weight:700;text-transform:uppercase}
.hero h3{font-size:30px;line-height:1.2;margin:12px 0 10px;letter-spacing:-.04em;max-width:15ch}
.hero p{color:#c8d8e9;margin:0 0 8px}
.hero .muted{color:var(--muted)}
.strategy-strip{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:16px}
.strip-box{padding:12px;border-radius:14px;background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.06)}
.strip-box small{color:#7da0bf;display:block}
.strip-box b{display:block;font-size:18px;margin-top:4px}
.alloc-panel{padding:22px}
.alloc-panel h3{margin:6px 0 12px;font-size:21px}
.alloc-row{display:grid;grid-template-columns:126px minmax(0,1fr);gap:18px;align-items:center}
.donut{width:126px;height:126px;border-radius:50%;display:grid;place-items:center;position:relative;box-shadow:inset 0 0 0 1px rgba(255,255,255,.08),0 18px 40px rgba(0,0,0,.18)}
.donut::after{content:"";position:absolute;inset:18px;border-radius:50%;background:#08131f;border:1px solid rgba(255,255,255,.06);box-shadow:inset 0 0 18px rgba(0,0,0,.22)}
.donut b{position:relative;z-index:1;font-size:34px;line-height:1;text-align:center}
.donut b small{display:block;font-size:11px;color:var(--muted);font-weight:600;letter-spacing:.08em;margin-top:6px}
.alloc-list{display:grid;gap:8px}
.alloc-item{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:9px 12px;border-radius:12px;background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.06)}
.alloc-item strong{font-size:22px}
.dot{width:12px;height:12px;border-radius:4px}
.alloc-foot{margin-top:12px;color:var(--muted);font-size:12px}
.orbit-panel{padding:18px;display:flex;flex-direction:column}
.orbit-panel h3{margin:4px 0 10px;font-size:18px}
.orbit{position:relative;min-height:220px;border-radius:16px;background:radial-gradient(circle at 50% 40%,rgba(108,208,255,.12),rgba(14,25,39,.3) 35%,rgba(12,22,36,.8));border:1px solid rgba(255,255,255,.05);overflow:hidden}
.orbit .ring{position:absolute;border:1px solid rgba(162,220,255,.22);border-radius:50%;left:50%;top:50%;transform:translate(-50%,-50%)}
.orbit .r1{width:72%;height:72%}.orbit .r2{width:56%;height:56%;transform:translate(-50%,-50%) rotate(58deg)}.orbit .r3{width:62%;height:38%;transform:translate(-50%,-50%) rotate(-24deg)}
.orbit .hub{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:54px;height:54px;border-radius:50%;background:radial-gradient(circle,#baf8ff,#3bd5ff 55%,#165377);box-shadow:0 0 34px rgba(63,213,255,.4)}
.orbit .node{position:absolute;padding:6px 10px;border-radius:999px;background:rgba(12,22,36,.86);border:1px solid rgba(255,255,255,.09);color:#eaf7ff;font-size:11px;white-space:nowrap;box-shadow:var(--glow)}
.orbit .n1{left:14%;top:52%}.orbit .n2{left:42%;top:18%}.orbit .n3{right:14%;top:42%}.orbit .n4{left:46%;bottom:13%}
.orbit-note{color:var(--muted);font-size:12px;margin-top:12px}
.metric-grid{grid-template-columns:repeat(4,minmax(0,1fr));margin-top:16px}
.metric-card{padding:16px;border-radius:16px;background:linear-gradient(180deg,rgba(19,35,56,.88),rgba(15,27,42,.82));border:1px solid rgba(130,170,210,.12);box-shadow:var(--glow);position:relative;overflow:hidden}
.metric-card::after{content:"";position:absolute;right:-28px;bottom:-28px;width:100px;height:100px;border-radius:50%;background:radial-gradient(circle,rgba(111,230,255,.12),transparent 70%)}
.metric-card small{display:block;color:#8fb6d7}
.metric-card b{display:block;font-size:28px;line-height:1.05;margin:8px 0 6px;letter-spacing:-.04em;overflow-wrap:anywhere}
.metric-card .desc{color:var(--muted);font-size:12px}
.module-grid{grid-template-columns:1.22fr 1fr;align-items:start}
.section{padding:20px}
.section h3{margin:4px 0 12px;font-size:22px;letter-spacing:-.02em}
.section .sub{color:var(--muted)}
.mission-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:14px}
.mission-card{padding:14px;border-radius:14px;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06)}
.mission-card small{display:block;color:#8fb6d7}.mission-card b{display:block;font-size:18px;margin:6px 0}
.market-live{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding:16px;margin-top:12px}
.market-live b{display:block;font-size:34px;line-height:1.05;margin-top:8px}
.metric-date{font-size:12px;color:var(--muted);margin-top:6px}
.val-hero{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}
.val-stat{padding:15px;border-radius:14px;background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.06)}
.val-stat small{display:block;color:#8fb6d7}.val-stat b{display:block;font-size:30px;margin-top:6px;overflow-wrap:anywhere}
.subpanel{margin-top:14px}.subpanel summary{cursor:pointer;color:#dceeff;font-weight:700}
.warn-box{border-left:3px solid var(--warn);background:rgba(118,80,31,.22);color:#ffd7a6;padding:12px 14px;border-radius:8px;margin:12px 0}
.chart-wrap{margin-top:14px;padding:14px;border-radius:16px;background:rgba(255,255,255,.025);border:1px solid rgba(255,255,255,.06);overflow:hidden}
.chart{overflow-x:auto}
.chart svg{display:block;width:100%;height:auto;min-width:560px}
.workspace-toolbar{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 14px}
.workspace-toolbar button,.workspace-toolbar a{padding:11px 14px;border-radius:12px;border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.04);color:var(--text);cursor:pointer;box-shadow:var(--glow)}
.workspace-toolbar button.active,.workspace-toolbar a.active{background:linear-gradient(180deg,rgba(101,199,255,.2),rgba(127,123,255,.14));border-color:rgba(111,230,255,.22)}
.workspace-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:14px}
.workspace-card{padding:14px;border-radius:14px;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06)}
.workspace-card strong{display:block;font-size:16px;margin:5px 0}.workspace-card p{margin:0;color:var(--muted);font-size:12px}
.workspace-frame{width:100%;min-height:720px;border:1px solid rgba(255,255,255,.08);border-radius:16px;background:#07111d;box-shadow:var(--glow)}
.workspace-empty{padding:18px;border-radius:16px;background:rgba(255,255,255,.03);border:1px dashed rgba(255,255,255,.12);color:var(--muted)}
.signal-grid{grid-template-columns:1fr 1fr}
.signal-list,.limit-list{padding-left:18px;margin:10px 0 0}
.signal-list li,.limit-list li{margin:6px 0}
.tablewrap{overflow:auto;margin-top:14px}
table{width:100%;border-collapse:collapse;min-width:760px}th,td{padding:10px 9px;border-bottom:1px solid rgba(255,255,255,.08);text-align:left;vertical-align:top}th{color:#86a2bc;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.08em}
.links{display:flex;gap:12px;flex-wrap:wrap;margin-top:12px}
.links a{padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}
.footer{padding:18px 0 6px;color:var(--muted);font-size:12px}
.live[hidden]{display:none!important}
@media(max-width:1280px){.hero-grid{grid-template-columns:1fr 1fr}.orbit-panel{grid-column:1/-1}.metric-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.workspace-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:1024px){.app{grid-template-columns:1fr}.sidebar{position:static;height:auto;padding-bottom:14px}.content{padding:18px}.module-grid,.signal-grid,.hero-grid{grid-template-columns:1fr}.market-live,.val-hero{grid-template-columns:1fr 1fr}.workspace-frame{min-height:620px}}
@media(max-width:680px){.topbar .heading h2{font-size:28px}.metric-grid,.workspace-grid,.mission-grid,.val-hero,.market-live{grid-template-columns:1fr}.alloc-row{grid-template-columns:1fr;justify-items:start}.donut{margin-bottom:8px}.workspace-frame{min-height:520px}.chart svg{min-width:480px}}
'''

def render(d):
    a=d['allocation'];v=d['valuation'];u,t=(d['regions'][r] for r in ('US','TW'));latest=v['latest'] or {};gen=d['generated'];timestamp=dt.datetime.fromisoformat(gen.replace('Z','+00:00')).astimezone(dt.timezone(dt.timedelta(hours=8))).strftime('%Y/%m/%d %H:%M:%S')
    kpis=[('美國景氣',state(u['state']),f"動能 {state(u['momentum'])} · 3M風險 {state(u['risk_3m'])}"),('台灣景氣',state(t['state']),f"動能 {state(t['momentum'])} · 3M風險 {state(t['risk_3m'])}"),('信用壓力代理',state(d['credit']['state']),'僅銀行逾期率，不是信用利差／情緒'),('台股估值',{'VERY_LOW':'極低','LOW':'偏低','FAIR':'合理','HIGH':'偏高','VERY_HIGH':'極高','UNKNOWN':'未知'}[v['valuation']],('月資料 '+latest.get('month','')) if latest else '缺少同月資料')]
    if a:
        donut_style=f'background:conic-gradient(#57b6ff 0 {a["stock"]}%,#67ffcb {a["stock"]}% {a["stock"]+a["bond"]}%,#7f92a8 0)'
        alloc=f'<div class="alloc-row"><div class="donut" style="{donut_style}"><b>{a["stock"]}%<small>股票參考</small></b></div><div class="alloc-list">'+''.join(f'<div class="alloc-item"><i class="dot" style="background:{c}"></i><span>{n}</span><strong>{a[k]}%</strong></div>' for k,n,c in [('stock','股票','#57b6ff'),('bond','債券','#67ffcb'),('cash','現金','#7f92a8')])+'</div></div>'+f'<p class="alloc-foot">基準 {a["base_stock"]}% · 估值調整 {a["applied_valuation_adjustment"]:+d} pp · 最終差異 {a["net_stock_change"]:+d} pp</p>'
    else:alloc='<div class="workspace-empty">核心資料或報告 QA 不足，暫不提供新比例。</div>'
    notes=''.join('<li>'+E(x)+'</li>' for x in d['limitations'])
    reasons=''.join('<li>'+E(x)+'</li>' for x in d['reasons'])
    evidence=[]
    for region,x in [('美國',u),('台灣',t)]:
        for sign,items in [('正向',x['positive_evidence']),('負向',x['negative_evidence'])]:
            for p in items:evidence.append(f'<tr><td>{region}</td><td>{E(p["name"])}<div class="sub">{E(p["mode"])} · {E(p["date"])} </div></td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>{sign}</td></tr>')
    for p in d['credit']['metrics']+d['inflation']['metrics']:evidence.append(f'<tr><td>代理</td><td>{E(p["id"])}<div class="sub">{E(p["date"] or "未知")}</div></td><td>{fmt(p["value"])} {E(p["unit"])}</td><td>比較差 {fmt(p["delta"])}</td></tr>')
    vals=''.join(f'<div class="val-stat"><small>{name}</small><b>{value}</b></div>' for name,value in [('估值配對月末指數',fmt(latest.get('index'))),('市場本益比',fmt(latest.get('pe'))+' 倍' if latest else '—'),('歷史百分位',fmt(latest.get('rank'),1)+'%' if v['status']=='VALID' else '未知')])
    band=''
    if latest.get('bands'):
        band='<p class="sub">本期參考估值線：'+ ' · '.join(f'P{q} {fmt(x,0)}' for q,x in zip((10,30,50,70,90),latest['bands']))+'（不是目標價）</p>'
    warning='<div class="warn-box">估值資料目前不可用於配置：'+E('；'.join(v['reasons']))+'</div>' if v['status']!='VALID' else ''
    diag=v.get('diagnostics',{});cross=v.get('crosscheck',{})
    source_details='<details class="subpanel"><summary>估值資料來源與歷史覆蓋</summary><p class="sub">'+E(diag.get('history_gate',''))+'</p><div class="tablewrap"><table><thead><tr><th>來源</th><th>狀態</th><th>月份範圍</th><th>筆數</th></tr></thead><tbody>'+''.join(f'<tr><td>{E(k)}</td><td>{E(x["state"])}</td><td>{E(x["first"] or "—")}～{E(x["last"] or "—")}</td><td>{x["count"]}</td></tr><tr><td colspan="4">{E((x.get("query_mode") or "")+" "+(x.get("error") or "")+" "+(x.get("full_table_error") or "")+" "+(x.get("pagination_note") or "")+" "+(x.get("seed_error") or ""))}</td></tr>' for k,x in sorted(diag.items()) if isinstance(x,dict))+'</tbody></table></div><p class="sub">'+E('；'.join(f'{k}: {x["overlap"]} 個重疊月，{len(x["mismatches"])} 個不符，{x["status"]}' for k,x in sorted(cross.items())))+'</p></details>'
    workspace_cards=''.join([
        '<div class="workspace-card"><small>US Research</small><strong>美國總經研究</strong><p>保留原有經濟週期、風險與景氣解釋頁面。</p></div>',
        '<div class="workspace-card"><small>TW Research</small><strong>台灣總經研究</strong><p>集中查看台灣景氣、出口、生產與配置脈絡。</p></div>',
        '<div class="workspace-card"><small>Research Report</small><strong>完整研究報告</strong><p>將策略結論、證據與限制整合於單一報告。</p></div>',
        '<div class="workspace-card"><small>Release QA</small><strong>驗收與封存中心</strong><p>核對發布快照、驗收結果與封存狀態。</p></div>'
    ])
    # Live controls hidden until current health+decision snapshot verification. Never replay action offline.
    js='''<script>(async()=>{const el=document.getElementById('snapshot-status');
try{if(!navigator.onLine)throw Error('offline');let [h,d]=await Promise.all(['data/health.json','data/investment_decision.json'].map(async p=>{let r=await fetch(p,{cache:'no-store'});if(!r.ok||r.headers.get('X-Macro-Offline')==='1')throw Error('offline');return r.json()}));let g=document.body.dataset.generated,age=Date.now()-Date.parse(g);if(h.generated!==g||d.generated!==g||!/^16\.1/.test(h.patch||'')||!/^16\.1/.test(d.patch||'')||h.investment_decision_summary?.status==='FAIL'||!Number.isFinite(age)||age>86400000||age<-300000)throw Error('stale');document.querySelectorAll('.live').forEach(n=>n.hidden=false);let archive=h.archive_receipt?.status;el.textContent='本次發布快照已確認 · 非即時交易訊號'+(archive==='VERIFIED_REMOTE_COMMIT'?'':' · 長期封存尚未確認');el.className=archive==='VERIFIED_REMOTE_COMMIT'?'pill ok':'pill warn';}catch(e){el.textContent='離線、快照逾期或版本不一致：暫不顯示新配置；請重新連線更新。';el.className='pill warn';}
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
const tabs=[...document.querySelectorAll('[data-workspace]')],frame=document.getElementById('workspaceFrame'),empty=document.getElementById('workspaceEmpty');
function activate(mode,url){tabs.forEach(b=>b.classList.toggle('active',b.dataset.workspace===mode));if(mode==='home'){empty.hidden=false;frame.hidden=true;frame.removeAttribute('src');return;}empty.hidden=true;frame.hidden=false;if(frame.dataset.current!==url){frame.src=url;frame.dataset.current=url;}}
tabs.forEach(b=>b.addEventListener('click',()=>activate(b.dataset.workspace,b.dataset.url)));
activate('home','');
const map={'#command':'home','#workspace':'home','#valuation':'home','#signals':'home','#limits':'home'};document.querySelectorAll('.nav-group a[href^="#"]').forEach(a=>a.addEventListener('click',()=>{document.querySelectorAll('.nav-group a').forEach(x=>x.classList.remove('active'));a.classList.add('active');let m=map[a.getAttribute('href')]||a.dataset.workspace;if(m)activate(m,a.dataset.url||'');}));
})();</script>'''
    return f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Macro Research｜Spatial Investment Command Center</title><link rel="manifest" href="manifest.webmanifest"><style>{CSS}</style></head><body data-generated="{E(gen)}"><div class="app"><aside class="sidebar"><div class="brand"><div class="brand-badge">MR</div><div><h1>Macro Research</h1><p>SPATIAL INVESTMENT COMMAND</p></div></div><div class="nav-group"><div class="nav-title">Overview</div><a class="active" href="#command"><span class="nav-ico">◈</span>資產決策總覽</a><a href="#valuation"><span class="nav-ico">≈</span>台股估值河流圖</a><a href="#signals"><span class="nav-ico">◎</span>配置理由與訊號</a><a href="#workspace"><span class="nav-ico">▣</span>整合研究工作台</a><a href="#limits"><span class="nav-ico">△</span>限制與驗收</a></div><div class="nav-group"><div class="nav-title">Workspace</div><button type="button" data-workspace="us" data-url="research.html?country=US#overview"><span class="nav-ico">US</span>美國研究</button><button type="button" data-workspace="tw" data-url="research.html?country=TW#overview"><span class="nav-ico">TW</span>台灣研究</button><button type="button" data-workspace="report" data-url="research_report.html"><span class="nav-ico">RP</span>完整報告</button><button type="button" data-workspace="qa" data-url="release_acceptance.html"><span class="nav-ico">QA</span>驗收中心</button></div><div class="sidebar-foot">統一研究策略 · 非個人化投資建議<br>正式模型 K2 維持不變</div></aside><main class="content"><div class="topbar"><div class="heading"><small>3D-INSPIRED FINANCIAL ANALYTICS</small><h2>資產配置決策中心</h2><p>更新 {timestamp}（台灣時間）｜以現有研究資料直接給出結論與追蹤方向</p></div><div class="top-actions"><div id="snapshot-status" class="pill warn">正在確認發布快照，尚不顯示配置。</div><a href="verification_bundle.zip" download>下載驗收 ZIP</a></div></div><section id="command" class="grid hero-grid"><div class="glass-card hero"><div class="eyebrow">Market outlook</div><h3>{E(d['action'])}</h3><p>{E(d['regime_label'])} · 美國 {E(state(u['state']))}／台灣 {E(state(t['state']))} · 通膨方向 {E(state(d['inflation']['state']))}</p><p class="muted">研究規則，尚無獨立投資報酬驗證；首頁負責先給方向，細節留在下方工作台與研究頁。</p><div class="strategy-strip"><div class="strip-box"><small>策略基調</small><b>{E(d['action'])}</b></div><div class="strip-box"><small>信用壓力代理</small><b>{E(state(d['credit']['state']))}</b></div><div class="strip-box"><small>台股估值</small><b>{E({'VERY_LOW':'極低','LOW':'偏低','FAIR':'合理','HIGH':'偏高','VERY_HIGH':'極高','UNKNOWN':'未知'}[v['valuation']])}</b></div></div></div><div class="glass-card alloc-panel"><div class="eyebrow">Reference allocation</div><h3>股票・債券・現金</h3><div class="live" hidden>{alloc}</div><div class="workspace-empty" hidden={str(bool(a)).lower()}>需啟用 JavaScript 並通過發布快照檢查後才顯示新配置。</div></div><div class="glass-card orbit-panel"><div class="eyebrow">Integrated modules</div><h3>研究模組整合視圖</h3><div class="orbit"><div class="ring r1"></div><div class="ring r2"></div><div class="ring r3"></div><div class="hub"></div><div class="node n1">資產配置</div><div class="node n2">美國景氣</div><div class="node n3">台灣景氣</div><div class="node n4">驗收 QA</div></div><p class="orbit-note">將原本分散的研究連結整合進同一個工作台，下方可直接切換，不必反覆跳頁。</p></div></section><section class="grid metric-grid">{''.join(f'<div class="metric-card"><small>{E(n)}</small><b>{E(s)}</b><div class="desc">{E(desc)}</div></div>' for n,s,desc in kpis)}</section><section id="valuation" class="grid module-grid" style="margin-top:16px"><div class="section"><div class="eyebrow">TAIEX valuation</div><h3>台灣加權指數本益比河流圖</h3><p class="sub">月資料 · 最近配對 {E(latest.get('month','無'))} · 公告日期 {E(latest.get('announced') or '未提供')} · 資料可確認日 {E(latest.get('available_on','無'))} · 前120個月有效樣本 {E(latest.get('prior_paired_count',0))} 筆同月配對</p>{daily_panel(v)}<h3 style="margin-top:18px">月度估值（與每日收盤分開）</h3><div class="val-hero">{vals}</div>{warning}<div class="chart-wrap">{vr.render(v,gen)}</div>{band}{source_details}<p class="sub">上市市場本益比作為加權指數估值代理；同月月末指數 ÷ 本益比得隱含指數盈餘。歷史帶使用當月以前120個月本益比分位（至少108筆同月配對且最近12月連續）。每日收盤不參與月度本益比或配置計算。</p></div><div class="section"><div class="eyebrow">Quick mission board</div><h3>首頁直接看的三件事</h3><div class="mission-grid"><div class="mission-card"><small>01</small><b>現在該怎麼做？</b><p>先看首頁策略結論與股票／債券／現金比例，不必先讀完整報告。</p></div><div class="mission-card"><small>02</small><b>為什麼是這個結論？</b><p>用下方證據與工作台再回看美國、台灣景氣及市場估值脈絡。</p></div><div class="mission-card"><small>03</small><b>什麼情況要改策略？</b><p>直接看增加持股與降低持股條件，不必自己拆每個子指標。</p></div></div></div></section><section id="signals" class="grid signal-grid" style="margin-top:16px"><div class="section"><div class="eyebrow">Why this allocation</div><h3>為什麼這樣配置？</h3><ul class="signal-list live" hidden>{reasons}</ul><details class="subpanel"><summary>展開主要數據與代理證據</summary><div class="tablewrap"><table><thead><tr><th>區域</th><th>指標</th><th>數值</th><th>訊號</th></tr></thead><tbody>{''.join(evidence)}</tbody></table></div></details></div><div class="section"><div class="eyebrow">Trigger conditions</div><h3>什麼時候調整策略？</h3><h4 style="margin:0;color:var(--good)">增加持股的觀察條件</h4><p>{E(d['triggers']['increase'])}</p><h4 style="margin:14px 0 0;color:var(--bad)">降低持股的觀察條件</h4><p>{E(d['triggers']['decrease'])}</p><p class="sub">條件未必互斥，不是預測機率；缺少關鍵資料時禁止強力買賣訊號。</p></div></section><section id="workspace" class="section" style="margin-top:16px"><div class="eyebrow">Unified workspace</div><h3>整合研究工作台</h3><p class="sub">將原本分散的網頁連結整合在同一區塊內切換。想深入看美國、台灣、完整報告或驗收中心時，不必另外找入口。</p><div class="workspace-grid">{workspace_cards}</div><div class="workspace-toolbar"><button type="button" class="active" data-workspace="home">首頁總覽</button><button type="button" data-workspace="us" data-url="research.html?country=US#overview">美國研究</button><button type="button" data-workspace="tw" data-url="research.html?country=TW#overview">台灣研究</button><button type="button" data-workspace="report" data-url="research_report.html">完整報告</button><button type="button" data-workspace="qa" data-url="release_acceptance.html">驗收中心</button><a href="research.html?country=US#overview" target="_blank" rel="noopener">另開美國研究</a></div><div id="workspaceEmpty" class="workspace-empty">這裡會內嵌顯示你選取的研究頁面。先用上方按鈕切換，或維持在首頁總覽模式。</div><iframe id="workspaceFrame" class="workspace-frame" hidden loading="lazy" referrerpolicy="no-referrer"></iframe></section><section id="limits" class="section" style="margin-top:16px"><div class="eyebrow">Limits & QA</div><h3>重要限制與驗收</h3><ul class="limit-list">{notes}</ul><div class="links"><a href="data/investment_decision.json">配置證據 JSON</a><a href="data/investment_decision_qa.json">配置 QA</a><a href="data/archive_receipt.json">封存確認</a><a href="release_acceptance.html">發布驗收中心</a></div><div class="footer">Macro Research · {E(d['policy'])} · 所有數字為發布快照，不提供個人持股或風險偏好輸入。</div></section>{js}</main></div></body></html>'''

def publish(site,h,q,m,report,rqa,doc):
    site=Path(site);data=site/'data'
    result=ide.build(site,h,q,m,report,rqa,doc);qa=ide.audit(site,h,q,m,report,rqa,doc,result)
    if qa['status']=='FAIL':raise ValueError('investment decision QA failed: '+str(qa['errors']))
    shutil.copyfile(site/'index.html',site/'research.html')
    content=render(result).encode();(site/'index.html').write_bytes(content)
    qa['homepage_sha256']=ide.sha(content);qa['research_html_sha256']=ide.sha((site/'research.html').read_bytes())
    for name,obj in [('taiex_valuation_inputs',doc),('investment_decision',result),('investment_decision_qa',qa)]: (data/(name+'.json')).write_bytes(ide.encode(obj))
    return qa
