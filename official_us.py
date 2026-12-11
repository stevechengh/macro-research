"""Direct public US statistical APIs. No FRED redistribution required for these series.
BEA key remains in the collector environment; BLS version 1 is unregistered.
No silent substitution between unlike series or units.
"""
import datetime as dt,json,os,re,urllib.request,urllib.parse
import reliability as rel
import source_diagnostics as sd
BLS={'PAYEMS':'CES0000000001','UNRATE':'LNS14000000','CPIAUCSL':'CUSR0000SA0','CPILFESL':'CUSR0000SA0L1E','UEMPLT5':'LNS13008396','OPHNFB':'PRS85006093','ULCNFB':'PRS85006113','HOANBS':'PRS85006033'}
BLS_QUARTERLY={'OPHNFB','ULCNFB','HOANBS'}
BEA_TABLES={
'T10106':('Q',{'GDPC1':'gross domestic product','PCECC96':'personal consumption expenditures','GPDIC1':'gross private domestic investment','EXPGSC1':'exports','IMPGSC1':'imports','GCEC1':'government consumption expenditures and gross investment'}),
'T20806':('M',{'PCEC96':'personal consumption expenditures','PCEDGC96':'durable goods','PCESC96':'services'}),
'T20804':('M',{'PCEPILFE':'pce excluding food and energy'})}
BEA_IDS={k for _,m in BEA_TABLES.values() for k in m}
BLS_URL='https://api.bls.gov/publicAPI/v1/timeseries/data/'
BEA_URL='https://apps.bea.gov/api/data/'

def parse_bls(raw):
    j=json.loads(raw);out={};rev={v:k for k,v in BLS.items()}
    if j.get('status')!='REQUEST_SUCCEEDED':raise ValueError('BLS request unsuccessful')
    for item in j['Results']['series']:
        sid=item['seriesID'];key=rev.get(sid)
        if not key:continue
        obs=[]
        for r in item['data']:
            period=r.get('period','')
            if key in BLS_QUARTERLY:
                if not re.fullmatch(r'Q0[1-4]',period):continue
                month=(int(period[1:])-1)*3+1
            else:
                if not re.fullmatch(r'M(0[1-9]|1[0-2])',period):continue
                month=int(period[1:])
            obs.append((f"{r['year']}-{month:02}-01",r['value']))
        rows=rel.valid_rows(obs)
        if len(rows)>=2:out[key]=rows
    if not out:raise ValueError('No recognized BLS observations')
    return out

def _bls_window(start,end):
    req=urllib.request.Request(BLS_URL,data=json.dumps({'seriesid':list(BLS.values()),'startyear':str(start),'endyear':str(end)}).encode(),headers={'Content-Type':'application/json','User-Agent':'MacroResearch/15.1g'})
    with urllib.request.urlopen(req,timeout=20) as res:raw=res.read(rel.MAX+1)
    if len(raw)>rel.MAX:raise ValueError('BLS response too large')
    series=parse_bls(raw)
    if any(not start<=int(d[:4])<=end for rows in series.values() for d,_ in rows):raise ValueError('BLS returned data outside requested years')
    return {'series':series,'source':'BLS / public API v1','url':'https://www.bls.gov/developers/'}

def merge_bls(current,history):
    # Keep current observations authoritative. Never interpolate absent dates.
    result=dict(current)
    merged={k:dict(v) for k,v in current.get('series',{}).items()}
    for part in history:
        for k,rows in part.get('series',{}).items():
            if k not in merged:continue
            for d,v in rows:merged[k].setdefault(d,v)
    result['series']={k:sorted([d,v] for d,v in rows.items()) for k,rows in merged.items()}
    if any(len(result['series'][k])>len(v) for k,v in current.get('series',{}).items()):
        result['source']='BLS / public API v1 (historical windows; revised history, cached separately)'
    return result

def get_bls():
    year=dt.date.today().year
    current=rel.cached('US_DIRECT_BLS',lambda:_bls_window(year-9,year),True)
    if not current.get('series'):return current
    history=[]; warnings=[]
    fresh=current.get('state') in ('live','recent_cache')
    # Older non-overlapping ten-year windows; refresh at most monthly per window.
    # Failed historical calls are attempted only once per day, to limit unregistered API use.
    for end in range(year-10,1969,-10):
        start=max(1970,end-9); key=f'US_DIRECT_BLS_HISTORY_{start}_{end}'
        old=rel.readcache(key); attempt=rel.readcache(key+'_attempt') or {}
        now=dt.datetime.now(dt.timezone.utc)
        def recent(record,field,days):
            try:return 0<=(now-dt.datetime.fromisoformat(record[field])).total_seconds()<days*86400
            except (ValueError,KeyError,TypeError):return False
        if old and recent(old,'fetched',30):history.append(old);continue
        if not fresh or recent(attempt,'attempted',1):
            if old:history.append(old)
            warnings.append(f'{start}-{end}: historical refresh deferred')
            continue
        # Persist attempt marker even on failure (not a published dataset).
        rel.CACHE.mkdir(exist_ok=True)
        marker=rel.CACHE/(key+'_attempt.json'); tmp=marker.with_suffix('.tmp')
        tmp.write_text(json.dumps({'attempted':rel.iso()}));os.replace(tmp,marker)
        part=rel.cached(key,lambda s=start,e=end:_bls_window(s,e),True)
        if part.get('series'):history.append(part)
        if part.get('state') not in ('live','recent_cache'):warnings.append(f'{start}-{end}: historical refresh failed')
    result=merge_bls(current,history)
    if warnings:result['history_warning']='; '.join(warnings)
    return result

