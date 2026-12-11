"""V15.2 QA: inspect published payloads and execute reproducible checks.
PASS is scoped to a named test, never a certification of all economic values.
No network, credentials, simulated source observations, or investment predictions.
"""
import datetime as dt, json, math, pathlib, subprocess, hashlib
from urllib.parse import urlparse
import source_diagnostics as sd

ROOT=pathlib.Path(__file__).resolve().parent
STATES=('PASS','WARN','FAIL','NOT_TESTED','BLOCKED')
# Dated official reference observations, used ONLY for comparison, never as input/fill.
# Fed official table, All Banks SA, Q3 2026, checked 2026-12-11.
REFERENCES={'DRBLACBS':('2026-07-01',1.27,'https://www.federalreserve.gov/releases/chargeoff/delallsa.htm'),
            'DRCLACBS':('2026-07-01',2.62,'https://www.federalreserve.gov/releases/chargeoff/delallsa.htm'),
            'ICSA':('2026-12-05',193000,'https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20261767.pdf'),
            'TW_SCORE':('2026-10-01',40,'https://www.ndc.gov.tw/nc_332_40723'),
            'TW_CPI':('2026-11-01',2.53,'https://www.dgbas.gov.tw/News_Content.aspx?n=3602&s=236918'),
            'TW_GDP':('2026-07-01',14.39,'https://www.dgbas.gov.tw/News_Content.aspx?n=3602&s=236908'),
            'TW_PMI':('2026-11-01',58.6,'https://www.ndc.gov.tw/nc_333_40730')}
BOUNDS={'UNRATE':(0,100),'TW_UNEMP':(0,100),'TW_PMI':(0,100),'TW_NMI':(0,100),'TW_SCORE':(9,45),
        'ICSA':(1000,20_000_000),'DRBLACBS':(0,100),'DRCLACBS':(0,100),'TW_OLD_SHARE':(0,100),
        'TW_DEP_RATIO':(0,300),'TW_POP_DIRECT':(15e6,30e6),'TW_WORKAGE_DIRECT':(6e6,26e6),
        'TW_HOURS_DIRECT':(20,350),'TW_PROD_DIRECT':(10,500),'POPTHM':(100000,500000)}
GROWTH_IDS={'CPIAUCSL','CPILFESL','PAYEMS','GDPC1','PCECC96','GPDIC1','PCEC96','RRSFS','DSPIC96','PCEPILFE','OPHNFB','ULCNFB','TW_IP','TW_EXPORT','TW_PROD_DIRECT','TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_COST'}

def check(id,group,status,scope,detail,**evidence):
    assert status in STATES
    return dict(id=id,group=group,status=status,scope=scope,detail=detail,evidence=evidence)

def close(x,y,tol=1e-8):return math.isclose(x,y,rel_tol=tol,abs_tol=tol)

def validate_rows(rows,freq,today,id):
    errors=[];prev=None
    if not isinstance(rows,list):return ['rows not array']
    for i,r in enumerate(rows):
        try:
            if not isinstance(r,list) or len(r)!=2:raise ValueError('row shape')
            d,v=r; day=dt.date.fromisoformat(d)
            if day.isoformat()!=d or day>today or (prev is not None and d<=prev):raise ValueError('date/order/duplicate/future')
            if type(v) not in (int,float) or not math.isfinite(v):raise ValueError('non-finite/non-numeric')
            if freq in ('M','Q') and (day.day!=1 or freq=='Q' and day.month not in (1,4,7,10)):raise ValueError('period alignment')
            if id=='ICSA' and (day.weekday()!=5 or not float(v).is_integer()):raise ValueError('claims weekday/integer')
            if id in BOUNDS and not BOUNDS[id][0]<=v<=BOUNDS[id][1]:raise ValueError('sanity range')
            prev=d
        except (TypeError,ValueError,OverflowError) as e:
            if len(errors)<8:errors.append(f'row {i}: {e}')
    return errors

