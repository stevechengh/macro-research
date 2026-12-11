"""Display-only river data. Monthly proxy is retrospective; daily proxy uses strictly
previously known month-pairs and stops after 75 days. Never feeds allocation.
Authorized Goodinfo observations remain a separate source; local imports display only.
"""
import datetime as dt, html, json
import taiex_valuation as tv

DEFAULT_MULTIPLES=(10,14,18,22,26,30)
FREQS=('DATE','WEEK','MONTH','QUAR','YEAR')

def build(v,asof):
    today=tv.local_day(asof)
    if v.get('active_source')=='GOODINFO':
        monthly=[{'date':tv.end(p['month']).isoformat(),'price':p['index'],'pe':p['pe'],'earnings':p['implied_earnings'],'band_pe':p['band_pe'],'basis':p['month'],'known_on':p['available_on'],'kind':'GOODINFO_MONTH'} for p in v['points']]
        # For daily percentiles use only completed preceding calendar months; current month excluded.
        daily=[]
        for r in v['goodinfo_daily']:
            o=tv.ordinal(r['date'][:7]);prior=[p for p in monthly if o-120<=tv.ordinal(p['date'][:7])<o];ords={tv.ordinal(p['date'][:7]) for p in prior}
            qs=[tv.quantile([p['pe'] for p in prior],q) for q in (.1,.3,.5,.7,.9)] if len(prior)>=108 and all(o-i in ords for i in range(1,13)) else None
            daily.append({'date':r['date'],'price':r['price'],'pe':r['pe'],'earnings':r['price']/r['pe'],'band_pe':qs,'basis':r['date'],'known_on':v['goodinfo_status'].get('retrieved_on'),'kind':'GOODINFO_DAILY'})
        last=v['daily_index'].get('latest');cur=daily[-1] if daily else None
        diag=v['goodinfo_status'];verified=cur and last and cur['date']==last['date'] and abs(cur['price']-last['close'])<=.02 and v['daily_index']['status'] in ('TODAY_CLOSE','LATEST_CLOSE') and diag['state']=='LIVE' and diag['retrieved_on']==today.isoformat() and not diag['price_mismatches']
        return {'schema_version':1,'as_of':today.isoformat(),'monthly':monthly,'daily':daily,'current_estimate':cur if verified else None,'multiples':list(DEFAULT_MULTIPLES),'scope':'Goodinfo observed values; separate methodology; historical revised data not PIT','source_conflict':bool(diag['price_mismatches']),'active_source':'GOODINFO','source_status':diag}
    monthly=[]
    conflict=any(x.get('mismatches') for x in v.get('crosscheck',{}).values()) or any('重疊數值不一致' in x for x in v.get('reasons',[]))
    for p in v.get('points',[]):
        day=tv.end(p['month']).isoformat()
        monthly.append({'date':day,'price':p['index'],'pe':p['pe'],'earnings':p['implied_earnings'],'band_pe':p['band_pe'],'basis':p['month'],'known_on':p['available_on'],'kind':'MONTHLY_OBSERVED'})
    # Monthly observed price points exist independently of PE; leave PE null for unmatched months.
    indexed={r['date']:r for r in monthly}
    month_rows=[indexed.get(tv.end(p['month']).isoformat(),{'date':tv.end(p['month']).isoformat(),'price':p['index'],'pe':None,'earnings':None,'band_pe':None,'basis':None,'known_on':None,'kind':'PRICE_ONLY'}) for p in v.get('index_history',[])]
    for r in monthly:
        if r['date'] not in {x['date'] for x in month_rows}:month_rows.append(r)
    month_rows.sort(key=lambda x:x['date'])
    # When different months have been acquired/revised on the same day, use the newest
    # observation that was actually available, not a future earnings value.
    ordered=sorted(monthly,key=lambda x:(x['known_on'],x['date']))
    daily=[];j=0;basis=None
    for r in v.get('daily_index',{}).get('rows',[]):
        d=r['date'];day=dt.date.fromisoformat(d)
        # Unknown intraday publication time -> conservatively use next trading day.
        while j<len(ordered) and ordered[j]['known_on']<d:
            candidate=ordered[j];j+=1
            if basis is None or candidate['date']>basis['date']:basis=candidate
        good=basis is not None and not conflict and 0<=(day-dt.date.fromisoformat(basis['date'])).days<=tv.MAX_AGE
        e=basis['earnings'] if good else None
        daily.append({'date':d,'price':r['close'],'pe':r['close']/e if e else None,'earnings':e,'band_pe':basis['band_pe'] if e else None,'basis':basis['basis'] if e else None,'known_on':basis['known_on'] if e else None,'kind':'DAILY_ESTIMATE' if e else 'PRICE_ONLY'})
    # Only report a current estimate if price and both latest monthly sources are timely.
    current=daily[-1] if daily else None
    latest=v.get('latest') or {}
    blocked=any('最新資料來源未成功更新' in s or '月份不一致' in s or '重疊數值不一致' in s for s in v.get('reasons',[]))
    if not current or not current['earnings'] or blocked or v.get('daily_index',{}).get('status') not in ('TODAY_CLOSE','LATEST_CLOSE') or current['basis']!=latest.get('month') or (today-tv.end(current['basis'])).days>tv.MAX_AGE:
        current=None
    return {'schema_version':1,'as_of':today.isoformat(),'monthly':month_rows,'daily':daily,'current_estimate':current,'multiples':list(DEFAULT_MULTIPLES),'scope':'monthly observed market P/E proxy; daily estimate from prior available monthly implied earnings; revised history not PIT; chart display only','source_conflict':conflict}

