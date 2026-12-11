"""Retrospective model validation from exact published payloads. No credentials."""
import json,pathlib,subprocess,hashlib
import model_consolidation as mc
import model_identity as mi
ROOT=pathlib.Path(__file__).resolve().parent
NDC='https://www.ndc.gov.tw/Content_List.aspx?n=EB8094238F87553B'
def build(out,health,qa):
    rows={};live_rows={};out=pathlib.Path(out)
    for p in sorted(health['sources']):
        if not p.startswith(('us/','tw/')):continue
        try:raw=(out/'data'/p).read_bytes()
        except OSError:continue
        if hashlib.sha256(raw).hexdigest()!=qa['payload_sha256'].get(p):continue
        obj=json.loads(raw)
        if obj.get('state') not in ('live','recent_cache'):continue
        vals={pathlib.Path(p).stem:obj.get('rows',[])} if p.startswith('us/') else obj.get('series',{})
        for k,v in vals.items():
            if qa['series'].get(k,{}).get('historical_data_eligible') is True and v:rows[k]=v
            if qa['series'].get(k,{}).get('current_data_eligible') is True and v:live_rows[k]=v
    # Latest revised data: no backdated archive, no claims of genuine out-of-sample forecasts.
    result={'schema_version':5,'patch':health['patch'],'generated':health['generated'],'scope':'retrospective revised-data research; not point-in-time; no live model change','label_source':{'TW':NDC,'TW_last_confirmed':'2023-04','US_proxy':'BEA GDPC1 next-quarter negative QoQ; not NBER'},'input_series':sorted(rows),'input_payload_sha256':qa['payload_sha256'],'release_lag_days':{'Q':45,'M':30,'W':7,'D':1},'historical_freshness_basis':'period_end; availability lag retained; live gate unchanged','training_target_availability':'US quarter end + 45 days estimate; TW retrospective official dates, not publication vintages','candidate_policy':'legacy research candidate fixed grid; optimization candidate fixed predeclared thresholds, no auto adoption','runner_sha256':hashlib.sha256((ROOT/'model_validation.js').read_bytes()).hexdigest(),'refinement_sha256':hashlib.sha256((ROOT/'economic_refinement.js').read_bytes()).hexdigest(),'optimization_sha256':hashlib.sha256((ROOT/'economic_optimization.js').read_bytes()).hexdigest(),'model_sha256':hashlib.sha256((out/'index.html').read_bytes()).hexdigest(),'archive':{'mode':'30-day workflow artifact plus optional persistent git branch','configured_by_patch':True,'long_term_configured':health.get('archive_configured',False),'point_in_time_ready':False,'note':'Check archive_receipt after workflow; no historical backfill or verified matured outcomes.'}}
    if health['patch']=='16.0-rc1':result['model_identity']=mi.identity((out/'index.html').read_text(encoding='utf-8'))
    try:
        proc=subprocess.run(['node',str(ROOT/'model_validation.js'),str(out/'index.html')],input=json.dumps({'rows':rows,'live_rows':live_rows,'today':health['generated'][:10]},allow_nan=False),text=True,capture_output=True,timeout=180,check=True)
        result.update(json.loads(proc.stdout));result['status']='INCOMPLETE'
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        result.update(status='ERROR',error=type(e).__name__,TW={'status':'BLOCKED'},US={'status':'BLOCKED'})
    result['consolidation']=mc.build(result)
    return result

def summary(report):
    return {'patch':report['patch'],'generated':report['generated'],'status':report['status'],'url':'data/model_validation.json','scope':report['scope'],'regions':{k:{'status':report[k]['status'],'sample_count':report[k].get('sample_count',0),'target':report[k].get('target'),'fixed_model':report[k].get('fixed_model'),'holdout':report[k].get('walk_forward',{}).get('aggregate',{}).get('model'),'baseline':report[k].get('walk_forward',{}).get('aggregate',{}).get('baseline'),'frozen_holdout':report[k].get('walk_forward',{}).get('aggregate',{}).get('frozen_k2'),'candidate':report[k].get('candidate_model',{}).get('aggregate',{}).get('model'),'candidate_status':report[k].get('candidate_model',{}).get('status','BLOCKED'),'diagnostic_summary':report[k].get('diagnostic_summary',{}),'engineering_targets':report[k].get('engineering_targets',{}),'optimization':optimization_summary(report[k].get('optimization',{})),'live_research':live_summary(report[k].get('live_research',{}))} for k in ('US','TW')}}


def optimization_summary(o):
    if not o:return {'status':'BLOCKED','promotion_gate':{'status':'BLOCKED','eligible':False}}
    latest=o.get('latest') or {}
    return {'status':o['status'],'date':latest.get('date'),'states':{k:latest.get(k,{}).get('state') for k in ('regime','momentum','risk','shock')},'policy':o['policy'],'refinement':{k:v for k,v in o.get('refinement',{}).items() if k in ('status','regime_direction','regime_baseline','phase_counts','evidence_qa')},'refinement_horizons':{h:{k:z[k] for k in ('candidate','baseline','td01')} for h,z in o.get('refinement',{}).get('horizons',{}).items()},'promotion_gate':o['promotion_gate'],'td01_benchmark':o.get('td01_benchmark'),'horizons':{k:{'candidate':v['exploratory']['metrics'],'baseline':v['baseline']['metrics'],'prospective':v['prospective']} for k,v in o['horizons'].items()}}


def live_summary(o):
    if not o:return {}
    return {'date':o['date'],'direction':o['regime']['direction'],'phase':o['regime']['state'],'consistency':o['regime']['consistency'],'momentum':o['momentum']['state'],'shock':o['shock']['state'],'risk':{k:v['state'] for k,v in o['risk'].items()},'evidence_qa':o['evidence_qa']}
