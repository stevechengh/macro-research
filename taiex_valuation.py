"""Monthly FSC open datasets, only TAIEX valuation. No individual-stock or other market data.
Metadata: https://data.gov.tw/dataset/104039 and /104142, Government Open Data License v1.
Revised historical series; publication date metadata is not a complete historical vintage.
"""
import calendar,csv,datetime as dt,io,json,math,re,statistics,unicodedata
import reliability as rel
import valuation_history as vh
import goodinfo_valuation as gi
import independent_valuation as iv
SOURCES={'pe':{'dataset':'104039','field':'本益比','name':'證期局 t24 上市股票每股市值、本益比、週轉率之比較'},'index':{'dataset':'104142','field':'台灣加權指數','name':'證期局 t30 各國證券市場股價指數比較（月底）'}}
for v in SOURCES.values():
    v.update(url='https://stat.fsc.gov.tw/api/v1/public/datasets/'+v['dataset']+'/export',metadata='https://data.gov.tw/dataset/'+v['dataset'],license='政府資料開放授權條款第1版 https://data.gov.tw/license')
T36={'dataset':'103937','field':'台灣','name':'證期局 t36 各國證券市場本益比比較（台灣）','url':'https://stat.fsc.gov.tw/api/v1/public/datasets/103937/export','metadata':'https://data.gov.tw/dataset/103937','license':'政府資料開放授權條款第1版 https://data.gov.tw/license'}
WINDOW=120; MIN=108; MAX_AGE=75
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

DGBAS_BASE='https://nstatdb.dgbas.gov.tw/dgbasAll/webMain.aspx?sdmx/'
DGBAS={
 'pe':{'table':'A110401010','name':'上市股票平均每股市值及獲利概況','labels':['本益比','本益比(%)','本益比(倍)']},
 'index':{'table':'A110501010','name':'各國證券市場股價指數比較','labels':['台灣加權指數','台灣加權指數(點)','台灣加權指數(月底)','台灣加權指數(月底)(點)']},
}
for spec in DGBAS.values():
    spec['url']=DGBAS_BASE+spec['table']+'/'
    spec['license']='主計總處政府網站資料開放宣告 https://www.stat.gov.tw/cp.aspx?n=3164'
    spec['scope']='公開統計 API；原始公告日未提供，僅記錄取得日；修訂歷史資料'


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

def parse(raw,kind,field_override=None):
    # Strict header matching; never guess column position or average individual stock P/E.
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp950')
    reader=csv.reader(io.StringIO(text));header=[norm(x) for x in next(reader,[])];field=field_override or SOURCES[kind]['field']
    required=['年月','公告日期',field]
    if any(header.count(k)!=1 for k in required):raise ValueError('FSC '+kind+' unexpected header')
    i,j,k=(header.index(x) for x in required);seen={};skipped=0;observed=set()
    for row in reader:
        if not any(norm(x) for x in row):continue
        if len(row)!=len(header):raise ValueError('FSC row width mismatch')
        m=period(row[i]);s=norm(row[i]);v=norm(row[k]).replace(',','')
        if m is None:
            if re.fullmatch(r'(?:\d{2,4}年?|\d{3,4}00)',s):skipped+=1;continue # annual rows not monthly observations
            raise ValueError('FSC invalid monthly period')
        observed.add(m)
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
    return {'rows':list(sorted(seen.values(),key=lambda r:r['month'])),'skipped':skipped,'observed_months':sorted(observed)}

