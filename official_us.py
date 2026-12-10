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
