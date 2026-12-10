"""Direct public US statistical APIs. No FRED redistribution required for these series.
BEA key remains in the collector environment; BLS version 1 is unregistered.
No silent substitution between unlike series or units.
"""
import datetime as dt,json,os,re,urllib.request,urllib.parse
import reliability as rel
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

def get_bls():
    def loader():
        year=dt.date.today().year
        req=urllib.request.Request(BLS_URL,data=json.dumps({'seriesid':list(BLS.values()),'startyear':str(year-9),'endyear':str(year)}).encode(),headers={'Content-Type':'application/json','User-Agent':'MacroResearch/15.0'})
        with urllib.request.urlopen(req,timeout=20) as res:raw=res.read(rel.MAX+1)
        if len(raw)>rel.MAX:raise ValueError('BLS response too large')
        return {'series':parse_bls(raw),'source':'BLS / public API v1','url':'https://www.bls.gov/developers/'}
    return rel.cached('US_DIRECT_BLS',loader,True)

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
      'PCEPILFE':('DPCCRG','index'),'DSPIC96':('A067RX','money'),'PSAVERT':('A072RC','percent')}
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