def parse_dgbas(raw,kind,observed_on):
    """Documented DGBAS API-JSON full table. Select by metadata, never column number.
    Monthly IDs only; year and quarter records are never converted to months.
    Acquisition day is not the original release date.
    """
    spec=DGBAS[kind];doc=json.loads(raw)
    if not isinstance(doc,dict) or 'structure' not in doc:raise ValueError('DGBAS response missing structure; top-level keys: '+str(sorted(doc)[:12] if isinstance(doc,dict) else type(doc).__name__))
    structure=doc['structure']
    if norm(structure['name'])!=norm(spec['name']):raise ValueError('DGBAS table title mismatch')
    dims=structure['dimensions'];series=dims['series'];obs=dims['observation']
    if not isinstance(series,list) or not series:raise ValueError('DGBAS series dimensions missing')
    if isinstance(obs,list):
        if len(obs)!=1:raise ValueError('DGBAS ambiguous time dimension')
        obs=obs[0]
    # Documentation: series index uses zero-based positions of dimension values, not their IDs.
    if len(series)>1 and any(len(x['values'])!=1 for x in series[1:]):raise ValueError('DGBAS unexpected multiple classifications')
    vals=series[0]['values'];matches=[i for i,x in enumerate(vals) if norm(x['name']) in spec['labels']]
    if len(matches)!=1:raise ValueError('DGBAS required indicator name missing/ambiguous; available: '+str([x.get('name') for x in vals])[:180])
    key=':'.join(map(str,[matches[0]]+[0]*(len(series)-1)))
    entries=doc['data']['series'][key]['observations'];time_values=obs['values']
    if not isinstance(entries,dict):raise ValueError('DGBAS unsupported observation structure')
    today=dt.date.fromisoformat(observed_on);rows={};observed=set();skipped=0
    for pos,cell in entries.items():
        if not re.fullmatch(r'0|[1-9][0-9]*',str(pos)) or int(pos)>=len(time_values):raise ValueError('DGBAS invalid observation position')
        tid=str(time_values[int(pos)]['id']);m=re.fullmatch(r'(\d{4})-M(0?[1-9]|1[0-2])',tid)
        if not m:continue
        month=f'{int(m[1]):04}-{int(m[2]):02}'
        if end(month)>today:continue
        if month in observed:raise ValueError('DGBAS duplicate monthly period')
        observed.add(month)
        if cell is None or cell==[]:skipped+=1;continue
        if not isinstance(cell,list):raise ValueError('DGBAS invalid observation cell')
        v=cell[0]
        if v is None or (isinstance(v,str) and norm(v) in ('','-','--','—','…','...','N/A','NA','不適用')):skipped+=1;continue
        if isinstance(v,bool):raise ValueError('DGBAS nonnumeric cell')
        n=float(str(v).replace(',',''))
        if not math.isfinite(n) or n>(500 if kind=='pe' else 1000000):raise ValueError('DGBAS value out of bounds')
        if n<=0:
            if kind=='pe':skipped+=1;continue
            raise ValueError('DGBAS invalid index')
        rows[month]={'month':month,'value':n,'announced':None,'observed_on':observed_on}
    if not rows:raise ValueError('DGBAS no monthly observations')
    return {'rows':sorted(rows.values(),key=lambda r:r['month']),'observed_months':sorted(observed),'skipped':skipped,'selected_label':vals[matches[0]]['name']}

