"""Taiwan Stock Exchange monthly close prices; strict field and date validation."""
import datetime as dt, json, re, urllib.parse
import reliability as rel
FRED_IDS={'SP500','NASDAQCOM','DGS10','DGS2','BAMLH0A0HYM2','DTWEXBGS','DEXTAUS','DCOILWTICO','CPROFIT'}

def validate(symbol,month):
    if symbol!='TAIEX' and not re.fullmatch(r'0[0-9]{3,5}[A-Z]?',symbol): raise ValueError('Only TAIEX or listed ETF-like code (verify product identity)')
    if not re.fullmatch(r'\d{4}-\d{2}',month): raise ValueError('Invalid month')
    d=dt.date.fromisoformat(month+'-01')
    if not dt.date(2010,1,1)<=d<=dt.date.today(): raise ValueError('Month outside allowed range')
    return d

def parse_twse(raw,symbol,month):
    validate(symbol,month)
    j=json.loads(raw.decode('utf-8-sig'))
    if j.get('stat')!='OK': raise ValueError('TWSE no observations / non-OK status')
    fields=[str(x).strip() for x in j.get('fields',[])]
    di=fields.index('日期'); vi=fields.index('發行量加權股價指數' if symbol=='TAIEX' else '收盤價')
    if symbol!='TAIEX' and not re.search(r'(?<![0-9A-Z])'+re.escape(symbol)+r'(?![0-9A-Z])',str(j.get('title',''))): raise ValueError('TWSE response symbol mismatch')
    rows=[]
    for r in j.get('data',[]):
        if not isinstance(r,list) or len(r)<=max(di,vi): raise ValueError('Invalid TWSE row')
        a=re.fullmatch(r'(\d{2,4})/(\d{1,2})/(\d{1,2})',str(r[di]).strip())
        if not a: raise ValueError('Invalid TWSE date')
        y,m,d=map(int,a.groups()); day=dt.date(y+1911 if y<1911 else y,m,d).isoformat()
        if day[:7]!=month: raise ValueError('TWSE response month mismatch')
        if str(r[vi]).strip() in ('--','---','N/A',''): continue
        v=float(str(r[vi]).replace(',','')); rows.append((day,v))
    rows=rel.valid_rows(rows)
    if not rows or any(v<=0 for _,v in rows): raise ValueError('No valid positive close values')
    return rows

def get_twse(symbol,month,force=False):
    d=validate(symbol,month)
    endpoint='FMTQIK' if symbol=='TAIEX' else 'STOCK_DAY'
    params={'date':d.strftime('%Y%m%d'),'response':'json'}
    if symbol!='TAIEX': params['stockNo']=symbol
    url='https://www.twse.com.tw/rwd/zh/afterTrading/'+endpoint+'?'+urllib.parse.urlencode(params)
    return rel.cached('TWSE_'+symbol+'_'+month,lambda:{'rows':parse_twse(rel.download(url),symbol,month),'source':'TWSE / '+endpoint,'url':url,'symbol':symbol,'month':month},force)