def parse_bea(raw,table):
    freq,mapping=BEA_TABLES[table];rev={v:k for k,v in mapping.items()};out={};j=json.loads(raw)
    result=j['BEAAPI']['Results']; data=result['Data']
    for r in data:
        name=str(r.get('LineDescription','')).strip().lower().replace(' (gdp)','').replace(' (pce)','');key=rev.get(name)
        if not key:continue
        unit=r.get('CL_UNIT','').lower();mult=str(r.get('UNIT_MULT',''))
        # BEA levels use billions, price indexes use units. Reject changed definitions.
        if table=='T20804':
            if 'index' not in unit or mult not in ('0',''):continue
        elif not ('chained' in unit and ('dollar' in unit or '$' in unit) and mult=='9'):continue
        p=re.fullmatch(r'(\d{4})(Q[1-4]|M(?:0[1-9]|1[0-2]))',r.get('TimePeriod',''))
        if not p or p[2][0]!=freq:continue
        month=(int(p[2][1:])-1)*3+1 if freq=='Q' else int(p[2][1:]);day=f'{p[1]}-{month:02}-01'
        out.setdefault(key,[]).append((day,r['DataValue']))
    out={k:rel.valid_rows(v) for k,v in out.items()};out={k:v for k,v in out.items() if len(v)>=2}
    if not out:raise ValueError('BEA table fields or units not recognized')
    return out

def get_bea(table,key):
    def loader():
        q=urllib.parse.urlencode({'UserID':key,'method':'GetData','datasetname':'NIPA','TableName':table,'Frequency':BEA_TABLES[table][0],'Year':'X','ResultFormat':'JSON'})
        try:
            req=urllib.request.Request(BEA_URL+'?'+q,headers={'User-Agent':'MacroResearch/15.0'})
            with urllib.request.urlopen(req,timeout=25) as res:raw=res.read(rel.MAX+1)
            if len(raw)>rel.MAX:raise ValueError('size')
            data=parse_bea(raw,table)
        except Exception as e:raise ValueError('BEA direct request/parse failed: '+type(e).__name__) from None
        return {'series':data,'source':'BEA / NIPA '+table,'url':'https://apps.bea.gov/iTable/'}
    return rel.cached('US_DIRECT_'+table,loader,True)

# BEA NIPA public flat files: series code + frequency, not approximate name matches.
# Monetary observations are in millions; publish billions to match the existing UI.
# Fail closed if the source's recent anchor magnitude no longer fits that contract.
BEA_FLAT_BASE='https://apps.bea.gov/national/Release/TXT/'
BEA_FLAT={
 'Q':{'GDPC1':('A191RX','money'),'GDP':('A191RC','money'),'PCECC96':('DPCERX','money'),
      'GPDIC1':('A006RX','money'),'EXPGSC1':('A020RX','money'),'IMPGSC1':('A021RX','money'),
      'GCEC1':('A822RX','money'),'PRFIC1':('A011RX','money'),'SLCEC1':('A829RX','money'),
      'Y033RX1Q020SBEA':('Y033RX','money'),'Y694RC1Q027SBEA':('Y694RC','money'),
      'CPROFIT':('A051RC','money')},
 'M':{'PCEC96':('DPCERX','money'),'PCEDGC96':('DDURRX','money'),'PCESC96':('DSERRX','money'),
      'PCEPILFE':('DPCCRG','index'),'DSPIC96':('A067RX','money'),'PSAVERT':('A072RC','percent'),'POPTHM':('B230RC','population_thousands')}
}
BEA_FLAT_IDS={k for m in BEA_FLAT.values() for k in m}

def parse_bea_flat(raw,freq):
    import csv,io,math
    mapping=BEA_FLAT[freq]; rev={code:(key,kind) for key,(code,kind) in mapping.items()}
    # Actual BEA documented flat-file columns: %SeriesCode,Period,Value.
    reader=csv.reader(io.StringIO(raw.decode('utf-8-sig')))
    header=[s.strip().lstrip('%').lower() for s in next(reader,[])]
    if not all(x in header for x in ('seriescode','period','value')):raise ValueError('Unexpected BEA flat-file header')
    c,p,v=(header.index(x) for x in ('seriescode','period','value'))
    obs={k:[] for k in mapping}
    for row in reader:
        if len(row)<=max(c,p,v):continue
        hit=rev.get(row[c].strip().upper())
        if not hit:continue
        key,kind=hit
        period=re.fullmatch(r'(\d{4})'+(r'Q([1-4])' if freq=='Q' else r'M(0[1-9]|1[0-2])'),row[p].strip())
        if not period:continue
        month=int(period[2]);month=(month-1)*3+1 if freq=='Q' else month
        try:n=float(row[v].strip().replace(',',''))
        except ValueError:continue
        if not math.isfinite(n):continue
        if kind=='money':n/=1000
        obs[key].append((f'{period[1]}-{month:02}-01',n))
    out={k:rel.valid_rows(v) for k,v in obs.items()}
    # Refuse unit mismatches rather than silently rescaling based on a guessed factor.
    anchor='GDP' if freq=='Q' else 'PCEC96'
    a=out[anchor]; lo,hi=(10000,100000) if freq=='Q' else (5000,60000)
    if len(a)<2 or not lo<=a[-1][1]<=hi:raise ValueError('BEA flat-file anchor missing or monetary unit mismatch (expected millions)')
    checked={}
    for key,rows in out.items():
        if len(rows)<2:continue
        kind=mapping[key][1];last=rows[-1][1]
        if kind=='index' and not 40<=last<=400:continue
        if kind=='percent' and not -30<=last<=70:continue
        if kind=='money' and not 0<last<=100000:continue
        if kind=='population_thousands' and (not 100000<=last<=500000 or any(not 50000<=v<=500000 for _,v in rows)):continue
        checked[key]=rows
    return checked

def get_bea_flat(freq):
    url=BEA_FLAT_BASE+'NipaData'+freq+'.txt'
    def loader():
        # Full history may exceed the ordinary API download limit; bound separately.
        req=urllib.request.Request(url,headers={'User-Agent':'MacroResearch/15.1b','Accept':'text/plain,*/*'})
        limit=120_000_000
        with urllib.request.urlopen(req,timeout=65) as res:raw=res.read(limit+1)
        if len(raw)>limit:raise ValueError('BEA flat file exceeds limit')
        return {'series':parse_bea_flat(raw,freq),'source':'BEA / NIPA public flat file '+freq+' (revised history)','url':url}
    return rel.cached('US_DIRECT_BEA_FLAT_'+freq,loader,True)