def load_dgbas(spec,kind,today):
    """Try full table then metadata-selected monthly request per official API manual §4,6."""
    try:return {**parse_dgbas(rel.download(spec['url']),kind,today.isoformat()),'query_mode':'full_table','query_url':spec['url']}
    except Exception as first:
        first_error=rel.error_text(first)
    try:
        meta=json.loads(rel.download(spec['url']+'all'))
        if not isinstance(meta,dict) or 'structure' not in meta:raise ValueError('DGBAS metadata missing structure; keys: '+str(sorted(meta)[:12] if isinstance(meta,dict) else type(meta).__name__))
        structure=meta['structure'];series=structure['dimensions']['series']
        if norm(structure['name'])!=norm(spec['name']):raise ValueError('DGBAS table title mismatch')
        if not series or any(len(x['values'])!=1 for x in series[1:]):raise ValueError('DGBAS ambiguous classifications')
        matches=[x for x in series[0]['values'] if norm(x['name']) in spec['labels']]
        if len(matches)!=1:raise ValueError('DGBAS indicator missing/ambiguous; available: '+str([x.get('name') for x in series[0]['values']])[:150])
        ids=[str(matches[0]['id'])]+[str(x['values'][0]['id']) for x in series[1:]]
        if any(not re.fullmatch(r'[1-9][0-9]*',x) for x in ids):raise ValueError('DGBAS unsupported dimension identifier')
        last=today.replace(day=1)-dt.timedelta(days=1)
        url=spec['url']+'.'.join(ids)+'.M&startTime='+str(last.year-21)+'-M1&endTime='+str(last.year)+'-M'+str(last.month)
        return {**parse_dgbas(rel.download(url),kind,today.isoformat()),'query_mode':'monthly_filtered','query_url':url,'full_table_error':first_error}
    except Exception as second:
        # Public table tree lists PE as item 4 and TAIEX as item 1. These are
        # query candidates only; strict title/indicator/time validation is mandatory.
        last=today.replace(day=1)-dt.timedelta(days=1)
        selector={'pe':'4','index':'1'}[kind]
        url=spec['url']+selector+'.M&startTime='+str(last.year-21)+'-M1&endTime='+str(last.year)+'-M'+str(last.month)
        try:return {**parse_dgbas(rel.download(url),kind,today.isoformat()),'query_mode':'direct_monthly_candidate','query_url':url,'full_table_error':first_error,'metadata_error':rel.error_text(second)}
        except Exception as third:raise ValueError('full: '+first_error+'; metadata: '+rel.error_text(second)+'; direct monthly: '+rel.error_text(third)) from third


def preserve_history(old,new,kind):
    """Retain only omitted older months of the same source. Do not fill explicit gaps,
    resurrect invalid observations or silently combine conflicting vintages.
    """
    if not old or not old.get('rows') or not new.get('rows'):return new
    a={r['month']:r for r in old['rows']};b={r['month']:r for r in new['rows']};overlap=set(a)&set(b)
    # New releases may revise values. In that case keep new data only, no unverified splice.
    if len(overlap)<2 or any(abs(a[m]['value']-b[m]['value'])>(.011 if kind=='pe' else .02) for m in overlap):return {**new,'retained_months':0,'history_note':'No splice: insufficient or revised overlap'}
    observed=set(new.get('observed_months',b));earliest=min(observed)
    retained={m:r for m,r in a.items() if m<earliest and m not in observed}
    return {**new,'rows':sorted([*retained.values(),*b.values()],key=lambda r:r['month']),'retained_months':len(retained),'history_note':'Older omitted rows retained after overlap check'}

def t36_supplement(primary,extra):
    """Separate provenance, never fill explicit missing months or incompatible values."""
    a={r['month']:r for r in primary.get('rows',[])};b={r['month']:r for r in extra.get('rows',[])}
    common=sorted(set(a)&set(b));bad=[m for m in common if abs(a[m]['value']-b[m]['value'])>.011]
    info={'source':T36,'state':extra.get('state'),'count':len(b),'overlap':len(common),'mismatches':bad,'error':extra.get('error',''),'first':min(b,default=None),'last':max(b,default=None),'status':'BLOCKED'}
    if bad:return {**primary,'source_conflict':True,'t36_diagnostics':info}
    if len(common)<2 or extra.get('state') not in ('live','recent_cache'):return {**primary,'t36_diagnostics':info}
    # Original t24 remains authoritative in overlapping and explicitly missing periods.
    # Supplement only older omitted months; cannot make a stale latest t24 fresh.
    observed=set(primary.get('observed_months',a));older={m:{**r,'source_dataset':'103937'} for m,r in b.items() if m<min(observed) and m not in observed}
    info.update(status='PASS',retained=len(older))
    return {**primary,'rows':sorted([*older.values(),*a.values()],key=lambda r:r['month']),'t36_diagnostics':info}


