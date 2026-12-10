"""Bounded downloads, validated atomic disk cache. No secrets in diagnostics."""
import csv, datetime as dt, io, json, math, os, pathlib, re, socket, ssl, threading, time, urllib.request, urllib.error, urllib.parse, zipfile, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parent
CACHE=ROOT/'cache'
TTL=600
MAX=24_000_000
LOCKS={}; GUARD=threading.Lock()

def iso(): return dt.datetime.now(dt.timezone.utc).isoformat()
def error_text(e):
    if isinstance(e,urllib.error.HTTPError): return 'HTTP '+str(e.code)
    if isinstance(e,urllib.error.URLError): e=e.reason
    if isinstance(e,ssl.SSLError): return 'TLS certificate / SSL: '+str(e)[:180]
    if isinstance(e,socket.gaierror): return 'DNS: '+str(e)[:180]
    if isinstance(e,(TimeoutError,socket.timeout)): return 'Connection timeout'
    return (type(e).__name__+': '+str(e))[:300]

def download(url):
    req=urllib.request.Request(url,headers={'User-Agent':'MacroResearch/7.0','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=12) as res:
        raw=res.read(MAX+1)
    if len(raw)>MAX: raise ValueError('Response too large')
    return raw

def valid_rows(rows):
    out={}
    for d,v in rows:
        try:
            day=dt.date.fromisoformat(d); n=float(str(v).replace(',',''))
            if day>dt.date.today() or day.year<1900 or not math.isfinite(n): continue
            if d in out and out[d]!=n: raise ValueError('Conflicting duplicate observation: '+d)
            out[d]=n
        except (TypeError,OverflowError): continue
        except ValueError as e:
            if str(e).startswith('Conflicting'): raise
            continue
    return sorted([d,v] for d,v in out.items())

def readcache(key):
    try: return json.loads((CACHE/(key+'.json')).read_text(encoding='utf-8'))
    except (OSError,ValueError): return None

def cached(key, loader, force=False):
    with GUARD: lock=LOCKS.setdefault(key,threading.Lock())
    with lock:
        old=readcache(key); attempted=iso(); errs=[]; diagnostics=[]
        if old and not force:
            try:
                if time.time()-dt.datetime.fromisoformat(old['fetched']).timestamp()<TTL:
                    return dict(old,state='recent_cache',attempted=attempted,error='')
            except (ValueError,KeyError): pass
        for i in range(2):
            try:
                result=loader(); result.update(fetched=iso(),state='live',attempted=attempted,error='')
                CACHE.mkdir(exist_ok=True); p=CACHE/(key+'.json'); tmp=p.with_suffix('.tmp')
                tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8'); os.replace(tmp,p)
                return result
            except Exception as e:
                errs.append(error_text(e));
                if hasattr(e,"detail"): diagnostics.append(e.detail)
                if i==0: time.sleep(.4)
        result=dict(old or {},state='fallback_cache' if old else 'failed',attempted=attempted,error=' | '.join(errs))
        if diagnostics: result['source_diagnostics']=diagnostics[-2:]
        return result

def fred_rows(raw,series):
    reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'))); header=next(reader,[])
    if len(header)!=2 or header[0] not in ('DATE','observation_date') or header[1]!=series: raise ValueError('Unexpected FRED CSV header')
    rows=valid_rows((r[0],r[1]) for r in reader if len(r)==2)
    if len(rows)<2: raise ValueError('FRED insufficient observations')
    return rows

def get_fred(series,force=False):
    url='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urllib.parse.urlencode({'id':series,'cosd':'1973-01-01'})
    return cached('US_'+series,lambda: {'rows':fred_rows(download(url),series),'source':'FRED / CSV','url':url},force)

NDC='https://ws.ndc.gov.tw/Download.ashx?icon=.zip&n=5pmv5rCj5oyH5qiZ5Y%2BK54eI6JmfLnppcA%3D%3D&u=LzAwMS9hZG1pbmlzdHJhdG9yLzEwL3JlbGZpbGUvNTc4MS82MzkyL2VhMjM1YmQ5LWQwNTItNGE2OS1hYmZjLWQ1Yzc4NWQzZDBlMi56aXA%3D'
PMI='https://ws.ndc.gov.tw/Download.ashx?icon=.csv&n=6Ie654Gj5o6h6LO857aT55CG5Lq65oyH5pW4KHBtaeWPim5taSkuY3N2&u=LzAwMS9hZG1pbmlzdHJhdG9yLzEwL3JlbGZpbGUvNTc4MS82MzkxL2JmOGE0ZWI3LTEwZmUtNGZhMC1iNjQ2LTMwZTg5MGQwMjE4YS5jc3Y%3D'
GDP='https://ws.dgbas.gov.tw/001/Upload/461/relfile/11525/230514/na8101a1q.xml'
EXP='https://ws.dgbas.gov.tw/001/Upload/461/relfile/11525/230514/na8102a6q.xml'
CPI='https://ws.dgbas.gov.tw/001/Upload/461/relfile/11525/230555/pr0101a1m.xml'
NDC_FIELDS={'TW_SCORE':'景氣對策信號綜合分數','TW_LEAD':'領先指標不含趨勢指數','TW_COIN':'同時指標不含趨勢指數','TW_IP':'工業生產指數','TW_EXPORT':'海關出口值','TW_RETAIL':'零售及餐飲業營業額','TW_MACHINE':'機械及電機設備進口值','TW_UNEMP':'失業率','TW_SEMI':'名目半導體設備進口','TW_ORDER':'外銷訂單動向指數','TW_M1B':'貨幣總計數M1B','TW_RATE':'五大銀行新承做放款平均利率','TW_COST':'製造業單位產出勞動成本指數','TW_STOCK':'股價指數'}

def norm(s): return re.sub(r'\s+','',str(s)).replace('臺','台').replace('％','%')
def date(s):
    s=norm(s).replace('民國',''); m=re.fullmatch(r'(\d{2,4})\s*[Qq季]([1-4])',s)
    if m: y=int(m[1]); month=(int(m[2])-1)*3+1
    else:
        m=re.fullmatch(r'(\d{2,4})[Mm年/.-](\d{1,2})(?:月|[/-]\d{1,2})?',s)
        if not m: m=re.fullmatch(r'(\d{3,4})(\d{2})',s)
        if not m: return None
        y=int(m[1]);month=int(m[2])
    if y<1911:y+=1911
    try:return dt.date(y,month,1).isoformat()
    except ValueError:return None

def decode(raw):
    for enc in ('utf-8-sig','cp950','utf-16'):
        try:return raw.decode(enc)
        except UnicodeError: pass
    raise ValueError('Unrecognized encoding')

def csv_tw(raw,fields):
    rows=list(csv.reader(io.StringIO(decode(raw)))); out={}
    for i,row in enumerate(rows[:20]):
        hdr=[norm(x) for x in row]; dates=[j for j,h in enumerate(hdr) if h.lower() in ('date','年月','日期','年/月','時間')]
        if len(dates)!=1:continue
        for key,label in fields.items():
            cols=[j for j,h in enumerate(hdr) if norm(label) in h]
            if len(cols)!=1:continue
            j=cols[0]; k=dates[0]; vals=valid_rows((date(r[k]),r[j]) for r in rows[i+1:] if len(r)>max(j,k) and date(r[k]))
            if len(vals)>=2:out[key]=vals
        if out:return out
    raise ValueError('Taiwan CSV header / observations not recognized')

def ndc_zip(raw):
    out={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for f in z.infolist():
            if not f.filename.lower().endswith('.csv') or f.file_size>MAX:continue
            try: rows=csv_tw(z.read(f),NDC_FIELDS)
            except (ValueError,UnicodeError):continue
            for k,v in rows.items():
                if k in out and out[k]!=v: raise ValueError('Ambiguous NDC CSV series: '+k)
                out[k]=v
    if not out:raise ValueError('NDC ZIP has no recognized CSV data')
    return out

def xml_rows(raw):
    root=ET.fromstring(raw)
    for el in root.iter():
        row={k.split('}')[-1].lower():v for k,v in el.attrib.items()}
        row.update({c.tag.split('}')[-1].lower():c.text for c in el if c.text and not list(c)})
        if all(k in row for k in ('item','time_period','type','item_value')):yield row

def dgbas(raw,kind):
    groups={}
    for r in xml_rows(raw):
        item=norm(r['item']); typ=norm(r['type']); d=date(r['time_period']); key=None
        if not d:continue
        # Accept only explicitly identified published annual changes. Do not guess units.
        if '預測' in item or '預測' in typ or 'forecast' in item.lower():continue
        if kind in ('gdp','exp'):
            dd=dt.date.fromisoformat(d); qend=dt.date(dd.year+(dd.month>=10),((dd.month-1)//3*3+3)%12+1,1)
            if dd.month not in (1,4,7,10) or qend>dt.date.today():continue
        if kind=='gdp' and '經濟成長率' in item and '季增' not in item and '季增' not in typ and (('年增率' in typ or '原值' in typ or typ in ('數值','%','百分比','值')) or ('%' in item and '季增' not in typ)):key='TW_GDP'
        if kind=='cpi' and item.startswith('總指數') and '年增率' in typ:key='TW_CPI'
        if kind=='exp' and '年增率' in typ and ('實質' in item or '實質' in typ or '連鎖' in item or '連鎖' in typ):
            if '民間消費' in item:key='TW_CONS'
            elif '政府消費' in item:key='TW_GOV_DIRECT'
            elif '固定資本形成' in item and '民間' not in item:key='TW_INV'
        if key:groups.setdefault(key,[]).append((d,r['item_value']))
    result={k:valid_rows(v) for k,v in groups.items()}; result={k:v for k,v in result.items() if len(v)>=2}
    if not result:raise ValueError('DGBAS XML: expected explicit item / type / period not recognized')
    return result

TW_SOURCES={'ndc':(NDC,ndc_zip,'國發會 / 景氣指標及燈號',list(NDC_FIELDS)), 'pmi':(PMI,lambda r:csv_tw(r,{'TW_PMI':'PMI','TW_NMI':'NMI'}),'國發會 / PMI、NMI',['TW_PMI','TW_NMI']), 'gdp':(GDP,lambda r:dgbas(r,'gdp'),'主計總處 / GDP',['TW_GDP']), 'cpi':(CPI,lambda r:dgbas(r,'cpi'),'主計總處 / CPI',['TW_CPI']), 'exp':(EXP,lambda r:dgbas(r,'exp'),'主計總處 / GDP 支出',['TW_CONS','TW_INV','TW_GOV_DIRECT'])}

# Keep new group names in the existing local API whitelist as well.
TW_SOURCES.update({
    'population': ('https://data.gov.tw/dataset/14224',None,'內政部', ['TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO']),
    'productivity': ('https://www.stat.gov.tw/News_Content.aspx?n=2723&s=105081',None,'主計總處',['TW_PROD_DIRECT']),
    'hours': ('https://www.stat.gov.tw/News_Content.aspx?n=2723&s=105081',None,'主計總處',['TW_HOURS_DIRECT']),
})
def get_tw(group,force=False):
    if group in ('population','productivity','hours'):
        import official_tw
        return official_tw.get(group,force)
    url,parser,source,ids=TW_SOURCES[group]
    result=cached('TW_'+group,lambda:{'series':parser(download(url)),'source':source,'url':url},force)
    return result
