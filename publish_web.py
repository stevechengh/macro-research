"""Build static site using permitted data only. Never publish raw cache or secrets."""
import argparse, concurrent.futures as cf, datetime as dt, json, os, pathlib, shutil, re
import reliability as rel
import market_data as market
import official_us as direct
import official_market as om
import source_diagnostics as sd
import qa_engine as qa
import model_validation as mv
from archive_integrity import audit_targets
import prediction_archive as pa
import research_report as rr
import verification_bundle as vb
import release_acceptance as ra
import official_tw
import market_verification as mkv
import model_identity as mi
import taiex_valuation as tv
import decision_dashboard as dd
ROOT=pathlib.Path(__file__).resolve().parent
CONFIG=json.loads((ROOT/'web_config.json').read_text())
def declared_ids(html):
    # Read only the actual US indicator catalog, never unrelated chart/rule arrays.
    block=re.search(r"const\s+defs\s*=\s*\[(.*?)\]\.map\(",html,re.S)
    if not block: raise ValueError('Missing US indicator catalog')
    ids=re.findall(r"\['([A-Z0-9]+)','[^'\n]+','[MQWD]','(?:level|yoy)','(?:core|extra|meta)','[^'\n]+'",block.group(1))
    if not ids or len(ids)!=len(set(ids)):raise ValueError('Invalid US indicator catalog')
    if len(ids)!=len(re.findall(r"\['[A-Z0-9]+','",block.group(1))):raise ValueError('Unrecognized US indicator definition')
    return set(ids)
HTML=(ROOT/'index.html').read_text(encoding='utf-8')
ALL=declared_ids(HTML) | market.FRED_IDS
US_FREQ=dict(re.findall(r"\['([A-Z0-9]+)','[^'\n]+','([MQWD])','(?:level|yoy)','(?:core|extra|meta)'",re.search(r"const\s+defs\s*=\s*\[(.*?)\]\.map\(",HTML,re.S).group(1)))
US_FREQ.update({k:'D' for k in market.FRED_IDS if k not in US_FREQ})
# FRED/third-party rights may restrict automated retrieval, software use and redistribution.
# The operator must affirm authorization for the actual list, not merely availability of a URL.
def approved(var, candidates):
    val=os.getenv(var,'').strip()
    if val=='APPROVED_CANDIDATES': return set(candidates)
    requested={s.strip() for s in val.split(',') if s.strip()}
    if not requested<=set(candidates): raise ValueError('Invalid approved list: '+var)
    return requested