def collect(enabled=True):
    result={};history={}
    for k,src in SOURCES.items():
        for family,spec,dest,key in [('FSC',src,result,'FSC_TAIEX_'+k),('DGBAS',DGBAS[k],history,'DGBAS_TAIEX_'+k)]:
            if not enabled:r={'state':'failed','error':'no-network build','rows':[]}
            else:
                def loader():
                    new=vh.fsc_load(spec,k,parse,norm) if family=='FSC' else load_dgbas(spec,k,dt.datetime.now(TZ_TW).date())
                    new=preserve_history(rel.readcache(key),new,k)
                    if family=='FSC':
                        try:
                            seed=vh.seed(k,parse)
                            if seed:
                                merged=preserve_history(seed,new,k)
                                new={**merged,'seed_sha256':seed['seed_sha256'],'seed_retrieved_on':seed['seed_retrieved_on']}
                        except Exception as e:new={**new,'seed_error':rel.error_text(e)}
                    return new
                r=rel.cached(key,loader,bool((rel.readcache(key) or {}).get('restored_from_archive')))
            if family=='DGBAS' and enabled:
                try:
                    seed=iv.read_seed(k,dt.datetime.now(TZ_TW).date())
                    if seed:
                        if not r.get('rows'):r={**r,**seed,'state':'manual_seed'}
                        else:r={**preserve_history(seed,r,k),'seed_sha256':seed['seed_sha256'],'seed_retrieved_on':seed['seed_retrieved_on']}
                except Exception as e:r={**r,'seed_error':rel.error_text(e)}
            if family=='FSC' and k=='pe' and enabled and len(r.get('rows',[]))<180:
                extra=rel.cached('FSC_TAIEX_T36',lambda:vh.fsc_load(T36,'pe',lambda raw,kind:parse(raw,kind,T36['field']),norm))
                r=t36_supplement(r,extra)
            dest[k]={**spec,**{a:r[a] for a in ('state','error','fetched','rows','skipped','selected_label','retained_months','history_note','observed_months','query_mode','query_url','full_table_error','pagination_note','reported_total','seed_sha256','seed_retrieved_on','seed_error','source_conflict','metadata_error','t36_diagnostics') if a in r}}
            dest[k].setdefault('rows',[])
    daily=rel.cached('TWSE_TAIEX_DAILY',lambda:vh.preserve_daily(rel.readcache('TWSE_TAIEX_DAILY'),parse_daily(rel.download(DAILY['url']),dt.datetime.now(TZ_TW).date())),bool((rel.readcache('TWSE_TAIEX_DAILY') or {}).get('restored_from_archive'))) if enabled else {'state':'failed','error':'no-network build','rows':[]}
    doc={'schema_version':3,'sources':result,'history':history,'daily':{**DAILY,**{k:daily[k] for k in ('state','error','fetched','rows','retained_days') if k in daily},'rows':daily.get('rows',[])}}
    doc['goodinfo']={'schema_version':1,'source':gi.SOURCE,'authorization_attested':False,'state':'DISABLED','monthly':[],'daily':[]}
    doc['independent_policy']='OFFICIAL_ONLY_V1'
    return doc

def quantile(vals,p):
    a=sorted(vals);x=(len(a)-1)*p;i=int(x);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(x-i)