# Board release-page XML files (not the retiring DDP endpoint or FRED).
# Exact Board series codes; existing dashboard IDs remain stable.
FED_MAP={
    'h15':{'DFF':('RIFSPFF_N.D',1,-5,40),
           'DGS2':('RIFLGFCY02_N.B',1,-5,40),
           'DGS10':('RIFLGFCY10_N.B',1,-5,40)},
    'h10':{'DEXTAUS':('RXI_N.B.TA',1,1,200),
           'DTWEXBGS':('JRXWTFB_N.B',1,10,500)},
    'h41':{'WALCL':('RESPPMA_N.WW',1000000,1,100000000)},
}
FED_IDS={k for group in FED_MAP.values() for k in group}|{'T10Y2Y'}
FED_LABELS={'h15':'H.15 Selected Interest Rates','h10':'H.10 Foreign Exchange Rates','h41':'H.4.1 Factors Affecting Reserve Balances'}
FED_ZIP_LIMIT=256*1024*1024
FED_XML_LIMIT=1024*1024*1024


def parse_fed_xml(stream, group):
    """Stream selected SDMX-ML compact series only; no DOM or XML entity expansion."""
    from xml.parsers import expat
    import math
    mapping=FED_MAP[group]
    rev={spec[0]:(key,*spec[1:]) for key,spec in mapping.items()}
    observations={k:[] for k in mapping}; seen=set(); active=None; series_open=False
    invalid=set(); count=0
    parser=expat.ParserCreate(namespace_separator='}')
    def start(name, attrs):
        nonlocal active,series_open
        tag=name.rsplit('}',1)[-1]
        if tag=='Series':
            if series_open:raise ValueError('Unexpected nested Fed Series')
            series_open=True;active=None
            hit=rev.get(attrs.get('SERIES_NAME'))
            if hit:
                key,mult,lo,hi=hit
                if key in seen:raise ValueError('Duplicate Fed series: '+key)
                seen.add(key)
                try: correct=float(attrs.get('UNIT_MULT',''))==mult
                except ValueError: correct=False
                # H.15 percentages and H.4.1 USD millions must match metadata.
                unit=attrs.get('UNIT','')
                if group=='h15' and unit not in ('Percent:_Per_Year','Percent'):correct=False
                if group=='h41' and (unit!='Currency' or attrs.get('CURRENCY','USD')!='USD'):correct=False
                if not correct:invalid.add(key);return
                active=(key,lo,hi)
        elif tag=='Obs' and active:
            key,lo,hi=active
            # A = normal observation. ND / missing statuses never become zero.
            if attrs.get('OBS_STATUS')!='A':return
            day=attrs.get('TIME_PERIOD','')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):invalid.add(key);return
            try: value=float(attrs.get('OBS_VALUE',''))
            except ValueError:invalid.add(key);return
            if not math.isfinite(value) or not lo<=value<=hi:invalid.add(key);return
            # WALCL is already in millions, as required by the existing dashboard.
            try:
                if group=='h41' and dt.date.fromisoformat(day).weekday()!=2:invalid.add(key);return
            except ValueError:invalid.add(key);return
            observations[key].append((day,value))
    def end(name):
        nonlocal active,series_open
        if name.rsplit('}',1)[-1]=='Series':active=None;series_open=False
    def reject(*args):raise ValueError('Unexpected DTD/entity in Fed XML')
    parser.StartElementHandler=start;parser.EndElementHandler=end
    parser.StartDoctypeDeclHandler=reject;parser.ExternalEntityRefHandler=reject
    while True:
        block=stream.read(256*1024)
        if not block:break
        count+=len(block)
        if count>FED_XML_LIMIT:raise ValueError('Fed XML exceeds size limit')
        parser.Parse(block,False)
    parser.Parse(b'',True)
    result={k:rel.valid_rows(v) for k,v in observations.items() if k not in invalid}
    # A complete release group is required, so partial/invalid downloads cannot
    # replace a previously complete cached group. Other releases are independent.
    missing=set(mapping)-{k for k,v in result.items() if len(v)>=2}
    if missing:raise ValueError('Fed missing/invalid series: '+','.join(sorted(missing)))
    if group=='h15':
        two=dict(result['DGS2'])
        result['T10Y2Y']=[[day,round(val-two[day],6)] for day,val in result['DGS10'] if day in two]
        if len(result['T10Y2Y'])<2:raise ValueError('Fed insufficient common yield dates')
    return result


def parse_fed_zip(file, group):
    import zipfile
    with zipfile.ZipFile(file) as z:
        # Only the observations XML, not structure/schema or a similarly named file.
        wanted=group+'_data.xml'
        members=[x for x in z.infolist() if x.filename.rsplit('/',1)[-1].lower()==wanted]
        if len(members)!=1 or not 0<members[0].file_size<=FED_XML_LIMIT:
            raise ValueError('Fed data XML absent, ambiguous or too large')
        with z.open(members[0]) as stream:return parse_fed_xml(stream,group)


def get_fed(group):
    import tempfile,time
    if group not in FED_MAP:raise ValueError('Unknown Fed release')
    url=f'https://www.federalreserve.gov/releases/{group}/data/FRB_{group}_xml.zip'
    def loader():
        req=urllib.request.Request(url,headers={'User-Agent':'MacroResearch/15.1c','Accept':'application/zip,*/*'})
        start=time.monotonic();total=0
        # Disk-backed archive; keep only selected observations in memory/cache.
        with tempfile.TemporaryFile() as f:
            with urllib.request.urlopen(req,timeout=45) as response:
                while True:
                    block=response.read(256*1024)
                    if not block:break
                    total+=len(block)
                    if total>FED_ZIP_LIMIT or time.monotonic()-start>150:raise ValueError('Fed archive download limit exceeded')
                    f.write(block)
            f.seek(0);data=parse_fed_zip(f,group)
        return {'series':data,'source':'Federal Reserve Board / '+FED_LABELS[group]+' (latest revised history)','url':url}
    return rel.cached('US_DIRECT_FED_'+group,loader,True)

