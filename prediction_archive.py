"""Content-addressed snapshot archive. No cache/secrets. Append-only run records.
Archive branch is opt-in; receipt is written only after remote commit verification.
"""
import argparse, datetime as dt, gzip, hashlib, json, os, pathlib, re, subprocess

def digest(b): return hashlib.sha256(b).hexdigest()
def encoded(obj): return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False).encode()
def read(p): return json.loads(p.read_bytes())
def immutable(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if p.read_bytes()!=b: raise ValueError('immutable file collision: '+str(p))
    else: p.write_bytes(b)
def target(date,region,h):
    d=dt.date.fromisoformat(date); month=d.year*12+d.month-1
    if region=='US': month+=2-(d.month-1)%3
    month+=int(h[:-1]); year,m=divmod(month+1,12)
    return (dt.date(year,m+1,1)-dt.timedelta(days=1)).isoformat()
def ledger(model):
    records=[]
    for region in ('US','TW'):
        live=model.get(region,{}).get('live_research') or {}
        for h,r in live.get('risk',{}).items():
            records.append({'region':region,'horizon':h,'origin_date':live['date'],'target_period':target(live['date'],region,h),'target_definition':'negative real GDP QoQ in target quarter' if region=='US' else 'NDC contraction at target month','prediction':r['prediction'],'score':r['score'],'state':r['state'],'baseline':live['baseline'],'td01':live['td01'],'evidence':r['evidence'],'evidence_qa':live['evidence_qa']['status']})
    registry=[]
    if model.get('consolidation'):
        for p in records:
            region,h=p['region'],p['horizon'];selected=model['consolidation']['registry'][region][h]
            if selected!='V15.3b':continue # V15.3c already logged above
            old=model[region].get('live_optimization',{}).get('risk',{})
            if old:registry.append({**p,'model_version':selected,'target_kind':'period_state','prediction':old['prediction'],'score':old['score'],'state':old['state'],'evidence':old['evidence'],'evidence_qa':'NOT_TESTED','role_status':'COMPARATOR_ONLY' if region=='TW' else 'RESEARCH_ONLY'})
    return {'schema_version':2 if model.get('consolidation') else 1,**({'registry_predictions':registry,'registry_policy':model['consolidation']['policy'],'consolidation_sha256':model['consolidation']['consolidation_sha256']} if model.get('consolidation') else {}),**({'model_identity':model['model_identity']} if 'model_identity' in model else {}),'generated':model['generated'],'patch':model['patch'],'policy':'V15.3c-frozen-01','model_sha256':model.get('model_sha256'),'runner_sha256':model.get('runner_sha256'),'optimization_sha256':model.get('optimization_sha256'),'refinement_sha256':model.get('refinement_sha256'),'input_payload_sha256':model.get('input_payload_sha256',{}),'predictions':records,'scope':'as-published candidate signals; outcomes not verified; no historical backfill'}
def stage(site,archive,run):
    if not re.fullmatch(r'[0-9]+-[0-9]+',run):raise ValueError('invalid run id')
    data=site/'data';model=read(data/'model_validation.json');health=read(data/'health.json');qa=read(data/'qa.json')
    if model['status']=='ERROR' or qa['counts']['FAIL']:raise ValueError('cannot archive invalid build')
    if any(x['generated']!=model['generated'] or x['patch']!=model['patch'] for x in (health,qa)):raise ValueError('mixed build')
    expected=model['input_payload_sha256']
    if expected!=qa['payload_sha256']:raise ValueError('manifest mismatch')
    if (data/'prediction_ledger.json').exists() and read(data/'prediction_ledger.json')!=ledger(model):raise ValueError('prediction ledger mismatch')
    files={}
    paths={p.relative_to(data).as_posix():p for p in sorted(data.rglob('*.json'))}
    if model['patch'] in ('15.4b','16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        from report_exports import ARTIFACTS
        rqa=read(data/'research_report_qa.json')
        for name in ARTIFACTS:
            p=site/name
            if digest(p.read_bytes())!=rqa.get('artifact_sha256',{}).get(name):raise ValueError('report artifact mismatch: '+name)
            paths['report_artifacts/'+name]=p
    if model['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        dqa=read(data/'investment_decision_qa.json')
        for name,key in [('index.html','homepage_sha256'),('research.html','research_html_sha256')]:
            p=site/name
            if digest(p.read_bytes())!=dqa[key]:raise ValueError('decision artifact mismatch: '+name)
            paths['decision_artifacts/'+name]=p
    for k,p in paths.items():
        b=p.read_bytes();sha=digest(b)
        if k in expected and expected[k]!=sha:raise ValueError('payload mismatch: '+k)
        files[k]=sha;blob=archive/'blobs'/sha[:2]/(sha+'.json.gz')
        if blob.exists():
            if digest(gzip.decompress(blob.read_bytes()))!=sha:raise ValueError('corrupt blob')
        else: immutable(blob,gzip.compress(b,mtime=0))
    if not set(expected)<=set(files):raise ValueError('missing input payload')
    record={'run':run,'generated':model['generated'],'files':files,'ledger':ledger(model),'archive_scope':'pre-receipt published data; no secret or raw cache'}
    immutable(archive/'runs'/(run+'.json'),encoded(record));return record

def receipt(site,run,status,commit=None,integrity=None,workflow=None):
    data=site/'data';h=read(data/'health.json');m=read(data/'model_validation.json');q=read(data/'qa.json')
    info={'run':run,'status':status,'commit':commit,'branch':'macro-vintage-archive','point_in_time_ready':False,'integrity':integrity,'note':'Verified storage is not verified forecasting; no independent matured outcome evaluation yet.'}
    if status not in ('NOT_ENABLED','FAILED','VERIFIED_REMOTE_COMMIT','PENDING_WORKFLOW'):raise ValueError('invalid archive status')
    if m['patch'] in ('16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        info.update(patch=m['patch'],generated=m['generated'],workflow=workflow,finalized=status!='PENDING_WORKFLOW' and bool(workflow))
    h['archive_receipt']=info;m['archive']['receipt']=info;q['archive_receipt']=info
    (data/'archive_receipt.json').write_bytes(encoded(info))
    for name,obj in [('health',h),('model_validation',m),('qa',q)]: (data/(name+'.json')).write_bytes(encoded(obj))

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['stage','receipt']);p.add_argument('--site',type=pathlib.Path,default=pathlib.Path('_site'));p.add_argument('--archive',type=pathlib.Path);p.add_argument('--run',required=True);p.add_argument('--status');p.add_argument('--commit');p.add_argument('--integrity-file',type=pathlib.Path);a=p.parse_args()
    if a.action=='stage':stage(a.site,a.archive,a.run)
    else:
        if a.status=='VERIFIED_REMOTE_COMMIT' and not re.fullmatch('[0-9a-f]{40}',a.commit or ''):raise ValueError('missing commit')
        integrity=read(a.integrity_file) if a.integrity_file else None
        if a.status=='VERIFIED_REMOTE_COMMIT' and (not integrity or integrity.get('status')!='PASS' or integrity.get('run')!=a.run):raise ValueError('missing verified archive integrity')
        receipt(a.site,a.run,a.status,a.commit,integrity,workflow={'ref':os.getenv('GITHUB_WORKFLOW_REF'),'sha':os.getenv('GITHUB_SHA'),'run_id':os.getenv('GITHUB_RUN_ID'),'run_attempt':os.getenv('GITHUB_RUN_ATTEMPT')} if os.getenv('GITHUB_ACTIONS')=='true' else None)
if __name__=='__main__':main()