def audit(v,asof):
    d=build(v,asof);errors=[];pairs={p['month']:p for p in v.get('points',[])}
    for r in d['monthly']+d['daily']:
        if not r['earnings']:continue
        if r['kind']=='GOODINFO_DAILY':
            raw=next(x for x in v['goodinfo_daily'] if x['date']==r['date'])
            if r['price']!=raw['price'] or r['pe']!=raw['pe'] or not abs(r['earnings']-raw['price']/raw['pe'])<1e-8:errors.append('Goodinfo daily arithmetic mismatch '+r['date'])
            continue
        p=pairs[r['basis']]
        if abs(r['earnings']-p['index']/p['pe'])>1e-8 or abs(r['pe']-r['price']/r['earnings'])>1e-8:errors.append('river arithmetic mismatch '+r['date'])
        if r['kind']=='DAILY_ESTIMATE' and (r['known_on']>=r['date'] or (dt.date.fromisoformat(r['date'])-tv.end(r['basis'])).days>tv.MAX_AGE):errors.append('invalid daily estimate basis '+r['date'])
    monthly=d['monthly'];fixed=sum(bool(x['earnings']) for x in monthly);pct=sum(bool(x['band_pe']) for x in monthly);daily=sum(bool(x['earnings']) for x in d['daily'])
    span=sum(bool(a['earnings'] and b['earnings']) and tv.ordinal(b['date'][:7])-tv.ordinal(a['date'][:7])==1 for a,b in zip(monthly,monthly[1:]))
    return {'status':'FAIL' if errors else 'PASS' if span and not d['source_conflict'] else 'WARN','errors':errors,'monthly_rows':len(monthly),'monthly_fixed_points':fixed,'monthly_fixed_spans':span,'monthly_percentile_points':pct,'daily_rows':len(d['daily']),'daily_estimate_points':daily,'current_estimate_available':d['current_estimate'] is not None,'active_source':d.get('active_source','OFFICIAL'),'allocation_unchanged_by_display':True,'scope':'chart arithmetic and availability; does not verify official historical source coverage or investment performance'}

def aggregate(rows,freq):
    if freq not in FREQS:raise ValueError('frequency')
    def key(r):
        d=dt.date.fromisoformat(r['date'])
        if freq=='DATE':return r['date']
        if freq=='WEEK':return d.isocalendar()[:2]
        if freq=='MONTH':return d.year,d.month
        if freq=='QUAR':return d.year,(d.month-1)//3+1
        return d.year
    return list({key(r):r for r in sorted(rows,key=lambda x:x['date'])}.values())