# V15.1d: original agency files, not Census API or FRED redistribution.
CENSUS_M3='https://www.census.gov/manufacturing/m3/prel/historical_data/histshts/naics/naicsnop.xlsx'
CENSUS_RETAIL='https://www.census.gov/retail/marts/www/adv44X72.txt'
CENSUS_MTIS='https://www.census.gov/mtis/www/data/text/timeseries1.xlsx'
DOL_CLAIMS='https://oui.doleta.gov/unemploy/claims.asp'
DEMAND_IDS={'DGORDER','RRSFS','ISRATIO','ICSA'}
DEMAND_GROUPS={'M3':'DGORDER','RETAIL':'RRSFS','MTIS':'ISRATIO','CLAIMS':'ICSA'}


def _xlsx_rows(raw):
    """Read data-only cells of ordinary OOXML workbooks with no new dependency."""
    import io,zipfile,posixpath,xml.etree.ElementTree as ET
    ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    rns='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>100_000_000:raise ValueError('XLSX expansion limit')
        def read(name):
            data=z.read(name)
            if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('Unexpected XML declaration')
            return ET.fromstring(data)
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(t.text or '' for t in si.iter(ns+'t')) for si in read('xl/sharedStrings.xml').findall(ns+'si')]
        links={r.attrib['Id']:r.attrib['Target'] for r in read('xl/_rels/workbook.xml.rels') if r.attrib.get('TargetMode')!='External'}
        for sheet in read('xl/workbook.xml').iter(ns+'sheet'):
            target=links.get(sheet.attrib.get(rns+'id'))
            if not target:continue
            name=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl',target))
            if not name.startswith('xl/worksheets/'):continue
            rows=[]
            for r in read(name).iter(ns+'row'):
                values={}
                for c in r.findall(ns+'c'):
                    col=re.match(r'([A-Z]+)',c.attrib.get('r',''))
                    if not col:continue
                    j=0
                    for ch in col[1]:j=j*26+ord(ch)-64
                    if j>100:continue
                    v=c.findtext(ns+'v',''); typ=c.attrib.get('t','')
                    if typ=='s':v=shared[int(v)] if v else ''
                    elif typ=='inlineStr':v=''.join(t.text or '' for t in c.iter(ns+'t'))
                    elif typ in ('e','b'):v=''
                    values[j-1]=v
                if values:rows.append([values.get(j,'') for j in range(max(values)+1)])
            yield sheet.attrib['name'], rows


def _num(v):
    import math
    try:n=float(str(v).strip().replace(',',''))
    except (ValueError,TypeError):return None
    return n if math.isfinite(n) else None


def _checked(obs, minimum, label):
    rows=rel.valid_rows(obs)
    if len(rows)<minimum:raise ValueError(label+' insufficient validated observations')
    return rows


def parse_m3(raw, minimum=24):
    obs=[]
    for _,rows in _xlsx_rows(raw):
        for row in rows:
            if len(row)<3 or str(row[0]).strip().upper()!='AMDMNO':continue
            year=str(row[1]).strip()
            if not re.fullmatch(r'\d{4}',year):continue
            for month,v in enumerate(row[2:14],1):
                n=_num(v)
                if n is not None and 100<=n<=10_000_000:obs.append((f'{year}-{month:02}-01',n))
    return _checked(obs,minimum,'Census M3 AMDMNO (SA, millions USD)')


def parse_nominal_retail(raw, minimum=24):
    text=raw.decode('utf-8-sig'); obs=[]; started=False
    lines=text.splitlines()
    if not any(re.search(r'RETAIL\s*&\s*FOOD\s+SERVICES',s,re.I) for s in lines[:6]):raise ValueError('Retail title mismatch')
    for s in lines:
        if re.search(r'SEASONAL\s+FACTORS',s,re.I):break
        cells=s.split()
        if cells==['YEAR','JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']:started=True;continue
        if not started or not cells or not re.fullmatch(r'\d{4}',cells[0]):continue
        if len(cells)>13:raise ValueError('Retail unexpected month columns')
        # Only the current/latest year can have a truncated tail. Interior missing
        # tokens (NA, N/A, etc.) retain their position and never shift the month.
        for month,v in enumerate(cells[1:],1):
            n=_num(v)
            if n is not None and 1000<=n<=10_000_000:obs.append((f'{cells[0]}-{month:02}-01',n))
    return _checked(obs,minimum,'Census MARTS total SA')


def real_retail(nominal,cpi,minimum=24):
    # RRSFS-equivalent methodology: millions of 1982-84 CPI-adjusted dollars.
    # No future fill/interpolation; use only identical observation months.
    prices=dict(cpi);obs=[]
    for day,val in nominal:
        p=prices.get(day)
        if p is not None and 10<=p<=1000 and val>0:obs.append((day,val*100/p))
    return _checked(obs,minimum,'Census MARTS / BLS CPI common months')


def _month_date(value, year=None):
    import calendar
    s=str(value).strip().replace('\xa0',' ')
    if year is not None:
        y=str(year).strip();y=y if re.fullmatch(r'\d{4}',y) else ''
        if y:
            for i in range(1,13):
                if s.lower().rstrip('.') in (calendar.month_name[i].lower(),calendar.month_abbr[i].lower(),str(i),f'{i:02}'):
                    return f'{y}-{i:02}-01'
    for fmt in ('%Y-%m-%d','%Y-%m','%m/%d/%Y','%m/%Y','%b %Y','%B %Y','%b-%Y','%B-%Y','%b-%y','%B %y','%b %y','%Y %b','%Y %B'):
        try:return dt.datetime.strptime(s,fmt).date().replace(day=1).isoformat()
        except ValueError:pass
    n=_num(s)
    if n is not None and 33000<=n<=80000:
        return (dt.date(1899,12,30)+dt.timedelta(days=int(n))).replace(day=1).isoformat()
    return None


