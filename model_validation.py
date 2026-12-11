"""Retrospective model validation from exact published payloads. No credentials."""
import json,pathlib,subprocess,hashlib
ROOT=pathlib.Path(__file__).resolve().parent
NDC='https://www.ndc.gov.tw/Content_List.aspx?n=EB8094238F87553B'
def build(out,health,qa):
    rows={};out=pathlib.Path(out)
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
    # Latest revised data: no backdated archive, no claims of genuine out-of-sample forecasts.
    result={'schema_version':1,'patch':health['patch'],'generated':health['generated'],'scope':'retrospective revised-data research; not point-in-time; no live model change','label_source':{'TW':NDC,'TW_last_confirmed':'2023-04','US_proxy':'BEA GDPC1 next-quarter negative QoQ; not NBER'},'input_series':sorted(rows),'input_payload_sha256':qa['payload_sha256'],'release_lag_days':{'Q':45,'M':30,'W':7,'D':1},'model_sha256':hashlib.sha256((out/'index.html').read_bytes()).hexdigest(),'archive':{'mode':'GitHub Actions snapshot artifact, retention 30 days','configured_by_patch':True,'point_in_time_ready':False,'note':'Actual artifact creation and retention require successful workflow; no historical backfill.'}}
    try:
        proc=subprocess.run(['node',str(ROOT/'model_validation.js'),str(out/'index.html')],input=json.dumps({'rows':rows,'today':health['generated'][:10]},allow_nan=False),text=True,capture_output=True,timeout=90,check=True)
        result.update(json.loads(proc.stdout));result['status']='INCOMPLETE'
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        result.update(status='ERROR',error=type(e).__name__,TW={'status':'BLOCKED'},US={'status':'BLOCKED'})
    return result

def summary(report):
    return {'patch':report['patch'],'generated':report['generated'],'status':report['status'],'url':'data/model_validation.json','scope':report['scope'],'regions':{k:{'status':report[k]['status'],'sample_count':report[k].get('sample_count',0),'target':report[k].get('target'),'fixed_model':report[k].get('fixed_model'),'holdout':report[k].get('walk_forward',{}).get('aggregate',{}).get('model'),'baseline':report[k].get('walk_forward',{}).get('aggregate',{}).get('baseline')} for k in ('US','TW')}}