def render(v,asof):
    data=build(v,asof);cur=data['current_estimate'];esc=html.escape
    good=data.get('active_source')=='GOODINFO'
    value=f'{cur["pe"]:.2f} 倍'+('（Goodinfo）' if good else '（估算）') if cur else '未知（無合格近期資料）'
    source_label='Goodinfo!（授權模式）' if good else '官方 FSC／DGBAS'
    g=v.get('goodinfo_status') or {};status_text=('Goodinfo 狀態 '+str(g.get('state','DISABLED'))+'；月資料 '+str(g.get('monthly_count',0))+' 筆，日資料 '+str(g.get('daily_count',0))+' 筆。'+str(g.get('monthly_error',''))+' '+str(g.get('daily_error','')))
    label='最近交易日 Goodinfo 本益比（非證交所官方本益比）' if good else '最近交易日推估本益比（非官方當日本益比）'
    detail=f'基準期間 {cur["basis"]}；資料可確認日 {cur["known_on"]}；交易日 {cur["date"]}' if cur else '缺少同交易日可核對資料，不顯示當日估值。'
    # JSON embedded as data; escaping prevents script termination by untrusted metadata.
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    if v.get('independent_policy')=='OFFICIAL_ONLY_V1':status_text='自主估值模式；不依賴 Goodinfo。已配對 '+str(len(v.get('points',[])))+' 個月；完整長期河流圖建庫目標至少180個月。歷史百分位與配置資格另依120個月視窗檢查。'
    links=''.join(f'<a target="_blank" rel="noopener noreferrer" href="https://goodinfo.tw/tw/ShowK_ChartFlow.asp?CHT_CAT={f}&amp;RPT_CAT=PER&amp;STOCK_ID=%E5%8A%A0%E6%AC%8A%E6%8C%87%E6%95%B8">{n}</a>' for f,n in zip(FREQS,('日線','週線','月線','季線','年線')))
    return f'''<div id="river-widget"><div class="valnums"><div><small>{esc(label)}</small><b id="river-estimate">{esc(value)}</b><p class="sub">{esc(detail)}</p></div></div>
    <p id="river-source-label" class="sub">目前圖表來源：{esc(source_label)}。{esc(status_text)}</p><div class="river-controls"><div><label for="river-freq">時間尺度</label><select id="river-freq"><option value="DATE">日線</option><option value="WEEK">週線</option><option value="MONTH" selected>月線</option><option value="QUAR">季線</option><option value="YEAR">年線</option></select></div><div><label for="river-range">範圍</label><select id="river-range"><option value="1">近1年</option><option value="3">近3年</option><option value="5" selected>近5年</option><option value="10">近10年</option><option value="all">全部</option></select></div><div><label for="river-mode">估值帶</label><select id="river-mode"><option value="fixed">固定本益比（6條線）</option><option value="percentile">歷史百分位（P10–P90）</option></select></div></div>
    <details id="river-settings"><summary>自訂6條固定本益比倍數</summary><div class="river-multiples">{''.join(f'<label>{i+1}<input aria-label="第{i+1}條本益比" type="number" min="0.1" max="500" step="0.1" value="{m}"></label>' for i,m in enumerate(DEFAULT_MULTIPLES))}<button type="button" id="river-reset">恢復預設</button></div><p class="muted">只改變圖表，不改變資產配置。</p></details>
    <p id="river-message" class="sub" role="status"></p><div id="river-plot" class="chart"><p>需啟用 JavaScript 繪圖。</p></div><p id="river-tip" class="sub" aria-live="polite">滑鼠移至指數點或使用鍵盤焦點查看數值。</p><div id="river-legend" class="legend"></div><p class="muted">固定倍率區間不等於歷史百分位。官方模式日／週線以有效月度盈餘代理推估；Goodinfo 授權模式日／週線使用其觀測值，固定估值線依公布至小數位的本益比重算，可能有四捨五入差異。月線日期為統計月月底；季／年線取最後可用月，可能未到期末。缺資料處留白。歷史修訂資料非真正時點回測。</p><details><summary>Goodinfo! 外部參考圖（獨立口徑）</summary><div class="links">{links}</div><p class="muted">新版僅保留外部參考連結，不從 Goodinfo 自動擷取或公開封存。</p></details><details><summary>本機匯入已獲准使用的估值 CSV（不公開）</summary><p class="muted">UTF-8，欄位 date,close,pe；日期 YYYY-MM-DD。月線檔使用已結束月份月底日期，日線檔使用交易日期。僅在本頁記憶體繪圖，不上傳、不保存、不調整配置；原始資料須合法取得。</p><label><input type="checkbox" id="river-local-permission"> 我確認有權使用此資料</label><div class="river-controls"><div><label>月線 CSV</label><input type="file" id="river-local-month" accept=".csv,text/csv"></div><div><label>日線 CSV</label><input type="file" id="river-local-day" accept=".csv,text/csv"></div></div><button type="button" id="river-local-load">匯入並繪圖</button> <button type="button" id="river-local-reset">清除／回到發布資料</button><p id="river-local-status" class="sub" role="status"></p></details></div><script id="river-data" type="application/json">{payload}</script><script>{JS}</script>'''