def bucket(p):return 'VERY_LOW' if p<10 else 'LOW' if p<30 else 'FAIR' if p<70 else 'HIGH' if p<90 else 'VERY_HIGH'
def evaluate_official(doc,asof):
    today=dt.date.fromisoformat(asof[:10]);maps={};reasons=[];diagnostics={};families={}
    if doc.get('schema_version') not in (1,2,3):raise ValueError('valuation schema')
    for family,srcs,objs in [('FSC',SOURCES,doc['sources']),('DGBAS',DGBAS,doc.get('history',{}))]:
        bykind={}
        for k,src in srcs.items():
            obj=objs.get(k)
            if obj is None:
                if family=='FSC' or doc.get('schema_version') in (2,3):raise ValueError('missing valuation source')
                bykind[k]={};continue
            if any(obj.get(n)!=v for n,v in src.items()):raise ValueError('valuation source identity mismatch')
            seen={};all_months=set()
            for r in obj.get('rows',[]):
                m=r['month'];n=r['value'];a=dt.date.fromisoformat(r['announced'] if family=='FSC' else r['observed_on'])
                if family=='DGBAS' and r.get('announced') is not None:raise ValueError('DGBAS release date must be unknown')
                if not isinstance(n,(int,float)) or isinstance(n,bool) or not math.isfinite(n) or not 0<n<=(500 if k=='pe' else 1000000) or not re.fullmatch(r'\d{4}-\d{2}',m) or a<end(m) or m in all_months:raise ValueError('invalid valuation record')
                all_months.add(m)
                if end(m)<=today and a<=today:seen[m]={**r,'provider':family,'available_on':a.isoformat()}
            bykind[k]=seen
            diagnostics[family+'_'+k]={'state':obj.get('state'),'count':len(seen),'first':min(seen,default=None),'last':max(seen,default=None),'error':obj.get('error',''),'retained_months':obj.get('retained_months',0),'url':obj.get('query_url',src['url']),'query_mode':obj.get('query_mode'),'full_table_error':obj.get('full_table_error',''),'pagination_note':obj.get('pagination_note',''),'reported_total':obj.get('reported_total'),'seed_sha256':obj.get('seed_sha256'),'seed_retrieved_on':obj.get('seed_retrieved_on'),'seed_error':obj.get('seed_error',''),'metadata_error':obj.get('metadata_error',''),'t36_diagnostics':obj.get('t36_diagnostics')}
        families[family]=bykind
    f,g=families['FSC'],families['DGBAS'];cross={}
    t36=doc['sources']['pe'].get('t36_diagnostics')
    if t36:diagnostics['FSC_t36']={**t36,'query_mode':'official backup; older omitted months only','error':str(t36.get('error',''))+'；重疊 '+str(t36['overlap'])+' 月；衝突 '+str(len(t36['mismatches']))+' 月；'+t36['status']}
    for k in SOURCES:
        overlap=sorted(set(f[k])&set(g[k]));tol=.011 if k=='pe' else .02
        mismatch=[{'month':m,'fsc':f[k][m]['value'],'dgbas':g[k][m]['value']} for m in overlap if abs(f[k][m]['value']-g[k][m]['value'])>tol]
        cross[k]={'overlap':len(overlap),'mismatches':mismatch,'tolerance':tol,'status':'PASS' if len(overlap)>=2 and not mismatch else 'WARN'}
    compatible=all(c['status']=='PASS' for c in cross.values())
    # Only after both indicators match, splice complementary months. FSC wins overlaps
    # (original announcement date is available). No cross-source substitution otherwise.
    for k in SOURCES:
        explicit_missing=set(doc['sources'][k].get('observed_months',[]))-set(r['month'] for r in doc['sources'][k].get('rows',[]))
        maps[k]={**({m:r for m,r in g[k].items() if m not in explicit_missing} if compatible else {}),**f[k]}
    if not compatible and any(g[k] for k in SOURCES):diagnostics['history_gate']='BLOCKED: insufficient/mismatched overlapping data; FSC only'
    elif compatible:diagnostics['history_gate']='PASS: DGBAS and FSC overlap checked'
    else:diagnostics['history_gate']='FSC only; DGBAS unavailable'
    pe,idx=maps['pe'],maps['index'];months=sorted(set(pe)&set(idx));points=[]
    paired_ord={ordinal(m) for m in months}
    # Historical percentiles use preceding 120 calendar months, excluding the plotted month.
    # Revised-data context only: dates and historical revisions cannot establish genuine as-of vintages.
    for m in months:
        prior=[r['value'] for t,r in pe.items() if ordinal(m)-WINDOW<=ordinal(t)<ordinal(m)]
        recent=all(ordinal(m)-i in paired_ord for i in range(1,13))
        paired_count=sum(ordinal(m)-WINDOW<=t<ordinal(m) for t in paired_ord)
        p=pe[m]['value'];price=idx[m]['value'];earn=price/p
        n=len(prior);qs=[quantile(prior,x) for x in (.1,.3,.5,.7,.9)] if n>=MIN and paired_count>=MIN and recent else None
        rank=100*(sum(x<p for x in prior)+.5*sum(x==p for x in prior))/n if qs else None
        points.append({'month':m,'index':price,'pe':p,'implied_earnings':earn,'prior_count':n,'prior_paired_count':paired_count,'rank':rank,'band_pe':qs,'bands':[earn*x for x in qs] if qs else None,'announced':max(pe[m]['announced'],idx[m]['announced']) if pe[m]['announced'] and idx[m]['announced'] else None,'available_on':max(pe[m]['available_on'],idx[m]['available_on']),'providers':{'pe':pe[m]['provider'],'index':idx[m]['provider']}})
    for p in points:
        if pe[p['month']].get('source_dataset'):p['pe_source_dataset']=pe[p['month']]['source_dataset']
    latest=points[-1] if points else None
    if not latest:reasons.append('無同月本益比與加權指數')
    elif (today-end(latest['month'])).days>MAX_AGE:reasons.append('最近配對月份逾期（超過75天）')
    if latest and latest['rank'] is None:reasons.append('過去120個月有效同月配對不足108筆，或最近12個月不連續')
    if latest and any(max(d,default='')!=latest['month'] for d in maps.values()):reasons.append('最新本益比與指數月份不一致')
    if latest:
        for k in SOURCES:
            family=latest['providers'][k];obj=(doc['sources'] if family=='FSC' else doc['history'])[k]
            if obj.get('state') not in ('live','recent_cache'):reasons.append(k+'：最新資料來源未成功更新')
    if any(c['mismatches'] for c in cross.values()) or any(doc['sources'][k].get('source_conflict') for k in SOURCES):reasons.append('官方來源重疊數值不一致，暫停估值調整')
    if not compatible and any(g[k] for k in SOURCES) and (not latest or latest['rank'] is None or (today-end(latest['month'])).days>MAX_AGE):reasons.append('主計總處歷史資料與證期局重疊月份不足或數值不一致，禁止混接')
    return {'status':'VALID' if not reasons else 'UNKNOWN','reasons':reasons,'latest':latest,'valuation':bucket(latest['rank']) if not reasons else 'UNKNOWN','points':points,'window_months':WINDOW,'min_prior':MIN,'scope':'月資料；上市市場本益比代理加權指數估值，不是官方指數EPS；歷史修訂資料、非真正逐日即時或前瞻回測。','sources':SOURCES,'history_sources':DGBAS,'diagnostics':diagnostics,'crosscheck':cross,'daily_index':evaluate_daily(doc,asof),'index_history':[{'month':m,'index':r['value']} for m,r in sorted(idx.items())]}


def evaluate(doc,asof):
    official=evaluate_official(doc,asof)
    if doc.get('independent_policy')=='OFFICIAL_ONLY_V1':
        if (doc.get('goodinfo') or {}).get('authorization_attested') or (doc.get('goodinfo') or {}).get('monthly') or (doc.get('goodinfo') or {}).get('daily'):raise ValueError('Independent policy forbids Goodinfo public inputs')
        return {**official,'active_source':'OFFICIAL','independent_policy':'OFFICIAL_ONLY_V1','goodinfo_status':{'state':'NOT_REQUIRED','authorized':False,'monthly_count':0,'daily_count':0}}
    return gi.evaluate(doc,official,asof)