def save(p,j):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(j,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')

def blocked(reason,reason_code='source_error'):return {'state':'failed','error':reason,'reason_code':reason_code,'attempted':rel.iso()}

def safe_record(r):
    # Whitelist public fields; errors come from fixed network locations (no secrets).
    out={k:r[k] for k in ('rows','series','source','url','fetched','attempted','state','error','symbol','month','reason_code','history_warning','source_diagnostics','observation_sources') if k in r}
    return out

def months(n=13):
    d=dt.date.today(); x=d.year*12+d.month-1
    return [f'{(x-i)//12:04}-{(x-i)%12+1:02}' for i in range(n)]

def build(out, collect=True):
    out=pathlib.Path(out).resolve()
    if out==ROOT or ROOT in out.parents and out.name not in ('_site','site_test'):raise ValueError('Use _site or site_test for build output')
    if out.exists():
        if not (out/'data'/'health.json').is_file(): raise ValueError('Refusing to overwrite a non-build directory')
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in ('index.html','manifest.webmanifest','sw.js','icon-192.png','icon-512.png','apple-touch-icon.png'):
        shutil.copy2(ROOT/name,out/name)
    (out/'.nojekyll').touch()
    fred=approved('FRED_APPROVED_SERIES',CONFIG['fred_candidates']) if collect else set()
    twse=approved('TWSE_APPROVED_SYMBOLS',CONFIG['twse_candidates']) if collect else set()
    status={};jobs=[];coverage_rows={}
    direct_results={}
    if collect:
        official_tw.reset_payroll_list()
        try: direct_results['BLS']=direct.get_bls()
        except Exception as e: direct_results['BLS']=blocked(type(e).__name__)
        for freq in direct.BEA_FLAT:
            try:direct_results['BEA_FLAT_'+freq]=direct.get_bea_flat(freq)
            except Exception as e:direct_results['BEA_FLAT_'+freq]=blocked(type(e).__name__)
        # Releases are independent; run bounded archive downloads concurrently.
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            pending={pool.submit(direct.get_fed,g):g for g in direct.FED_MAP}
            for future in cf.as_completed(pending):
                g=pending[future]
                try:direct_results['FED_'+g]=future.result()
                except Exception as e:direct_results['FED_'+g]=blocked(type(e).__name__)
        # Four independent keyless demand/labor sources. Retail uses validated BLS CPI.
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            pending={pool.submit(direct.get_demand,g,direct_results.get('BLS')):g for g in direct.DEMAND_GROUPS}
            for future in cf.as_completed(pending):
                g=pending[future]
                try:direct_results['DEMAND_'+g]=future.result()
                except Exception as e:direct_results['DEMAND_'+g]=blocked(type(e).__name__)
        for group in om.GROUPS:
            try:direct_results['MARKET_'+group]=om.get_market(group)
            except Exception as e:direct_results['MARKET_'+group]=blocked(type(e).__name__)
        key=os.getenv('BEA_API_KEY','').strip()
        if key:
            for table in direct.BEA_TABLES:
                try:direct_results[table]=direct.get_bea(table,key)
                except Exception as e:direct_results[table]=blocked(type(e).__name__)
    direct_by_id={}
    for group,r in direct_results.items():
        for id,rows in r.get('series',{}).items():
            item={k:v for k,v in r.items() if k!='series'}|{'rows':rows}
            if group.startswith('BEA_FLAT_'):item['source']+=' / '+direct.BEA_FLAT[group[-1]][id][0]
            if group.startswith('FED_'):
                g=group[4:]
                code=direct.FED_MAP[g].get(id,('same-date DGS10 minus DGS2',))[0]
                item['source']+=' / '+code
                if item.get('state')=='fallback_cache':item['reason_code']='fed_fallback_cache'
            if group.startswith('DEMAND_') and item.get('state')=='fallback_cache':item['reason_code']='demand_fallback_cache'
            old=direct_by_id.get(id)
            if not old or (old.get('state') not in ('live','recent_cache') and item.get('state') in ('live','recent_cache')):direct_by_id[id]=item
    # Delete revoked cached series before saving a new Actions cache.
    if collect and rel.CACHE.exists():
        for f in rel.CACHE.glob('*.json'):
            name=f.stem
            if name.startswith('US_') and not name.startswith('US_DIRECT_') and name[3:] not in fred:f.unlink()
            if name.startswith('TWSE_') and name[5:].split('_')[0] not in twse:f.unlink()
    def record(path,r):
        r=safe_record(r);save(out/'data'/path,r);status[path]={'state':r.get('state','failed'),'fetched':r.get('fetched',''),'error':r.get('error',''),'reason_code':r.get('reason_code','' if r.get('state') in ('live','recent_cache') else 'source_error'),'observation_count':len(r.get('rows',[])) if 'rows' in r else sum(len(v) for v in r.get('series',{}).values()),'series_ids':sorted(r.get('series',{})),'source':r.get('source',''),'url':r.get('url','')}
        def period(rows):
            dates=sorted(x[0] for x in rows if isinstance(x,(list,tuple)) and len(x)>=2 and isinstance(x[0],str))
            return {'first':dates[0] if dates else '', 'last':dates[-1] if dates else '', 'count':len(dates)}
        if 'history_warning' in r:status[path]['history_warning']=r['history_warning']
        if 'source_diagnostics' in r:status[path]['source_diagnostics']=r['source_diagnostics']
        if 'observation_sources' in r:status[path]['observation_sources']=r['observation_sources']
        if path.startswith('us/'):
            key=path.split('/')[-1].removesuffix('.json'); rows=r.get('rows',[])
            status[path]['series_audit']=sd.period_audit(rows,US_FREQ[key],id=key)
            if r.get('state') in ('live','recent_cache') and rows:coverage_rows[key]=rows
        if 'rows' in r:status[path]['observation_period']=period(r['rows'])
        if 'series' in r:status[path]['series_periods']={k:period(v) for k,v in sorted(r['series'].items())}
        if path.startswith('tw/'):
            group=path.split('/')[-1].removesuffix('.json'); expected=rel.TW_SOURCES[group][3]
            present=r.get('series',{}); audit={}
            for k in expected:
                vals=present.get(k,[]);
                if r.get('state') in ('live','recent_cache') and vals:coverage_rows[k]=vals
                dates=[dt.date.fromisoformat(x[0]) for x in vals]; freq='Q' if group in ('gdp','exp') else 'M'; step=3 if freq=='Q' else 1
                periods=[d.year*12+d.month-1 for d in dates]; gaps=sum(max(0,(b-a)//step-1) for a,b in zip(periods,periods[1:])); valid=bool(dates) and 0 <= (dt.date.today()-dates[-1]).days <= (180 if freq=='Q' else 90)
                # These are sanity screens, not independent confirmation of source units.
                percent_ids={'TW_GDP','TW_CONS','TW_INV','TW_GOV_DIRECT','TW_CPI','TW_UNEMP','TW_RATE','TW_OLD_SHARE','TW_DEP_RATIO'}
                index_ids={'TW_LEAD','TW_COIN','TW_IP','TW_COST','TW_ORDER','TW_PMI','TW_NMI','TW_STOCK','TW_PROD_DIRECT'}
                raw_unit='%' if k in percent_ids else 'index' if k in index_ids else 'people' if k in ('TW_POP_DIRECT','TW_WORKAGE_DIRECT') else 'hours' if k=='TW_HOURS_DIRECT' else 'points' if k=='TW_SCORE' else 'source nominal amount'
                bounds={'TW_SCORE':(9,45),'TW_PMI':(0,100),'TW_NMI':(0,100),'TW_ORDER':(0,100),'TW_UNEMP':(0,100),'TW_OLD_SHARE':(0,100),'TW_DEP_RATIO':(0,300),'TW_POP_DIRECT':(15000000,30000000),'TW_WORKAGE_DIRECT':(6000000,26000000),'TW_PROD_DIRECT':(10,500),'TW_HOURS_DIRECT':(20,350)}
                lo,hi=bounds.get(k,(-float('inf'),float('inf'))); outside=sum(not lo<=float(x[1])<=hi for x in vals)
                current_period=dt.date.today().year*12+dt.date.today().month-1; completed=bool(periods) and periods[-1]//step<current_period//step
                audit[k]={**sd.period_audit(vals,freq,id=k),'expected_raw_unit':raw_unit,'range_outliers':outside,'latest_period_completed':completed,'frequency':freq,'count':len(vals),'first':dates[0].isoformat() if dates else '', 'last':dates[-1].isoformat() if dates else '', 'missing_periods':gaps,'state':r.get('state','failed') if vals else 'missing'}
            status[path]['series_audit']=audit
            status[path]['missing_series']=sorted(set(expected)-set(present))
    for id in sorted(ALL):
        path='us/'+id+'.json'
        if id in direct_by_id and direct_by_id[id].get('state') in ('live','recent_cache'):record(path,direct_by_id[id])
        elif id in fred:jobs.append((path,lambda id=id:rel.get_fred(id,True)))
        elif id in direct_by_id:record(path,direct_by_id[id])
        elif id in direct.BLS:record(path,blocked('BLS 直接 API 取得失敗或欄位缺漏。','bls_missing'))
        elif id in direct.BEA_FLAT_IDS:
            freq=next(f for f,m in direct.BEA_FLAT.items() if id in m)
            error=direct_results.get('BEA_FLAT_'+freq,{}).get('error','')
            record(path,blocked('BEA 免金鑰公開檔案未取得或欄位／單位驗證失敗。'+(' '+error if error else ''),'bea_flat_missing'))
        elif id in direct.FED_IDS:
            g='h15' if id=='T10Y2Y' else next(g for g,m in direct.FED_MAP.items() if id in m)
            error=direct_results.get('FED_'+g,{}).get('error','')
            record(path,blocked('FED '+g.upper()+' 官方 XML 未取得或序列驗證失敗。'+(' '+error if error else ''),'fed_xml_missing'))
        elif id in direct.DEMAND_IDS:
            g=next(g for g,k in direct.DEMAND_GROUPS.items() if id==k)
            error=direct_results.get('DEMAND_'+g,{}).get('error','')
            r=blocked(g+' 官方免金鑰資料未取得或欄位驗證失敗。'+(' '+error if error else ''),'demand_'+g.lower()+'_missing')
            if 'source_diagnostics' in direct_results.get('DEMAND_'+g,{}):r['source_diagnostics']=direct_results['DEMAND_'+g]['source_diagnostics']
            record(path,r)
        elif any(id in ids for ids in om.GROUPS.values()):
            g=next(g for g,ids in om.GROUPS.items() if id in ids)
            error=direct_results.get('MARKET_'+g,{}).get('error','')
            record(path,blocked('官方市場資料未取得或欄位驗證失敗。 '+error,'market_'+g+'_missing'))
        else:record(path,blocked('此序列未啟用公開發布：請核對資料授權及 FRED 使用條款。','not_approved'))
    for group in CONFIG['taiwan_groups']:
        path='tw/'+group+'.json'
        if collect:jobs.append((path,lambda g=group:rel.get_tw(g,True)))
        else:record(path,blocked('離線空白建置，未連線擷取。','offline_build'))
    for symbol in sorted(twse):
        for month in months():
            path='market/'+symbol+'/'+month+'.json';jobs.append((path,lambda s=symbol,m=month:market.get_twse(s,m,True)))
    # Small concurrency; market requests sequential to avoid overloading TWSE.
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(loader):path for path,loader in jobs if not path.startswith('market/')}
        for future in cf.as_completed(futures):
            path=futures[future]
            try:r=future.result()
            except Exception as e:r=blocked(type(e).__name__)
            if path.startswith('us/'):
                id=path.split('/')[-1].removesuffix('.json');r=dict(r,source=r.get('source','FRED / CSV')+' · '+id+'（原始機構見指標說明）')
            record(path,r)
    for path,loader in jobs:
        if path.startswith('market/'):
            import time
            try:r=loader()
            except Exception as e:r=blocked(type(e).__name__)
            record(path,r);time.sleep(.7)
    counts={s:sum(v['state']==s for v in status.values()) for s in ('live','recent_cache','fallback_cache','failed')}
    # The build time is not the observation or last success time.
    health={'version':'15.0','service':'macro-research-static','static':True,'generated':rel.iso(),'archive_configured':os.getenv('MACRO_LONG_TERM_ARCHIVE','').lower()=='true','patch':'16.1f','counts':counts,'reason_counts':{k:sum(v['reason_code']==k for v in status.values()) for k in sorted({v['reason_code'] for v in status.values()}- {''})},'approved_fred':sorted(fred),'approved_twse':sorted(twse),'sources':status,'taiwan_series_audit':{k:v for path,r in status.items() if path.startswith('tw/') for k,v in r.get('series_audit',{}).items()}}
    health['collection_summary']={'configured':len(status)-health['reason_counts'].get('not_approved',0),'disabled':health['reason_counts'].get('not_approved',0),'failed_configured':counts['failed']-health['reason_counts'].get('not_approved',0)}
    health['us_series_audit']={path[3:-5]:r['series_audit'] for path,r in status.items() if path.startswith('us/')}
    health['source_diagnostics']={path:r['source_diagnostics'] for path,r in status.items() if 'source_diagnostics' in r}
    health['research_coverage']={name:sd.common_coverage(coverage_rows,ids,freq) for name,ids,freq in [('US_monthly_core',['CPIAUCSL','CPILFESL','PAYEMS','UNRATE','PCEC96','DSPIC96','RRSFS'],'M'),('US_quarterly_core',['GDPC1','PCECC96','GPDIC1','OPHNFB','ULCNFB'],'Q'),('TW_monthly_core',['TW_SCORE','TW_LEAD','TW_COIN','TW_IP','TW_UNEMP','TW_CPI'],'M'),('TW_structural_monthly',['TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_PROD_DIRECT','TW_HOURS_DIRECT'],'M'),('US_TW_GDP',['GDPC1','TW_GDP'],'Q')]}
    health['source_policy_notes']={'NFCI':{'state':'not_approved','source':'https://www.chicagofed.org/research/data/nfci/current-data','reason':'Direct CSV available; public redistribution permission not confirmed.'},'USREC':{'state':'not_approved','source':'https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions','reason':'NBER site terms restrict extraction and redistribution; no automatic mirror or inference of current recession status.'},'LFWA64TTUSM647S':{'state':'not_approved','source':'https://data-explorer.oecd.org/','reason':'OECD 15–64 monthly seasonally adjusted population; exact monthly series mapping not verified. General OECD reuse terms have exceptions. No substitution with age 16+.'}}
    health['source_policy_notes']={k:v for k,v in health['source_policy_notes'].items() if status['us/'+k+'.json']['reason_code']=='not_approved'}
    quality_by_id={}
    for path,r in status.items():
        if path.startswith('us/'):
            k=path[3:-5];quality_by_id[k]=sd.quality(k,r,r['series_audit'],coverage_rows.get(k))
        elif path.startswith('tw/'):
            for k,audit in r.get('series_audit',{}).items():quality_by_id[k]=sd.quality(k,r,audit,coverage_rows.get(k))
    health['data_quality']={'scope':'coverage_and_collection_only','series':quality_by_id,'status_counts':{s:sum(v['status']==s for v in quality_by_id.values()) for s in sorted({v['status'] for v in quality_by_id.values()})},'flag_counts':{s:sum(s in v['flags'] for v in quality_by_id.values()) for s in sorted({f for v in quality_by_id.values() for f in v['flags']})},'not_vintage':True}
    report=qa.build_report(out,health)
    model=mv.build(out,health,report)
    # Keep the exact RC1 executable identity, including the unchanged model_validation.py.
    model['model_identity']=mi.identity((out/'index.html').read_text(encoding='utf-8'))
    save(out/'data'/'model_validation.json',model)
    save(out/'data'/'prediction_ledger.json',pa.ledger(model))
    save(out/'data'/'model_consolidation.json',model['consolidation'])
    health['consolidation_summary']={'policy':model['consolidation']['policy'],'generated':model['generated'],'production_model':'K2','promotion_gate':'BLOCKED','regions':{k:{h:{'registry_model':z['registry_model'],'role_status':z['role_status'],'regression':z['regression']['status']} for h,z in v['horizons'].items()} for k,v in model['consolidation']['regions'].items()}}
    health['model_validation_summary']=mv.summary(model)
    # Actual retrospective results are separate from point-in-time certification.
    for region in ('US','TW'):
        item=model[region]; st='FAIL' if model['status']=='ERROR' else item['status']
        report['checks'].append(qa.check('model:'+region,'QA-03',st,'retrospective model evaluation',item.get('reason','Model runner failed'),sample_count=item.get('sample_count',0),target=item.get('target')))
        candidate=item.get('candidate_model',{})
        cm=candidate.get('aggregate',{}).get('model',{})
        report['checks'].append(qa.check('candidate:'+region,'QA-03','FAIL' if model['status']=='ERROR' else candidate.get('status','BLOCKED'),'retrospective binary candidate','Research-only; thresholds selected on earlier samples; no deployment',sample_count=cm.get('n',0),coverage=cm.get('coverage'),balanced_accuracy_penalized=cm.get('balanced_accuracy_penalized'),engineering_targets=item.get('engineering_targets',{})))
        opt=item.get('optimization',{})
        report['checks'].append(qa.check('optimization:'+region,'QA-03','FAIL' if model['status']=='ERROR' else opt.get('status','BLOCKED'),'frozen multi-engine research','Exploratory revised-data only; independent promotion gate BLOCKED',promotion_gate=opt.get('promotion_gate',{'status':'BLOCKED','eligible':False})))
        refinement=opt.get('refinement',{});live=item.get('live_research',{})
        checks=[refinement.get('evidence_qa',{}),live.get('evidence_qa',{})]
        errors=[e for c in checks for e in c.get('errors',[])]
        checked=sum(c.get('checked',0) for c in checks)
        report['checks'].append(qa.check('refinement_evidence:'+region,'QA-03','FAIL' if errors else 'PASS' if checked else 'BLOCKED','candidate evidence arithmetic and predicates','Not independent economic validity',checked=checked,errors=errors))
    for region,entry in model['consolidation']['regions'].items():
        gates={h:v['regression']['status'] for h,v in entry['horizons'].items()}
        st='BLOCKED' if any(v.startswith('BLOCKED') for v in gates.values()) else 'WARN' if any(v!='NO_REGRESSION_OBSERVED' for v in gates.values()) else 'PASS'
        report['checks'].append(qa.check('model_regression:'+region,'QA-03',st,'matched retrospective regression protection','No automatic adoption, even if no regression observed',gates=gates))
    target_audit=audit_targets(pa.ledger(model))
    report['checks'].append(qa.check('prediction_target_audit','QA-04',target_audit['status'],'prediction target contract','Calendar and target identity only; not outcome validity',checked=target_audit['checked'],errors=target_audit['errors']))
    research=rr.publish(out,health,report,model)
    # The old broad QA item remains NOT_TESTED; this narrower report is explicitly audited.
    report['checks'].append(qa.check('QA-05.2','QA-05',research['status'],'deterministic evidence report','Published payload hashes, numeric evidence and rendered template; not causal validity',checked=research['checked_evidence'],valid=research['valid_evidence'],source_numeric_checks=research['source_numeric_checks'],verified_payload_hashes=research['verified_payload_hashes'],errors=research['errors']))
    interp=research['interpretation_qa']
    report['checks'].append(qa.check('QA-05.3','QA-05','FAIL' if interp['errors'] else 'BLOCKED' if not research['valid_evidence'] else 'WARN' if research['status']!='PASS' else 'PASS','conditional interpretation and evidence references','Checks deterministic conditions and same-measure contradictions; causal and scenario validity NOT_TESTED',**interp))
    health['research_report_summary']={k:research[k] for k in ('patch','generated','policy','status','checked_evidence','valid_evidence','source_numeric_checks','verified_payload_hashes','html_sha256','report_sha256','artifact_sha256','interpretation_qa')}
    health['research_report_summary']['url']='research_report.html'
    market_result=mkv.audit(out,report)
    save(out/'data'/'market_verification.json',market_result)
    report['checks'].append(qa.check('QA-06.2','QA-06',market_result['status'],'published market arithmetic','Independent formula cross-check, not verified ETF total returns',checked=market_result['checked'],numeric=market_result['numeric'],errors=market_result['errors']))
    decision_qa=dd.publish(out,health,report,model, json.loads((out/'data/research_report.json').read_text(encoding='utf-8')),research,tv.collect(collect))
    report['checks'].append(qa.check('QA-05.4','QA-05',decision_qa['status'],'investment decision arithmetic','Uniform research policy, not validated returns',errors=decision_qa['errors'],valuation_status=decision_qa['valuation_status']))
    report['checks'].append(qa.check('QA-06.3','QA-06','PASS' if decision_qa['valuation_status']=='VALID' else 'WARN','TAIEX monthly valuation','Selected source: official FSC/DGBAS or authorized Goodinfo, never mixed; monthly matched price and P/E; missing or stale inputs never adjust allocation',valuation_status=decision_qa['valuation_status'],diagnostics=decision_qa['valuation_diagnostics'],crosscheck=decision_qa['valuation_crosscheck'],active_source=decision_qa['active_valuation_source'],goodinfo_status=decision_qa['goodinfo_status']))
    report['checks'].append(qa.check('QA-06.4','QA-06','PASS' if decision_qa['daily_index_status']=='TODAY_CLOSE' else 'WARN','TAIEX daily close availability','Official open daily close; display only; never substitute for monthly valuation',daily_status=decision_qa['daily_index_status']))
    report['checks'].append(qa.check('QA-06.5','QA-06',decision_qa['river_qa']['status'],'TAIEX river display arithmetic','Fixed bands may be shown for short historical samples; percentile eligibility and allocation remain separate',**{k:v for k,v in decision_qa['river_qa'].items() if k not in ('status','scope')}))
    health['investment_decision_summary']=decision_qa
    report['counts']={s:sum(c['status']==s for c in report['checks']) for s in qa.STATES}
    report['groups']={g:{s:sum(c['group']==g and c['status']==s for c in report['checks']) for s in qa.STATES} for g in report['groups']}
    report['overall']='FAIL' if report['counts']['FAIL'] else 'INCOMPLETE' if any(report['counts'][s] for s in ('WARN','NOT_TESTED','BLOCKED')) else 'PASS'
    save(out/'data'/'qa.json',report)
    health['qa_summary']={k:report[k] for k in ('schema_version','patch','generated','overall','counts','groups','scope')}
    health['qa_summary']['url']='data/qa.json'
    health['qa_eligibility']={k:{n:r[n] for n in ('structure','collection_state','historical_data_eligible','current_data_eligible','count','last')} for k,r in report['series'].items()}
    save(out/'data'/'health.json',health)
    pa.receipt(out,'pending','PENDING_WORKFLOW')
    ra.publish(out)
    vb.build(out) # Workflow must finalize receipt and regenerate acceptance + bundle.
    print('QA:',report['overall'],report['counts'])
    print('Snapshot:',counts, 'Approved US:',len(fred),'Market:',len(twse))
    return health

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'_site'));p.add_argument('--empty',action='store_true',help='No network; only application shell and explicit missing statuses');a=p.parse_args();build(a.output,not a.empty)
