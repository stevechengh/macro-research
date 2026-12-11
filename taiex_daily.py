"""Official daily TAIEX close, display only; no valuation inputs."""
import csv,datetime as dt,io,math,re,unicodedata
import reliability as rel
DAILY={'dataset':'11755','name':'證交所發行量加權股價指數歷史資料（每日收盤）','url':'https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data','metadata':'https://data.gov.tw/dataset/11755','license':'政府資料開放授權條款第1版 https://data.gov.tw/license'}
TZ_TW=dt.timezone(dt.timedelta(hours=8))

def local_day(asof):
    d=dt.datetime.fromisoformat(asof.replace('Z','+00:00'))
    return d.astimezone(TZ_TW).date() if d.tzinfo else d.date()

def parse_daily(raw,today):
    """Official open CSV, exact closing index column; never use a quote or total return index."""
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp950')
    rows=list(csv.reader(io.StringIO(text)));header=[norm(x) for x in rows[0]] if rows else []
    if header.count('日期')!=1 or header.count('收盤指數')!=1:raise ValueError('TWSE daily CSV header mismatch')
    i,j=header.index('日期'),header.index('收盤指數');out={}
    for row in rows[1:]:
        if not any(norm(x) for x in row):continue
        if len(row)!=len(header):raise ValueError('TWSE daily row width mismatch')
        day=announcement(row[i]);n=float(norm(row[j]).replace(',',''))
        if day>today or not math.isfinite(n) or not 0<n<=1000000:raise ValueError('TWSE invalid daily observation')
        d=day.isoformat()
        if d in out and out[d]!=n:raise ValueError('TWSE conflicting daily duplicate')
        out[d]=n
    if not out:raise ValueError('TWSE no daily close')
    return {'rows':[{'date':d,'close':n} for d,n in sorted(out.items())]}

def evaluate_daily(doc,asof):
    today=local_day(asof);obj=doc.get('daily');rows=[]
    if obj is None:return {'status':'UNAVAILABLE','latest':None,'rows':[],'source':DAILY,'error':'未取得每日指數資料'}
    if any(obj.get(k)!=v for k,v in DAILY.items()):raise ValueError('daily source identity mismatch')
    seen=set()
    for r in obj.get('rows',[]):
        d=dt.date.fromisoformat(r['date']);n=r['close']
        if d>today or d.isoformat() in seen or isinstance(n,bool) or not isinstance(n,(int,float)) or not math.isfinite(n) or not 0<n<=1000000:raise ValueError('invalid daily close record')
        seen.add(d.isoformat());rows.append({'date':d.isoformat(),'close':n})
    rows.sort(key=lambda r:r['date']);last=rows[-1] if rows else None
    status='UNAVAILABLE' if not last else 'STALE' if (today-dt.date.fromisoformat(last['date'])).days>7 or obj.get('state') not in ('live','recent_cache') else 'TODAY_CLOSE' if last['date']==today.isoformat() else 'LATEST_CLOSE'
    return {'status':status,'latest':last,'rows':rows,'source':DAILY,'state':obj.get('state'),'fetched':obj.get('fetched'),'error':obj.get('error',''),'as_of_local_date':today.isoformat()}

def norm(x):return re.sub(r'\s+','',unicodedata.normalize('NFKC',str(x or ''))).replace('臺','台')
def announcement(s):
    s=norm(s).replace('民國','');m=re.fullmatch(r'(\d{2,4})[年/.-](\d{1,2})[月/.-](\d{1,2})日?',s) or re.fullmatch(r'(\d{3,4})(\d{2})(\d{2})',s)
    if not m:raise ValueError('invalid announcement date')
    y,m,d=map(int,m.groups());return dt.date(y+1911 if y<1911 else y,m,d)

def preserve_daily(old,new):
    """Daily open feed is a latest-month snapshot. Preserve previous months only.
    On conflicting overlap, reject the refresh (fallback cache remains visible).
    A month explicitly present in a new snapshot is not backfilled from older rows.
    """
    a={r['date']:r for r in (old or {}).get('rows',[])};b={r['date']:r for r in new['rows']}
    if not b:return new
    if any(a[k]['close']!=b[k]['close'] for k in set(a)&set(b)):raise ValueError('daily source revision conflict; review cache before merge')
    earliest=min(b)[:7];keep={k:v for k,v in a.items() if k[:7]<earliest}
    return {**new,'rows':list(v for _,v in sorted({**keep,**b}.items())),'retained_days':len(keep)}


def collect(enabled=True):
    daily=rel.cached('TWSE_TAIEX_DAILY',lambda:preserve_daily(rel.readcache('TWSE_TAIEX_DAILY'),parse_daily(rel.download(DAILY['url']),dt.datetime.now(TZ_TW).date())),bool((rel.readcache('TWSE_TAIEX_DAILY') or {}).get('restored_from_archive'))) if enabled else {'state':'failed','error':'no-network build','rows':[]}
    return {'schema_version':1,'daily':{**DAILY,**{k:daily[k] for k in ('state','error','fetched','rows','retained_days') if k in daily},'rows':daily.get('rows',[])}}