def parse_mtis(raw, minimum=24):
    obs=[]
    for name,rows in _xlsx_rows(raw):
        if not re.search(r'inventor.*(?:to|/).*sales.*ratio',name,re.I):continue
        # Select the total-business column only; not manufacturers or retail.
        header=None
        for i,r in enumerate(rows[:35]):
            for j,v in enumerate(r):
                if re.sub(r'\s+',' ',str(v).strip()).lower()=='total business':
                    if header is not None:raise ValueError('Ambiguous MTIS total business column')
                    header=(i,j)
        if header is None:continue
        i,j=header;year=None
        for r in rows[i+1:]:
            if len(r)<=j:continue
            day=None
            prefix=r[:j]
            for v in prefix:
                if re.fullmatch(r'\d{4}',str(v).strip()):year=str(v).strip()
            # Prefer complete period over a month name paired with a year.
            for v in prefix:
                day=_month_date(v)
                if day:break
            if not day and year:
                for v in prefix:
                    day=_month_date(v,year)
                    if day:break
            n=_num(r[j])
            if day and n is not None and .1<=n<=10:obs.append((day,n))
    return _checked(obs,minimum,'Census MTIS adjusted total business ratio')


def _claims_form(html, today=None):
    """Discover public form fields instead of hard-coding unknown ASP parameters.
    Only submit a unique national/HTML query to the original government host.
    """
    from html.parser import HTMLParser
    from urllib.parse import urljoin,urlparse
    class Form(HTMLParser):
        def __init__(self):super().__init__(convert_charrefs=True);self.forms=[];self.f=None;self.sel=None;self.opt=None;self.radio=None;self.label=None
        def handle_starttag(self,t,attrs):
            a=dict(attrs)
            if t=='form':self.f={'attrs':a,'inputs':[],'selects':[],'labels':{}};self.forms.append(self.f);self.radio=None
            elif self.f is not None:
                if t=='label':self.label=a.get('for');self.radio=None
                if t=='input':
                    item=dict(a,label='');self.f['inputs'].append(item);self.radio=item if a.get('type','').lower()=='radio' else None
                elif t=='select':self.sel={'name':a.get('name',''),'id':a.get('id',''),'options':[]};self.f['selects'].append(self.sel);self.radio=None;self.opt=None
                elif t=='option' and self.sel is not None:self.opt={'value':a.get('value'),'text':'','selected':'selected' in a};self.sel['options'].append(self.opt)
        def handle_data(self,s):
            if self.opt is not None:self.opt['text']+=s
            elif self.radio is not None:self.radio['label']+=' '+s
            if self.f is not None and self.label:self.f['labels'][self.label]=self.f['labels'].get(self.label,'')+' '+s
        def handle_endtag(self,t):
            if t=='label':self.label=None;self.radio=None
            elif t=='option':self.opt=None
            elif t=='select':self.sel=None;self.opt=None
            elif t=='form':self.f=None;self.radio=None
    p=Form();p.feed(html);matches=[]; shapes=[]
    for f in p.forms:
        radios=[x for x in f['inputs'] if x.get('type','').lower()=='radio']
        def label(x):return ' '.join([x['label'],x.get('value',''),x.get('title',''),x.get('aria-label',''),f['labels'].get(x.get('id',''),'')])
        nat=[x for x in radios if re.search(r'\bnational\b',label(x),re.I) and not re.search(r'\bstate\b',label(x),re.I)]
        fmt=[x for x in radios if re.search(r'\bhtml\b',label(x),re.I) and not re.search(r'\bxml\b|spreadsheet',label(x),re.I)]
        shapes.append({'radios':len(radios),'national':len(nat),'html':len(fmt),'select_count':len(f["selects"])})
        if len(nat)!=1 or len(fmt)!=1:continue
        years=[]; details=[]
        for sel in f['selects']:
            opts={}
            for o in sel['options']:
                text=' '.join(o['text'].split()); value=o['value']
                # HTML option values can be the year even if the visible label is decorated.
                m=re.fullmatch(r'(?:year\s*)?((?:19|20)\d{2})',text,re.I)
                vm=re.fullmatch(r'((?:19|20)\d{2})',str(value or '').strip())
                y=m[1] if m else vm[1] if vm else None
                if m and vm and m[1]!=vm[1]:continue
                if y:opts[y]=value if value is not None else text
            details.append({'name':sd.label(sel['name']),'options':len(sel['options']),'year_count':len(opts),'first_year':min(opts,default=''),'last_year':max(opts,default='')})
            if len(opts)>=2 and sel['name']:years.append((sel['name'],opts))
        shapes[-1]={'radios':len(radios),'national':len(nat),'html':len(fmt),'selects':details}
        year=(today or dt.date.today()).year
        # DOL's actual form has JS-populated strtdate/enddate selects (two placeholders
        # each). The agency labels these as beginning/ending year (YYYY). Submit
        # the documented year values only for these exact verified field names.
        if len(years)!=2:
            names={x['name'] for x in f['selects']}
            if len(f['selects'])!=3 or names!={'strtdate','enddate','states[]'} or years:continue
            years=[('strtdate',{str(year-39):str(year-39),str(year-1):str(year-1)}),('enddate',{str(year-1):str(year-1),str(year):str(year)})]
            shapes[-1]['year_mode']='dynamic_year_fields'
        start,end=years
        # Identify names when explicit; otherwise agency page order is beginning then ending.
        if re.search(r'end|stop|toyear|^to$',start[0],re.I) and re.search(r'begin|start|from',end[0],re.I):start,end=end,start
        end_options=[int(y) for y in end[1] if int(y)<=year]
        if not end_options:continue
        ey=str(max(end_options)); starts=[int(y) for y in start[1] if int(y)<=int(ey)]
        if not starts:continue
        desired=int(ey)-39
        sy=str(min((y for y in starts if y>=desired),default=max(starts)))
        if int(sy)>=int(ey):continue
        fields={x['name']:x.get('value','') for x in f['inputs'] if x.get('name') and x.get('type','').lower()=='hidden'}
        for x in [nat[0],fmt[0]]:
            if not x.get('name'):break
            fields[x['name']]=x.get('value','on')
        else:
            fields[start[0]]=start[1][sy];fields[end[0]]=end[1][ey]
            submits=[x for x in f['inputs'] if x.get('type','').lower()=='submit' and x.get('name')]
            if len(submits)==1:fields[submits[0]['name']]=submits[0].get('value','')
            url=urljoin(DOL_CLAIMS,f['attrs'].get('action') or DOL_CLAIMS)
            if urlparse(url).scheme!='https' or urlparse(url).hostname!='oui.doleta.gov':raise ValueError('Unexpected DOL form target')
            matches.append((url,f['attrs'].get('method','get').lower(),fields))
    if len(matches)!=1:raise sd.StructureError('DOL national HTML form not uniquely recognized',{'format':'HTML','stage':'form','forms':shapes[:4]})
    return matches[0]


