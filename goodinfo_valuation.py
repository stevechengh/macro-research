"""Opt-in Goodinfo market-wide valuation adapter. No network or publication without
explicit authorization for automated use, public redistribution and permanent archive.
No cookies, browser impersonation, retries or bypass. Separate methodology from FSC.
"""
import calendar,csv,datetime as dt,io,math,os,re,hashlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode
import reliability as rel

ROOT=Path(__file__).resolve().parent
SOURCE='Goodinfo! 上市股票總市值／近四季稅後淨利總額'
TERMS='https://goodinfo.tw/tw/ServiceTerms.asp'
FLAG='GOODINFO_PUBLIC_ARCHIVE_AUTHORIZED'
MULT=(10,14,18,22,26,30)

def url(freq):
    if freq not in ('MONTH','DATE'):raise ValueError('unsupported frequency')
    return 'https://goodinfo.tw/tw/ShowK_ChartFlow.asp?'+urlencode({'CHT_CAT':freq,'RPT_CAT':'PER','STOCK_ID':'加權指數'})

def number(s,limit):
    x=float(str(s).strip().replace(',',''))
    if not math.isfinite(x) or not 0<x<=limit:raise ValueError('invalid Goodinfo numeric value')
    return x

class Rows(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.stack=[];self.rows=[];self.title=[];self.in_title=False
    def handle_starttag(self,tag,attrs):
        if tag=='title':self.in_title=True
        if tag=='tr':self.stack.append([[],None])
        elif tag in ('td','th') and self.stack:self.stack[-1][1]=[]
    def handle_data(self,data):
        if self.in_title:self.title.append(data)
        if self.stack and self.stack[-1][1] is not None:self.stack[-1][1].append(data)
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False
        if not self.stack:return
        if tag in ('td','th') and self.stack[-1][1] is not None:
            a,b=self.stack[-1];a.append(''.join(b).strip());self.stack[-1][1]=None
        elif tag=='tr':
            a,b=self.stack.pop();self.rows.append(a)

def month_end(m):
    y,n=map(int,m.split('-'));return dt.date(y,n,calendar.monthrange(y,n)[1])

def validate_rows(rows,freq,today):
    out={}
    if not isinstance(rows,list) or len(rows)>12000:raise ValueError('invalid Goodinfo row list')
    for r in rows:
        d=dt.date.fromisoformat(r['date']);p=number(r['price'],1000000);pe=number(r['pe'],500)
        if d>today or d.year<2000 or (freq=='MONTH' and (d>=today or d!=month_end(d.isoformat()[:7]))):raise ValueError('invalid Goodinfo date')
        row={'date':d.isoformat(),'price':p,'pe':pe}
        if r.get('bands') is not None:
            b=[number(x,10000000) for x in r['bands']]
            if len(b)!=6 or any(abs(x-p/pe*m)>max(2,p/pe*m*.001) for x,m in zip(b,MULT)):raise ValueError('Goodinfo reference bands inconsistent with rounded PE')
            row['bands']=b
        if d in out and out[d]!=row:raise ValueError('conflicting Goodinfo duplicate')
        out[d]=row
    if not out:raise ValueError('no completed Goodinfo observations')
    return [out[d] for d in sorted(out)]

def parse_html(raw,freq,today,anchor=None):
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp950')
    h=Rows();h.feed(text);title=''.join(h.title)
    if '加權指數' not in title or '河流圖' not in title or '本益比' not in title:raise ValueError('Goodinfo page identity mismatch (or blocked response)')
    compact=lambda s:re.sub(r'\s+','',s)
    headers=[list(map(compact,r)) for r in h.rows]
    expected='交易月份' if freq=='MONTH' else '交易日期'
    if not any(len(r)>=9 and r[0]==expected and r[1]=='收盤價' and r[8].startswith('目前PER') for r in headers):raise ValueError('Goodinfo table header mismatch')
    if not any(r[-6:]==[str(x)+'x' for x in MULT] for r in headers):raise ValueError('Goodinfo default band header mismatch')
    rows=[];prev=None
    for r in h.rows:
        if len(r)!=15:continue
        s=compact(r[0]);m=re.fullmatch(r'(\d{2}|\d{4})M(\d{2})',s) if freq=='MONTH' else re.fullmatch(r'(?:(\d{2}|\d{4})/)?(\d{1,2})/(\d{1,2})',s)
        if not m:continue
        if freq=='MONTH':
            y=int(m[1]);y=y+2000 if y<100 else y;d=month_end(f'{y:04}-{int(m[2]):02}')
            # Current partial month never treated as month-end.
            if d>=today:continue
        else:
            y=int(m[1]) if m[1] else (prev.year if prev else anchor.year if anchor else today.year)
            if y<100:y+=2000
            d=dt.date(y,int(m[2]),int(m[3]))
            if not m[1] and prev and d>prev:d=d.replace(year=y-1)
            if not m[1] and prev is None and (anchor is None or d!=anchor):raise ValueError('ambiguous daily year: latest row not anchored to official trading date')
            if prev and d>=prev:raise ValueError('Goodinfo daily order invalid')
            prev=d
        if d>today:raise ValueError('future Goodinfo row')
        if compact(r[8]) in ('-','--','—','N/A',''):continue
        rows.append({'date':d.isoformat(),'price':number(r[1],1000000),'pe':number(r[8],500),'bands':[number(x,10000000) for x in r[9:15]]})
    return validate_rows(rows,freq,today)

def parse_csv(raw,freq,today):
    text=raw.decode('utf-8-sig');reader=csv.DictReader(io.StringIO(text))
    if reader.fieldnames!=['date','close','pe']:raise ValueError('CSV header must be date,close,pe')
    rows=[]
    for r in reader:
        if None in r or any(x is None for x in r.values()):raise ValueError('CSV column mismatch')
        rows.append({'date':r['date'],'price':r['close'],'pe':r['pe']})
    return validate_rows(rows,freq,today)

def merge(old,new,freq,today):
    # A changed overlapping observation is not silently overwritten. Retain older omitted rows only.
    old={r['date']:r for r in old};fresh={r['date']:r for r in new};first=min(fresh)
    if any(abs(old[d]['price']-r['price'])>.02 or abs(old[d]['pe']-r['pe'])>.011 for d,r in fresh.items() if d in old):raise ValueError('Goodinfo overlapping history conflict')
    overlap=set(old)&set(fresh)
    if old and any(d<first for d in old) and len(overlap)<(2 if freq=='MONTH' else 1):raise ValueError('Goodinfo historical retention requires overlap verification')
    return validate_rows(list({**{d:r for d,r in old.items() if d<first},**fresh}.values()),freq,today)

def collect(doc,enabled):
    # No read of a restricted local cache/file, no network, no embedded data when disabled.
    authorized=os.getenv(FLAG,'').lower()=='true'
    out={'schema_version':1,'source':SOURCE,'authorization_attested':authorized,'state':'DISABLED','monthly':[],'daily':[]}
    if not authorized:return out
    if not enabled:return {**out,'state':'UNAVAILABLE','error':'no-network build'}
    mode=(os.getenv('GOODINFO_INPUT_MODE') or 'web').lower();today=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date();out['mode']=mode;out['retrieved_on']=today.isoformat()
    if mode not in ('web','csv'):return {**out,'state':'UNAVAILABLE','error':'invalid input mode'}
    official=doc.get('daily',{}).get('rows',[]);anchor=dt.date.fromisoformat(max(r['date'] for r in official)) if official else None
    for freq,key in [('MONTH','monthly'),('DATE','daily')]:
        # no automatic retry on a denied web request. Cache success only and use stale data for chart on failure.
        cachekey='GOODINFO_AUTH_'+freq+'_'+mode;old=rel.readcache(cachekey) or {}
        try:
            if mode=='csv':raw=(ROOT/'valuation_history'/('goodinfo_'+key+'.csv')).read_bytes()
            else:raw=rel.download(url(freq))
            rows=parse_csv(raw,freq,today) if mode=='csv' else parse_html(raw,freq,today,anchor)
            rows=merge(old.get('rows',[]),rows,freq,today);stamp=rel.iso();record={'rows':rows,'fetched':stamp,'raw_sha256':hashlib.sha256(raw).hexdigest()}
            rel.CACHE.mkdir(parents=True,exist_ok=True);p=rel.CACHE/(cachekey+'.json');tmp=p.with_suffix('.tmp');tmp.write_text(__import__('json').dumps(record,ensure_ascii=False),encoding='utf-8');tmp.replace(p)
            out[key]=rows;out[key+'_state']='LIVE';out[key+'_raw_sha256']=record['raw_sha256']
        except Exception as e:
            try:out[key]=validate_rows(old['rows'],freq,today) if old.get('rows') else []
            except Exception:out[key]=[]
            out[key+'_state']='STALE' if out[key] else 'FAILED';out[key+'_error']=rel.error_text(e)
    out['state']='LIVE' if all(out.get(k+'_state')=='LIVE' for k in ('monthly','daily')) else 'INCOMPLETE'
    return out

def evaluate(doc,official,asof):
    import taiex_valuation as tv
    g=doc.get('goodinfo')
    if not g:return official
    diag={'state':g.get('state'),'authorized':g.get('authorization_attested') is True,'mode':g.get('mode'),'monthly_count':0,'daily_count':0,'errors':[]}
    if not diag['authorized']:
        if g.get('monthly') or g.get('daily'):raise ValueError('unauthorized Goodinfo data in public snapshot')
        return {**official,'goodinfo_status':diag,'active_source':'OFFICIAL'}
    if g.get('schema_version')!=1 or g.get('source')!=SOURCE:raise ValueError('Goodinfo source identity mismatch')
    today=tv.local_day(asof);monthly=validate_rows(g['monthly'],'MONTH',today) if g.get('monthly') else [];daily=validate_rows(g['daily'],'DATE',today) if g.get('daily') else []
    if any(r['date']>=today.isoformat() for r in monthly):raise ValueError('partial Goodinfo month')
    diag.update(monthly_count=len(monthly),daily_count=len(daily),monthly_error=g.get('monthly_error',''),daily_error=g.get('daily_error',''),retrieved_on=g.get('retrieved_on'))
    idx={r['month']:r['index'] for r in official['index_history']};didx={r['date']:r['close'] for r in official['daily_index']['rows']}
    mo=[(r['date'],r['price'],idx[r['date'][:7]]) for r in monthly if r['date'][:7] in idx];da=[(r['date'],r['price'],didx[r['date']]) for r in daily if r['date'] in didx]
    mismatch=[x for x in mo+da if abs(x[1]-x[2])>.02];diag.update(monthly_price_overlap=len(mo),daily_price_overlap=len(da),price_mismatches=mismatch)
    reasons=[]
    if len(mo)<2 or len(da)<1 or mismatch:reasons.append('Goodinfo 指數交叉比對不足或不一致')
    if g.get('state')!='LIVE' or g.get('monthly_state')!='LIVE' or g.get('daily_state')!='LIVE':reasons.append('Goodinfo 資料來源未成功更新')
    last=official['daily_index']['latest'];current=daily[-1] if daily else None
    if not current or not last or official['daily_index']['status'] not in ('TODAY_CLOSE','LATEST_CLOSE') or current['date']!=last['date'] or abs(current['price']-last['close'])>.02:reasons.append('Goodinfo 最新交易日與官方收盤未對齊')
    if not g.get('retrieved_on') or g['retrieved_on']!=today.isoformat():reasons.append('Goodinfo 取得日期未對齊發布日期')
    points=[];ordinals={tv.ordinal(r['date'][:7]):r for r in monthly}
    for r in monthly:
        m=r['date'][:7];o=tv.ordinal(m);prior=[x['pe'] for k,x in ordinals.items() if o-120<=k<o];n=len(prior)
        qs=[tv.quantile(prior,x) for x in (.1,.3,.5,.7,.9)] if n>=108 and all(o-i in ordinals for i in range(1,13)) else None
        e=r['price']/r['pe'];rank=100*(sum(x<r['pe'] for x in prior)+.5*sum(x==r['pe'] for x in prior))/n if qs else None
        points.append({'month':m,'index':r['price'],'pe':r['pe'],'implied_earnings':e,'prior_count':n,'prior_paired_count':n,'rank':rank,'band_pe':qs,'bands':[e*x for x in qs] if qs else None,'announced':None,'available_on':g.get('retrieved_on') or today.isoformat(),'providers':{'pe':'GOODINFO','index':'GOODINFO'}})
    latest=points[-1] if points else None
    if not latest or latest['rank'] is None:reasons.append('Goodinfo 前120個月有效樣本不足或最近12月不連續')
    if not latest or (today-tv.end(latest['month'])).days>tv.MAX_AGE:reasons.append('Goodinfo 最近完整月份逾期')
    diag['errors']=reasons
    # Explicit selected source: never silently blend/fallback to FSC. Daily series is display only.
    return {**official,'active_source':'GOODINFO','goodinfo_status':diag,'goodinfo_daily':daily,'goodinfo_monthly':monthly,'status':'VALID' if not reasons else 'UNKNOWN','valuation':tv.bucket(latest['rank']) if not reasons else 'UNKNOWN','reasons':reasons,'latest':latest,'points':points,'index_history':[{'month':r['date'][:7],'index':r['price']} for r in monthly],'scope':SOURCE+'；月末估值用於配置；歷史修訂資料非逐時點回測。'}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='Convert an authorized, locally saved Goodinfo TAIEX river HTML page to normalized CSV; no network.')
    p.add_argument('--html',type=Path,required=True);p.add_argument('--freq',choices=('MONTH','DATE'),required=True);p.add_argument('--as-of',required=True,help='Date the page was saved, YYYY-MM-DD');p.add_argument('--anchor',help='Latest independently confirmed trading date (required for short daily dates)');p.add_argument('--output',type=Path,required=True);p.add_argument('--authorized',action='store_true',help='Confirm permitted local use of the input data')
    a=p.parse_args()
    if not a.authorized:p.error('Confirm permission to use the saved data with --authorized')
    rows=parse_html(a.html.read_bytes(),a.freq,dt.date.fromisoformat(a.as_of),dt.date.fromisoformat(a.anchor) if a.anchor else None)
    with a.output.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['date','close','pe']);w.writerows((r['date'],r['price'],r['pe']) for r in rows)
    print(f'{len(rows)} rows: {rows[0]["date"]} ~ {rows[-1]["date"]}; saved {a.output}; not uploaded')
