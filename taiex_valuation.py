"""Monthly FSC open datasets, only TAIEX valuation. No individual-stock or other market data.
Metadata: https://data.gov.tw/dataset/104039 and /104142, Government Open Data License v1.
Revised historical series; publication date metadata is not a complete historical vintage.
"""
import calendar,csv,datetime as dt,io,math,re,statistics,unicodedata
import reliability as rel
SOURCES={'pe':{'dataset':'104039','field':'本益比','name':'證期局 t24 上市股票每股市值、本益比、週轉率之比較'},'index':{'dataset':'104142','field':'台灣加權指數','name':'證期局 t30 各國證券市場股價指數比較（月底）'}}
for v in SOURCES.values():
    v.update(url='https://stat.fsc.gov.tw/api/v1/public/datasets/'+v['dataset']+'/export',metadata='https://data.gov.tw/dataset/'+v['dataset'],license='政府資料開放授權條款第1版 https://data.gov.tw/license')
WINDOW=120; MIN=108; MAX_AGE=75

def norm(x):return re.sub(r'\s+','',unicodedata.normalize('NFKC',str(x or ''))).replace('臺','台')
def period(s):
    s=norm(s).replace('民國','');m=re.fullmatch(r'(\d{2,4})[年M/m.-](\d{1,2})月?',s) or re.fullmatch(r'(\d{3,4})(\d{2})',s)
    if not m:
        a=re.fullmatch(r'(\d{2,4})[-/](\d{1,2})[-/](\d{1,2})',s)
        if a:
            y,mo,day=map(int,a.groups());y=y+1911 if y<1911 else y
            if 1900<=y<=2100 and 1<=mo<=12 and day in (1,calendar.monthrange(y,mo)[1]):return f'{y:04}-{mo:02}'
        return None
    y,mo=map(int,m.groups());y=y+1911 if y<1911 else y
    if 1900<=y<=2100 and 1<=mo<=12:return f'{y:04}-{mo:02}'
    return None

def announcement(s):
    s=norm(s).replace('民國','');m=re.fullmatch(r'(\d{2,4})[年/.-](\d{1,2})[月/.-](\d{1,2})日?',s) or re.fullmatch(r'(\d{3,4})(\d{2})(\d{2})',s)
    if not m:raise ValueError('invalid announcement date')
    y,m,d=map(int,m.groups());return dt.date(y+1911 if y<1911 else y,m,d)

def end(m):
    y,mo=map(int,m.split('-'));return dt.date(y,mo,calendar.monthrange(y,mo)[1])
def ordinal(m):
    y,mo=map(int,m.split('-'));return y*12+mo-1

def parse(raw,kind):
    # Strict header matching; never guess column position or average individual stock P/E.
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp950')
    reader=csv.reader(io.StringIO(text));header=[norm(x) for x in next(reader,[])];field=SOURCES[kind]['field']
    required=['年月','公告日期',field]
    if any(header.count(k)!=1 for k in required):raise ValueError('FSC '+kind+' unexpected header')
    i,j,k=(header.index(x) for x in required);seen={};skipped=0
    for row in reader:
        if not any(norm(x) for x in row):continue
        if len(row)!=len(header):raise ValueError('FSC row width mismatch')
        m=period(row[i]);s=norm(row[i]);v=norm(row[k]).replace(',','')
        if m is None:
            if re.fullmatch(r'(?:\d{2,4}年?|\d{3,4}00)',s):skipped+=1;continue # annual rows not monthly observations
            raise ValueError('FSC invalid monthly period')
        if v in ('','-','--','—','…','N/A','NA','不適用'):skipped+=1;continue
        try:n=float(v)
        except ValueError:raise ValueError('FSC invalid numeric cell')
        a=announcement(row[j]);lo,hi=(0,500) if kind=='pe' else (0,1000000)
        if not math.isfinite(n) or not lo<n<=hi:
            # Negative/zero market earnings multiples are undefined for the river, not zero.
            if kind=='pe' and math.isfinite(n) and n<=0:skipped+=1;continue
            raise ValueError('FSC number outside sanity bounds')
        if a<end(m):raise ValueError('FSC announcement precedes month end')
        item={'month':m,'value':n,'announced':a.isoformat()}
        if m in seen and seen[m]!=item:raise ValueError('FSC conflicting monthly duplicate')
        seen[m]=item
    if not seen:raise ValueError('FSC no monthly observations')
    return {'rows':list(sorted(seen.values(),key=lambda r:r['month'])),'skipped':skipped}