JS=r'''(()=>{
'use strict';const original=JSON.parse(document.getElementById('river-data').textContent);let D=original;const $=id=>document.getElementById(id),F=$('river-freq'),R=$('river-range'),M=$('river-mode'),S=$('river-settings'),inputs=[...S.querySelectorAll('input')],P=$('river-plot'),msg=$('river-message'),tip=$('river-tip'),legend=$('river-legend');
const colors=['#bad5e8','#c5e4d2','#e8e8ba','#f5d5a2','#edb1ac'],ns='http://www.w3.org/2000/svg';
const fmt=(x,n=2)=>Number.isFinite(x)?x.toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n}):'未知';
const day=s=>Date.parse(s+'T00:00:00Z'),parts=s=>s.split('-').map(Number);
function key(r,f){let [y,m,d]=parts(r.date);if(f==='DATE')return r.date;if(f==='WEEK'){let t=new Date(day(r.date));t.setUTCDate(t.getUTCDate()-((t.getUTCDay()+6)%7));return t.toISOString().slice(0,10)}if(f==='MONTH')return r.date.slice(0,7);if(f==='QUAR')return y+'Q'+Math.ceil(m/3);return String(y)}
function svg(tag,attrs,parent,text){let e=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(text!==undefined)e.textContent=text;if(parent)parent.append(e);return e}
function draw(){P.replaceChildren();legend.replaceChildren();tip.textContent='滑鼠移至指數點或使用鍵盤焦點查看數值。';let f=F.value,mode=M.value,muls=inputs.map(e=>Number(e.value));S.hidden=mode!=='fixed';if(mode==='fixed'&&!muls.every((x,i)=>Number.isFinite(x)&&x>=.1&&x<=500&&(i===0||x>muls[i-1]))){msg.textContent='本益比倍數須為0.1～500，且嚴格遞增。';return}
let source=(f==='DATE'||f==='WEEK')?D.daily:D.monthly,cut=new Date(day(D.as_of));if(R.value!=='all')cut.setUTCFullYear(cut.getUTCFullYear()-Number(R.value));let filtered=source.filter(r=>R.value==='all'||day(r.date)>=+cut),by=new Map();filtered.forEach(r=>by.set(key(r,f),r));let rows=[...by.values()];if(!rows.length){msg.textContent='此時間尺度與範圍沒有實際資料。請切換範圍或時間尺度。';return}
let bands=r=>r.earnings>0?(mode==='fixed'?muls:r.band_pe)?.map(v=>v*r.earnings)||null:null;
let br=rows.map(bands),count=br.filter(Boolean).length,ys=rows.flatMap((r,i)=>[r.price,...(br[i]||[])]),hi=Math.max(...ys)*1.09,lo=Math.max(0,Math.min(...ys)*.85);if(hi<=lo)hi=lo+1;
msg.textContent=`${rows[0].date} ～ ${rows.at(-1).date}｜${rows.length} 筆實際觀測，${count} 筆可畫估值帶。`+(count===0?' 尚無合格估值帶，僅顯示價格。':count<rows.length?' 缺資料區間保留空白。':'')+(rows.length<2?' 僅一個期間觀測，無法形成河流，請改用月線或補齊歷史。':'')+(D.source_conflict?' 來源有衝突，歷史圖僅供檢視。':'');
let W=900,H=345,L=76,Rt=70,T=15,B=40,x0=day(rows[0].date),x1=day(rows.at(-1).date),X=r=>rows.length===1?(L+W-Rt)/2:L+(day(r.date)-x0)/Math.max(1,x1-x0)*(W-L-Rt),Y=y=>T+(hi-y)/(hi-lo)*(H-T-B);
let s=svg('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':'加權指數及本益比估值參考線'},P);
for(let i=0;i<6;i++){let v=lo+(hi-lo)*i/5,y=Y(v);svg('line',{x1:L,y1:y,x2:W-Rt,y2:y,stroke:'#dbe3eb','stroke-dasharray':'3 4'},s);svg('text',{x:L-8,y:y+4,'text-anchor':'end','font-size':12,fill:'#64748b'},s,fmt(v,0))}
const gap={DATE:7,WEEK:14,MONTH:40,QUAR:100,YEAR:370}[f];const connected=i=>i>0&&(day(rows[i].date)-day(rows[i-1].date))/86400000<=gap;
// Draw bands between adjacent valid points only. A single observation gets a marker, not a fabricated span.
for(let i=0;i<rows.length;i++){if(!br[i])continue;let a=br[i],n=a.length;let bounds=mode==='fixed'?a:[lo,a[0],a[1],a[3],a[4],hi];if(connected(i)&&br[i-1]){let old=mode==='fixed'?br[i-1]:[lo,br[i-1][0],br[i-1][1],br[i-1][3],br[i-1][4],hi];for(let k=0;k<5;k++)svg('polygon',{points:[[X(rows[i-1]),Y(old[k])],[X(rows[i-1]),Y(old[k+1])],[X(rows[i]),Y(bounds[k+1])],[X(rows[i]),Y(bounds[k])]].map(p=>p.join(',')).join(' '),fill:colors[k],opacity:.82},s);for(let k=0;k<n;k++)svg('line',{x1:X(rows[i-1]),y1:Y(br[i-1][k]),x2:X(rows[i]),y2:Y(a[k]),stroke:'#748391','stroke-width':.8},s)}else{for(let k=0;k<n;k++)svg('circle',{cx:X(rows[i]),cy:Y(a[k]),r:2.5,fill:'#748391'},s)}}
for(let i=0;i<rows.length;i++){let r=rows[i];if(connected(i))svg('line',{x1:X(rows[i-1]),y1:Y(rows[i-1].price),x2:X(r),y2:Y(r.price),stroke:'#17364e','stroke-width':2.4},s);let desc=`${r.date}｜指數 ${fmt(r.price)}｜本益比 ${fmt(r.pe)}${r.kind==='DAILY_ESTIMATE'?'（估算）':''}｜基準 ${r.basis||'—'}｜可確認日 ${r.known_on||'—'}`;let point=svg('circle',{cx:X(r),cy:Y(r.price),r:3.5,fill:'#17364e',tabindex:0,'aria-label':desc},s);svg('title',{},point,desc);point.addEventListener('pointerenter',()=>tip.textContent=desc);point.addEventListener('focus',()=>tip.textContent=desc);if(i%Math.max(1,Math.ceil(rows.length/7))===0||i===rows.length-1)svg('text',{x:X(r),y:H-15,'text-anchor':i===0?'start':i===rows.length-1?'end':'middle','font-size':11,fill:'#64748b'},s,r.date)}
let j=br.findLastIndex(Boolean);if(j>=0){br[j].forEach((b,k)=>svg('text',{x:W-Rt+6,y:Y(b)+4,'font-size':11,fill:'#64748b'},s,mode==='fixed'?muls[k]+'x':['P10','P30','P50','P70','P90'][k]));let names=mode==='fixed'?muls.slice(0,-1).map((x,i)=>x+'–'+muls[i+1]+'x'):['低於P10','P10–P30','P30–P70','P70–P90','高於P90'];names.forEach((n,i)=>{let sp=document.createElement('span'),sw=document.createElement('i');sw.style.background=colors[i];sp.append(sw,document.createTextNode(n));legend.append(sp)})}
}

const localStatus=$('river-local-status'),sourceLabel=$('river-source-label'),originalLabel=sourceLabel.textContent,originalEstimate=$('river-estimate').textContent;
async function localRows(file,monthly){if(!file)return [];if(file.size>4000000)throw Error('檔案超過4 MB');let lines=(await file.text()).replace(/^\uFEFF/,'').trim().split(/\r?\n/);if(lines.shift().trim()!=='date,close,pe'||lines.length>12000)throw Error('CSV 欄位或筆數不符');let out=new Map();for(let line of lines){if(!line.trim())continue;let a=line.trim().split(',');if(a.length!==3||!/^\d{4}-\d{2}-\d{2}$/.test(a[0])||!Number.isFinite(day(a[0]))||new Date(day(a[0])).toISOString().slice(0,10)!==a[0]||a[0]>original.as_of||a[0]<'2000-01-01')throw Error('日期不合法');let [y,m,d]=parts(a[0]);if(monthly&&(d!==new Date(Date.UTC(y,m,0)).getUTCDate()||a[0]>=original.as_of))throw Error('月資料須是已結束月份月底');let p=Number(a[1]),pe=Number(a[2]);if(!Number.isFinite(p)||p<=0||p>1000000||!Number.isFinite(pe)||pe<=0||pe>500||out.has(a[0]))throw Error('數值不合法或重複日期');out.set(a[0],{date:a[0],price:p,pe,earnings:p/pe,kind:'LOCAL_GOODINFO',basis:a[0],known_on:null,band_pe:null})}return [...out.values()].sort((a,b)=>a.date.localeCompare(b.date))}
function ord(s){let [y,m]=parts(s);return y*12+m-1}function localBands(rows,monthly){for(let r of rows){let o=ord(r.date),a=monthly.filter(x=>ord(x.date)>=o-120&&ord(x.date)<o),os=new Set(a.map(x=>ord(x.date)));if(a.length<108||!Array.from({length:12},(_,i)=>os.has(o-i-1)).every(Boolean))continue;let v=a.map(x=>x.pe).sort((x,y)=>x-y);r.band_pe=[.1,.3,.5,.7,.9].map(q=>{let p=(v.length-1)*q,i=Math.floor(p);return v[i]+(v[Math.min(i+1,v.length-1)]-v[i])*(p-i)})}}
$('river-local-load').addEventListener('click',async()=>{try{if(!$('river-local-permission').checked)throw Error('請先確認資料使用許可');let monthly=await localRows($('river-local-month').files[0],true),daily=await localRows($('river-local-day').files[0],false);if(!monthly.length&&!daily.length)throw Error('請選擇至少一個 CSV');localBands(monthly,monthly);localBands(daily,monthly);D={...original,monthly,daily,source_conflict:false};sourceLabel.textContent='本機估值 CSV 匯入（僅圖表，未獨立驗證，不影響上方發布數值或配置）';$('river-estimate').textContent='本機資料僅繪圖；不替換發布估值';F.value=monthly.length?'MONTH':'DATE';localStatus.textContent=`匯入成功：月 ${monthly.length} 筆／日 ${daily.length} 筆。重新整理即清除。`;draw()}catch(e){localStatus.textContent='匯入失敗：'+e.message}});
$('river-local-reset').addEventListener('click',()=>{D=original;sourceLabel.textContent=originalLabel;$('river-estimate').textContent=originalEstimate;for(let id of ['river-local-month','river-local-day'])$(id).value='';$('river-local-permission').checked=false;localStatus.textContent='已清除本機資料。';draw()});

[F,R,M,...inputs].forEach(e=>e.addEventListener('change',draw));$('river-reset').addEventListener('click',()=>{inputs.forEach((e,i)=>e.value=D.multiples[i]);draw()});draw();})();'''