def reference_growth(rows,freq,mode):
    # Independent calendar-date lookup, no dependence on JS array position.
    n=12 if mode=='yoy' else 3 if freq=='Q' else 1
    power={'saar':4,'maar':12}.get(mode,1)
    lookup=dict(rows);out=[]
    for d,v in rows:
        day=dt.date.fromisoformat(d);p=day.year*12+day.month-1-n
        old=lookup.get(f'{p//12:04}-{p%12+1:02}-01')
        if old is None or old<=0 or v<=0:continue
        val=((v/old)**power-1)*100
        if math.isfinite(val):out.append([d,val])
    return out

def run_node(script,*args,input=None):
    try:
        p=subprocess.run(['node',str(ROOT/script),*map(str,args)],cwd=ROOT,input=input,text=True,capture_output=True,timeout=25)
        return ('PASS' if p.returncode==0 else 'FAIL'),p.stdout,p.stderr[:400]
    except FileNotFoundError:return 'BLOCKED','','Node.js unavailable'
    except subprocess.TimeoutExpired:return 'FAIL','','Node timeout'

def build_report(out,health,run_suites=True,today=None):
    out=pathlib.Path(out);today=today or dt.date.fromisoformat(health['generated'][:10]);checks=[];series={};rows_by={};records={};freqs={};digests={}
    def add(*args,**kw):checks.append(check(*args,**kw))
    for path,meta in sorted(health['sources'].items()):
        if not path.startswith(('us/','tw/')):continue
        f=out/'data'/path
        try:
            raw=f.read_bytes();r=json.loads(raw);digests[path]=hashlib.sha256(raw).hexdigest()
        except (OSError,ValueError):
            add('file:'+path,'QA-01','FAIL','published artifact','Cannot read published JSON');continue
        ids={path[3:-5]:meta.get('series_audit',{})} if path.startswith('us/') else meta.get('series_audit',{})
        for id,audit in ids.items():
            rows=r.get('rows',[]) if path.startswith('us/') else r.get('series',{}).get(id,[])
            freq=audit.get('frequency');q=health.get('data_quality',{}).get('series',{}).get(id,{})
            disabled=meta.get('reason_code')=='not_approved';state=r.get('state');valid_state=state in ('live','recent_cache','fallback_cache')
            errors=validate_rows(rows,freq,today,id)
            if not isinstance(rows,list):rows=[]
            if len(rows)!=audit.get('count'):errors.append('health observation count mismatch')
            if rows and not errors and (audit.get('first')!=rows[0][0] or audit.get('last')!=rows[-1][0]):errors.append('health date range mismatch')
            if state!=meta.get('state'):errors.append('health collection state mismatch')
            if rows and not valid_state:errors.append('data on failed source')
            if rows and (not r.get('source') or urlparse(r.get('url','')).scheme!='https'):errors.append('missing provenance metadata')
            if id.startswith('TW_') and id in ('TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO') and rows and not errors:
                provenance=r.get('observation_sources',{});
                if set(provenance)!={d for d,v in rows} or any(urlparse(u).hostname!='www.ris.gov.tw' for u in provenance.values()):errors.append('monthly population provenance mismatch')
            structural='FAIL' if errors else 'BLOCKED' if not rows else 'PASS'
            historical=structural=='PASS' and valid_state
            current=historical and state in ('live','recent_cache') and audit.get('recent_observation') is True and 'INVALID_STRUCTURE' not in q.get('flags',[])
            series[id]={'structure':structural,'collection_state':state,'quality_status':q.get('status'),'current_data_eligible':bool(current),'historical_data_eligible':bool(historical),'numeric_reference':'NOT_TESTED','count':len(rows),'first':audit.get('first'),'last':audit.get('last'),'errors':errors,'not_approved':disabled}
            if historical:rows_by[id]=rows;records[id]=r;freqs[id]=freq
    bad=[k for k,v in series.items() if v['structure']=='FAIL'];blocked=[k for k,v in series.items() if v['structure']=='BLOCKED' and not v['not_approved']]
    add('QA-01.1','QA-01','FAIL' if bad else 'BLOCKED' if not rows_by else 'WARN' if blocked else 'PASS','published JSON structure','Date, count, numeric sanity and provenance metadata; not independent source identity',failed=bad,missing_configured=blocked,checked=len(rows_by),disabled=sum(v['not_approved'] for v in series.values()))
    stale=[k for k,v in series.items() if v['historical_data_eligible'] and not v['current_data_eligible']]
    add('QA-01.2','QA-01','BLOCKED' if not rows_by else 'WARN' if stale or blocked else 'PASS','freshness gate','Separate historical eligibility and current-data eligibility; age policy unchanged',historical_only=stale,missing_configured=blocked)
    for id,(day,expected,url) in REFERENCES.items():
        actual=dict(rows_by.get(id,[])).get(day);st='BLOCKED' if actual is None else 'PASS' if close(actual,expected) else 'WARN'
        if id in series:series[id]['numeric_reference']=st
        add('REF:'+id,'QA-01',st,'dated official reference','Single observation cross-check, mismatch may be a later revision; not full source validation',period=day,expected=expected,actual=actual,reference_checked='2026-12-11',url=url)
    add('QA-01.3','QA-01','NOT_TESTED','independent source verification','Full series identity, official raw units, seasonal adjustment and independent value comparisons are not yet verified for every sequence')
    # Actual published yield-spread identity and date intersection.
    ids=['DGS10','DGS2','T10Y2Y']
    if all(k in rows_by for k in ids):
        a,b,c=(dict(rows_by[k]) for k in ids);dates=a.keys()&b.keys();diff=[d for d in dates if d not in c or not close(c[d],a[d]-b[d])];extra=set(c)-dates
        if diff or extra:
            series['T10Y2Y'].update(current_data_eligible=False,historical_data_eligible=False)
        add('QA-02.1','QA-02','FAIL' if diff or extra else 'PASS','actual published values','10Y minus 2Y, same date; percentage points',compared=len(dates),mismatches=len(diff)+len(extra),examples=sorted(set(diff)|extra)[:8])
    else:add('QA-02.1','QA-02','BLOCKED','actual published values','Missing yield spread inputs')
    ids=['TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO']
    if all(k in rows_by for k in ids):
        a,b,c,d=(dict(rows_by[k]) for k in ids);dates=a.keys()&b.keys()&c.keys()&d.keys();diff=[k for k in dates if b[k]<=0 or b[k]>a[k] or not close(d[k],(a[k]-b[k])/b[k]*100,1e-5) or c[k]>100*(a[k]-b[k])/a[k]+1e-5];extra=set.union(*(set(x) for x in (a,b,c,d)))-dates
        if diff or extra:
            for k in ('TW_OLD_SHARE','TW_DEP_RATIO'):series[k].update(current_data_eligible=False,historical_data_eligible=False)
        add('QA-02.2','QA-02','FAIL' if diff or extra else 'PASS','actual published values','Dependency ratio identity and old-age share upper bound; raw 65+ counts not independently checked',compared=len(dates),mismatches=len(diff)+len(extra),examples=sorted(set(diff)|extra)[:8])
    else:add('QA-02.2','QA-02','BLOCKED','actual published values','Missing Taiwan population inputs')
    payload={k:{'rows':rows_by[k],'freq':freqs[k]} for k in sorted(GROWTH_IDS&rows_by.keys()) if freqs[k] in ('M','Q')}
    if run_suites:
        st,stdout,err=run_node('qa_checks.js',out/'index.html',input=json.dumps(payload))
        count=0;differences=[];tested=0
        if st=='PASS':
            try:
                result=json.loads(stdout);tested=result['fixture_checks']
                for k,o in payload.items():
                    for mode in ('yoy','qoq','saar') if o['freq']=='Q' else ('yoy','mom','maar'):
                        want=reference_growth(o['rows'],o['freq'],mode);got=result['results'][k][mode];count+=len(want)
                        if len(want)!=len(got) or any(a[0]!=b[0] or not close(a[1],b[1]) for a,b in zip(want,got)):differences.append(k+':'+mode)
                if differences:st='FAIL'
            except (ValueError,KeyError,TypeError) as e:st='FAIL';err=type(e).__name__
        add('QA-02.3','QA-02',st if st!='PASS' or count else 'BLOCKED','actual embedded JS vs independent Python','YoY, MoM, QoQ, annualized growth on actual published series',series_count=len(payload),compared=count,mismatches=differences,error=err[:200])
        add('QA-02.4','QA-02',st if st!='PASS' else 'PASS','synthetic fixtures','Missing/duplicate/zero base, annualization, weekly averages and correlation',assertions=tested)
    else:
        add('QA-02.3','QA-02','NOT_TESTED','actual embedded JS vs independent Python','Runner not invoked')
        add('QA-02.4','QA-02','NOT_TESTED','synthetic fixtures','Runner not invoked')
    # Exercise production deflation against independently specified fixture results.
    if run_suites:
        import official_us as direct
        try:
            rr=direct.real_retail([['2025-01-01',200],['2025-02-01',300],['2025-03-01',400]],[['2025-01-01',200],['2025-03-01',250]],minimum=2)
            deflation_ok=rr==[['2025-01-01',100.0],['2025-03-01',160.0]]
            add('QA-02.6','QA-02','PASS' if deflation_ok else 'FAIL','synthetic production deflation','Known inputs; missing CPI month excluded')
        except Exception as e:add('QA-02.6','QA-02','FAIL','synthetic production deflation',type(e).__name__)
    else:add('QA-02.6','QA-02','NOT_TESTED','synthetic production deflation','Runner not invoked')
    add('QA-02.5','QA-02','NOT_TESTED','independent raw inputs','Real retail deflation against separately downloaded nominal sales and CPI; no raw nominal sales in published snapshot')
    suites={'test_engine.js':'QA-03','test_calibration.js':'QA-03','test_causality.js':'QA-03','test_multi_cycle.js':'QA-03','test_scenario.js':'QA-03','test_linkage.js':'QA-03','test_backtest.js':'QA-04','test_market.js':'QA-06'}
    for script,group in suites.items():
        st,stdout,err=run_node(script) if run_suites else ('NOT_TESTED','','')
        add('fixture:'+script,group,st,'synthetic engine regression','Existing module regression; no empirical model certification',error=err[:200])
    add('QA-03.1','QA-03','NOT_TESTED','empirical economic logic','Full economic theory and causal validity require independent empirical research; revised-data model report is separate')
    add('QA-04.1','QA-04','BLOCKED' if 'USREC' not in rows_by or not health.get('archive_configured') else 'NOT_TESTED','point-in-time backtest','Official recession labels and as-of vintages required for leakage-controlled empirical evaluation',labels_available='USREC' in rows_by,vintage_archive=bool(health.get('archive_configured')))
    for name,r in health.get('research_coverage',{}).items():
        add('coverage:'+name,'QA-04','BLOCKED' if not r.get('common_count') else 'PASS' if r.get('research_eligible') else 'WARN','coverage threshold only','Continuous sample gate, not backtest performance',longest=r.get('longest_contiguous_periods'),minimum=r.get('minimum_research_periods'),current_window_eligible=r.get('current_window_eligible'))
    add('QA-05.1','QA-05','NOT_TESTED','rendered research report','End-to-end numeric citations, narrative consistency and opposing evidence not automatically validated')
    add('QA-06.1','QA-06','NOT_TESTED','actual market and ETF','Actual total-return datasets and historical sensitivity estimates not independently validated; manual imports remain user data')
    shell=['index.html','sw.js','manifest.webmanifest','icon-192.png','icon-512.png','apple-touch-icon.png'];missing=[x for x in shell if not (out/x).is_file()];add('QA-07.1','QA-07','FAIL' if missing else 'PASS','static build artifact','Required static files exist',missing=missing)
    add('QA-07.2','QA-07','NOT_TESTED','deployed system','Real HTTPS, PWA, browser/mobile runtime, scheduled deployment and offline behavior require deployment/browser tests')
    counts={s:sum(c['status']==s for c in checks) for s in STATES}
    groups={g:{s:sum(c['group']==g and c['status']==s for c in checks) for s in STATES} for g in ('QA-01','QA-02','QA-03','QA-04','QA-05','QA-06','QA-07')}
    return {'schema_version':1,'patch':health['patch'],'generated':health['generated'],'scope':'bounded QA; not economic model certification','overall':'FAIL' if counts['FAIL'] else 'INCOMPLETE' if counts['WARN']+counts['NOT_TESTED']+counts['BLOCKED'] else 'PASS','counts':counts,'groups':groups,'checks':checks,'series':series,'payload_sha256':digests,'numeric_validation':'partial_reference_only','not_vintage':True}