def parse_claims_html(html, minimum=52):
    from html.parser import HTMLParser
    class Tables(HTMLParser):
        def __init__(self):super().__init__(convert_charrefs=True);self.stack=[];self.tables=[]
        def handle_starttag(self,t,attrs):
            a=dict(attrs)
            if t=='table':self.stack.append({'rows':[],'r':None,'c':None})
            elif self.stack:
                s=self.stack[-1]
                if t=='tr':s['r']=[]
                elif t in ('td','th') and s['r'] is not None:s['c']=['',min(30,int(a.get('colspan','1') or 1)),min(20,int(a.get('rowspan','1') or 1))]
        def handle_data(self,v):
            if self.stack and self.stack[-1]['c'] is not None:self.stack[-1]['c'][0]+=' '+v
        def handle_endtag(self,t):
            if not self.stack:return
            s=self.stack[-1]
            if t in ('td','th') and s['c'] is not None and s['r'] is not None:s['r'].append(s['c']);s['c']=None
            elif t=='tr' and s['r'] is not None:s['rows'].append(s['r']);s['r']=None
            elif t=='table':self.tables.append(self.stack.pop()['rows'])
    p=Tables();p.feed(html);candidates=[]; structures=[]
    for tab in p.tables:
        grid=[];spans={}
        for r in tab:
            cells={j:v for j,(v,remaining) in spans.items()};spans={j:(v,n-1) for j,(v,n) in spans.items() if n>1};j=0
            for v,width,height in r:
                while j in cells:j+=1
                for k in range(j,j+width):
                    cells[k]=' '.join(v.split());
                    if height>1:spans[k]=(cells[k],height-1)
                j+=width
            grid.append([cells.get(k,'') for k in range(max(cells,default=-1)+1)])
        structures.append({'rows':len(grid),'headers':sd.headers(grid,4,12)})
        # Match the actual DOL two-level table. Dots in S.A./N.S.A. are
        # significant tokens; remove only abbreviation dots, not other words.
        def heading(v):
            return re.sub(r'\s+', ' ', re.sub(r'(?<=\b[a-z])\.(?=[a-z]\b|\s|$)', '', v.lower())).strip()
        def day_value(v):
            for fmt in ('%m/%d/%Y','%m/%d/%y','%Y-%m-%d','%m-%d-%Y','%b %d %Y','%B %d, %Y'):
                try:return dt.datetime.strptime(v.strip(),fmt).date()
                except ValueError:pass
            return None
        for i in range(min(15,len(grid))):
            for depth in (1,2,3):
                hdr=grid[i:i+depth]; body=grid[i+depth:];n=max(map(len,hdr),default=0)
                if not body or any(day_value(v) for r in hdr for v in r):continue
                names=[' '.join(dict.fromkeys(heading(r[j]) for r in hdr if len(r)>j and r[j])) for j in range(n)]
                # Only exact initial claims adjusted value; never NSA, factor or 4-week.
                sa=[j for j,name in enumerate(names) if re.fullmatch(r'initial claims? (?:sa|seasonally adjusted|seasonal adjusted)',name)]
                days=[j for j,name in enumerate(names) if re.fullmatch(r'(?:week\s*(?:ending|ended)(?: date)?|date)',name)]
                if len(sa)!=1:continue
                if not days:
                    # Observed national table has an intentionally blank first header.
                    # Require the documented paired NSA/SA/4-week and continued-claims
                    # structure before inferring a blank date column from weekly dates.
                    if not names or names[0] or not any(re.fullmatch(r'initial claims? nsa',v) for v in names) or not any(re.fullmatch(r'initial claims? sa 4.week',v) for v in names) or not any(re.fullmatch(r'continued claims? sa',v) for v in names):continue
                    probe=[day_value(r[0]) for r in body[:min(20,len(body))] if r]
                    if len([d for d in probe if d and d.weekday()==5])<min(2,minimum):continue
                    days=[0]
                if len(days)!=1:continue
                obs=[]
                for r in body:
                    if len(r)<=max(sa[0],days[0]):continue
                    day=day_value(r[days[0]]);v=_num(r[sa[0]])
                    if day and day.weekday()==5 and v is not None and 1000<=v<=20_000_000 and v.is_integer():obs.append((day.isoformat(),v))
                rows=rel.valid_rows(obs)
                if len(rows)>=minimum:candidates.append(rows)
    if not candidates:raise sd.StructureError('DOL SA initial claims/date columns not recognized',{'format':'HTML','stage':'result','tables':structures[-4:]})
    best=max(candidates,key=len)
    if any(len(c)==len(best) and c!=best for c in candidates):raise ValueError('Ambiguous DOL claims series')
    # Prevent accepting a state/unadjusted table if the national report layout changes.
    if len(best)>1 and not any((dt.date.fromisoformat(b[0])-dt.date.fromisoformat(a[0])).days==7 for a,b in zip(best,best[1:])):raise ValueError('DOL missing weekly observations')
    return best