def collect(enabled=True):
    result={}
    for k,src in SOURCES.items():
        if not enabled:r={'state':'failed','error':'no-network build','rows':[]}
        else:
            def loader():return parse(rel.download(src['url']),k)
            r=rel.cached('FSC_TAIEX_'+k,loader,False)
        # Keep only the required public data columns and state, not other countries or raw cache.
        result[k]={**src,**{a:r[a] for a in ('state','error','fetched','rows','skipped') if a in r}}
        result[k].setdefault('rows',[])
    return {'schema_version':1,'sources':result}

def quantile(vals,p):
    a=sorted(vals);x=(len(a)-1)*p;i=int(x);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(x-i)
def bucket(p):return 'VERY_LOW' if p<10 else 'LOW' if p<30 else 'FAIR' if p<70 else 'HIGH' if p<90 else 'VERY_HIGH'
def evaluate(doc,asof):
    today=dt.date.fromisoformat(asof[:10]);maps={};reasons=[]
    for k,src in SOURCES.items():
        obj=doc['sources'][k];seen={}
        if any(obj.get(n)!=v for n,v in src.items()):raise ValueError('valuation source identity mismatch')
        for r in obj.get('rows',[]):
            m=r['month'];a=dt.date.fromisoformat(r['announced']);n=r['value']
            if not isinstance(n,(int,float)) or isinstance(n,bool) or not math.isfinite(n) or not 0<n<=(500 if k=='pe' else 1000000) or not re.fullmatch(r'\d{4}-\d{2}',m) or a<end(m) or m in seen:raise ValueError('invalid valuation record')
            if end(m)<=today and a<=today:seen[m]=r
        maps[k]=seen
        if obj.get('state') not in ('live','recent_cache'):reasons.append(src['name']+'：未取得有效新資料')
    pe,idx=maps['pe'],maps['index'];months=sorted(set(pe)&set(idx));points=[]
    # Historical percentiles use preceding 120 calendar months, excluding the plotted month.
    # Revised-data context only: dates and historical revisions cannot establish genuine as-of vintages.
    for m in months:
        prior=[r['value'] for t,r in pe.items() if ordinal(m)-WINDOW<=ordinal(t)<ordinal(m)]
        recent=all(any(ordinal(t)==ordinal(m)-i for t in pe) for i in range(1,13))
        p=pe[m]['value'];price=idx[m]['value'];earn=price/p
        n=len(prior);qs=[quantile(prior,x) for x in (.1,.3,.5,.7,.9)] if n>=MIN and recent else None
        rank=100*(sum(x<p for x in prior)+.5*sum(x==p for x in prior))/n if qs else None
        points.append({'month':m,'index':price,'pe':p,'implied_earnings':earn,'prior_count':n,'rank':rank,'band_pe':qs,'bands':[earn*x for x in qs] if qs else None,'announced':max(pe[m]['announced'],idx[m]['announced'])})
    latest=points[-1] if points else None
    if not latest:reasons.append('無同月本益比與加權指數')
    elif (today-end(latest['month'])).days>MAX_AGE:reasons.append('最近配對月份逾期（超過75天）')
    if latest and latest['rank'] is None:reasons.append('過去120個月有效本益比不足108筆，或最近12個月不連續')
    if latest and any(max(d,default='')!=latest['month'] for d in maps.values()):reasons.append('最新本益比與指數月份不一致')
    if latest and (today-dt.date.fromisoformat(latest['announced'])).days<0:reasons.append('公告日期異常')
    return {'status':'VALID' if not reasons else 'UNKNOWN','reasons':reasons,'latest':latest,'valuation':bucket(latest['rank']) if not reasons else 'UNKNOWN','points':points,'window_months':WINDOW,'min_prior':MIN,'scope':'月資料；上市市場本益比代理加權指數估值，不是官方指數EPS；歷史修訂資料、非真正逐日即時或前瞻回測。','sources':SOURCES}