def _get_claims():
    import http.cookiejar
    from urllib.parse import urlencode
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    headers={'User-Agent':'MacroResearch/15.1d','Accept':'text/html,*/*'}
    def request(url,data=None):
        req=urllib.request.Request(url,data=data,headers=headers)
        with opener.open(req,timeout=35) as res:raw=res.read(rel.MAX+1)
        if len(raw)>rel.MAX:raise ValueError('DOL response limit')
        return raw.decode('utf-8-sig',errors='replace')
    url,method,fields=_claims_form(request(DOL_CLAIMS))
    def query(values):
        encoded=urlencode(values)
        if method=='post':html=request(url,encoded.encode())
        elif method=='get':html=request(url+('&' if '?' in url else '?')+encoded)
        else:raise ValueError('Unsupported DOL form method')
        rows=parse_claims_html(html)
        validate_claims_history(rows,dt.date.today())
        return rows
    rows=query(fields); today=dt.date.today()
    diagnostics=[{'stage':'historical query','count':len(rows),'last':rows[-1][0]}]
    # Try a shorter query on the same verified dynamic year fields, not an invented endpoint.
    # Only accept a complete extension if overlapping weeks agree (same revision).
    if not sd.freshness('ICSA',dt.date.fromisoformat(rows[-1][0]),'W',today)['recent_observation'] and {'strtdate','enddate'}<=fields.keys():
        try:
            recent=query(dict(fields,strtdate=str(today.year-1),enddate=str(today.year)))
            rows=extend_claims(rows,recent,today)
            diagnostics.append({'stage':'short query','count':len(recent),'last':recent[-1][0],'merged_last':rows[-1][0]})
        except Exception as e:diagnostics.append({'stage':'short query','error':type(e).__name__+': '+str(e)[:180]})
    return rows,diagnostics


def validate_claims_history(rows,today):
    audit=sd.period_audit(rows,'W',today,id='ICSA')
    if len(rows)<52 or audit['missing_periods']>max(2,len(rows)*.02) or audit['duplicates'] or audit['misaligned_dates'] or any(dt.date.fromisoformat(d).weekday()!=5 or dt.date.fromisoformat(d)>today or not (1000<=v<=20_000_000 and float(v).is_integer()) for d,v in rows):
        raise sd.StructureError('DOL invalid weekly history',{'format':'HTML','stage':'result','count':len(rows),'first':rows[0][0] if rows else '', 'last':rows[-1][0] if rows else ''})
    return audit


def extend_claims(history,recent,today):
    old=dict(history); new=dict(recent); overlap=old.keys()&new.keys()
    if len(overlap)<8 or any(old[d]!=new[d] for d in overlap):raise ValueError('DOL short query revision/overlap mismatch')
    if recent[-1][0]<=history[-1][0]:return history
    result=sorted([list(x) for x in (old|new).items()]);validate_claims_history(result,today)
    # The new tail must be contiguous, not merely increase the last date.
    tail=[x for x in result if x[0]>=history[-1][0]]
    if any((dt.date.fromisoformat(b[0])-dt.date.fromisoformat(a[0])).days!=7 for a,b in zip(tail,tail[1:])):raise ValueError('DOL new tail has missing weeks')
    return result


def get_demand(group, bls=None):
    urls={'M3':CENSUS_M3,'RETAIL':CENSUS_RETAIL,'MTIS':CENSUS_MTIS,'CLAIMS':DOL_CLAIMS}
    labels={'M3':'U.S. Census Bureau / M3 (AMDMNO, SA, current USD millions)',
            'RETAIL':'U.S. Census Bureau / MARTS (SA total) + BLS CPI-U (SA), locally deflated, millions of 1982-84 dollars',
            'MTIS':'U.S. Census Bureau / MTIS adjusted total business inventories/sales ratio',
            'CLAIMS':'U.S. Department of Labor / ETA national initial claims, SA, week ending Saturday'}
    def loader():
        if group=='M3':rows=parse_m3(rel.download(urls[group]))
        elif group=='MTIS':
            return get_mtis_history(rel.download)
        elif group=='CLAIMS':
            rows,diagnostics=_get_claims()
            import claims_release
            sources={}
            if not sd.freshness('ICSA',dt.date.fromisoformat(rows[-1][0]),'W')['recent_observation']:
                rows,sources,attempts=claims_release.extend(rows,rel.download,dt.date.today())
                diagnostics.append({'stage':'official PDF tail','attempts':attempts,'added_dates':sources})
                validate_claims_history(rows,dt.date.today())
            age=(dt.date.today()-dt.date.fromisoformat(rows[-1][0])).days
            return {'series':{'ICSA':rows},'source':labels[group]+(' (HTML history + PDF releases; mixed vintages)' if sources else ' (revised history)'),'url':urls[group],'source_diagnostics':diagnostics,'observation_sources':sources,'history_warning':f'Latest observation {age} days old; historical only until current freshness passes' if not sd.freshness('ICSA',dt.date.fromisoformat(rows[-1][0]),'W')['recent_observation'] else ('PDF tail contains mixed vintages' if sources else '')}
        elif group=='RETAIL':
            if not bls or bls.get('state') not in ('live','recent_cache') or not bls.get('series',{}).get('CPIAUCSL'):raise ValueError('Valid current BLS CPI required for real retail sales')
            rows=real_retail(parse_nominal_retail(rel.download(urls[group])),bls['series']['CPIAUCSL'])
        else:raise ValueError('Unknown demand group')
        return {'series':{DEMAND_GROUPS[group]:rows},'source':labels[group]+' (latest revised history)','url':urls[group]}
    return rel.cached('US_DIRECT_DEMAND_'+group,loader,True)

MTIS_ARCHIVE='https://www.census.gov/mtis/historic_releases.html'
MTIS_CURRENT='https://www.census.gov/mtis/www/mtis_current.xlsx'

def parse_mtis_release(raw):
    """Table 1, adjusted Total business, reported ratios; corroborate against sales/inventory.
    Never derive a substitute ratio or read the not-adjusted table."""
    candidates=[]; shapes=[]
    for name,rows in _xlsx_rows(raw):
        shapes.append({'sheet':sd.label(name),'header_preview':sd.headers(rows,12,14)})
        for i,r in enumerate(rows[:25]):
            heading=' '.join(str(v).lower() for v in r)
            if not ('table 1' in heading and 'sales' in heading and 'inventor' in heading):continue
            for j in range(i+1,min(i+12,len(rows))):
                hdr=rows[j]; ratio=[k for k,v in enumerate(hdr) if re.search(r'inventor.*sales.*ratio',str(v),re.I)]
                if len(ratio)!=1:continue
                c=ratio[0]
                for h in range(j+1,min(j+5,len(rows))):
                    datecells=rows[h]; dates=[_month_date(re.sub(r'(?<=[A-Za-z])\.(?=\s)','',str(datecells[k]))) if k<len(datecells) else None for k in range(c,c+3)]
                    if not all(dates) or len(set(dates))!=3:continue
                    d0,d1,d2=[dt.date.fromisoformat(d) for d in dates]
                    if d0.year*12+d0.month-(d1.year*12+d1.month)!=1 or d2.year!=d0.year-1 or d2.month!=d0.month:continue
                    adjusted=False
                    for r2 in rows[h+1:min(h+22,len(rows))]:
                        label=' '.join(str(v) for v in r2[:max(1,c-6)]).strip().lower()
                        if re.search(r'\bnot\s+adjusted\b',label):break
                        if re.search(r'^adjusted(?:\s|[1¹]|$)',label):adjusted=True;continue
                        if not adjusted or not re.search(r'^total\s+business\b',label):continue
                        if len(r2)<c+3 or c<6:continue
                        v=[_num(x) for x in r2[c-6:c+3]]
                        if len(v)!=9 or any(x is None for x in v):continue
                        if any(not .1<=v[k+6]<=10 or v[k]<=0 or v[k+3]<=0 or abs(v[k+3]/v[k]-v[k+6])>.011 for k in range(3)):continue
                        candidates.append(sorted(zip(dates,v[6:])));break
    unique=[]
    for c in candidates:
        if c not in unique:unique.append(c)
    if len(unique)!=1:raise sd.StructureError('Census MTIS release Table 1 adjusted total business not uniquely recognized',{'format':'XLSX','sheets':shapes[:4]})
    return [[d,v] for d,v in unique[0]]


def get_mtis_history(download):
    """Long workbook remains primary. Only add absent dates from explicitly dated releases.
    Such observations are mixed release vintages, not a latest-revised or point-in-time panel."""
    rows=parse_mtis(download(CENSUS_MTIS)); merged=dict(rows); details=[]; warnings=[]; added={}
    audit=sd.period_audit(rows,'M'); missing=set(audit['missing_examples']); today=dt.date.today()
    if audit['recent_observation'] and not missing:return {'series':{'ISRATIO':rows},'source':'U.S. Census Bureau / MTIS adjusted total business inventories/sales ratio (latest revised history)','url':CENSUS_MTIS}
    # Archive link paths are verified from the official historical release index.
    from html.parser import HTMLParser
    class A(HTMLParser):
        def __init__(self):super().__init__();self.urls=[]
        def handle_starttag(self,tag,attrs):
            if tag!='a':return
            u=urllib.parse.urljoin(MTIS_ARCHIVE,dict(attrs).get('href',''));p=urllib.parse.urlsplit(u)
            m=re.fullmatch(r'/mtis/historical/mtis_?(\d{2})(\d{2})\.xlsx',p.path,re.I)
            if p.scheme=='https' and p.hostname=='www2.census.gov' and m and 1<=int(m[2])<=12:
                d=f'20{m[1]}-{m[2]}-01';self.urls.append((d,u))
    try:
        a=A();a.feed(download(MTIS_ARCHIVE).decode('utf-8',errors='replace')); urls=sorted(set(a.urls),reverse=True)
    except Exception as e:urls=[];warnings.append('archive index: '+rel.error_text(e))
    # Current release tables link on the official MTIS current report.
    try:
        r=parse_mtis_release(download(MTIS_CURRENT)); d=max(x[0] for x in r)
        if d>today.replace(day=1).isoformat():raise ValueError('MTIS current period in future')
        for day,v in r:
            if day not in merged:merged[day]=v;added[day]=MTIS_CURRENT
        details.append({'release_period':d,'state':'parsed','url':MTIS_CURRENT})
    except Exception as e:details.append({'release_period':'current','state':'failed','error':rel.error_text(e),**({'structure':e.detail} if hasattr(e,'detail') else {})})
    def preceding(d):
        x=dt.date.fromisoformat(d);return (x-dt.timedelta(days=1)).replace(day=1).isoformat()
    selected=[(d,u) for d,u in urls if d>rows[-1][0] or d in missing or preceding(d) in missing][:6]
    for d,u in selected:
        try:
            r=parse_mtis_release(download(u))
            if max(x[0] for x in r)!=d:raise ValueError('MTIS archive period mismatch')
            for day,v in r:
                if day not in merged:merged[day]=v;added[day]=u
            details.append({'release_period':d,'state':'parsed','url':u})
        except Exception as e:details.append({'release_period':d,'state':'failed','error':rel.error_text(e),**({'structure':e.detail} if hasattr(e,'detail') else {})})
    if added:warnings.append('Added dates from dated official releases; mixed vintages, not a single revised history')
    if not added or any(x['state']=='failed' for x in details):warnings.append('Archive supplementation incomplete; preserve original validated workbook')
    return {'series':{'ISRATIO':rel.valid_rows(merged.items())},'source':'U.S. Census Bureau / MTIS adjusted total business inventories/sales ratio'+(' (workbook + dated releases; mixed vintages)' if added else ' (workbook)'), 'url':CENSUS_MTIS,'history_warning':' | '.join(warnings),'source_diagnostics':[{'format':'XLSX','archive':MTIS_ARCHIVE,'added_dates':added,'attempts':details}]}
