"""Verify content addressed archived run and prediction target contract. No network."""
import gzip,json,re
from pathlib import Path
from datetime import datetime,date
from prediction_archive import digest,read,target

def audit_targets(ledger):
    errors=[];seen=set(); records=ledger.get('predictions',[])+ledger.get('registry_predictions',[])
    for p in records:
        try:
            r,h=p['region'],p['horizon'];o=p['origin_date'];v=p.get('model_version','V15.3c');key=(r,h,v,p.get('target_kind','period_state'))
            if key in seen:raise ValueError('duplicate prediction')
            seen.add(key)
            if r not in ('US','TW') or h not in (('3m','6m') if r=='US' else ('1m','3m','6m')):raise ValueError('unsupported horizon')
            if date.fromisoformat(o)!=datetime.fromisoformat(ledger['generated'].replace('Z','+00:00')).date():raise ValueError('origin mismatch')
            if p['target_period']!=target(o,r,h) or date.fromisoformat(p['target_period'])<=date.fromisoformat(o):raise ValueError('target mismatch')
            if p['prediction'] not in (None,0,1):raise ValueError('invalid prediction')
            if p.get('target_kind','period_state')!='period_state':raise ValueError('unvalidated target kind')
            definition='negative real GDP QoQ in target quarter' if r=='US' else 'NDC contraction at target month'
            if ledger.get('schema_version')==2 and p.get('target_definition')!=definition:raise ValueError('target definition mismatch')
            if p.get('evidence_qa')=='FAIL':raise ValueError('failed evidence')
        except (KeyError,TypeError,ValueError) as e:errors.append({'record':len(seen),'error':str(e)})
    return {'status':'FAIL' if errors else 'PASS' if records else 'BLOCKED','checked':len(records),'errors':errors}

def verify_run(root,run):
    root=Path(root)
    if not re.fullmatch(r'[0-9]+-[0-9]+',run):raise ValueError('invalid run id')
    record=read(root/'runs'/(run+'.json'))
    if record['run']!=run:raise ValueError('run mismatch')
    files=record['files'];decoded={}
    for name,sha in files.items():
        if not re.fullmatch('[0-9a-f]{64}',sha):raise ValueError('invalid digest')
        raw=gzip.decompress((root/'blobs'/sha[:2]/(sha+'.json.gz')).read_bytes())
        if digest(raw)!=sha:raise ValueError('blob hash mismatch: '+name)
        if name in ('health.json','qa.json','model_validation.json','prediction_ledger.json','model_consolidation.json','research_report.json','research_report_qa.json','investment_decision.json','investment_decision_qa.json','taiex_valuation_inputs.json','taiex_daily_inputs.json'):decoded[name]=json.loads(raw)
    m,q,h=(decoded[x+'.json'] for x in ('model_validation','qa','health'))
    if any(x['generated']!=record['generated'] or x['patch']!=m['patch'] for x in (m,q,h)):raise ValueError('mixed snapshot')
    expected=m['input_payload_sha256']
    if expected!=q['payload_sha256'] or any(files.get(k)!=v for k,v in expected.items()):raise ValueError('input manifest mismatch')
    l=record['ledger']
    if 'prediction_ledger.json' in decoded and l!=decoded['prediction_ledger.json']:raise ValueError('ledger mismatch')
    if l.get('generated')!=m['generated'] or l.get('patch')!=m['patch'] or l.get('input_payload_sha256')!=expected:raise ValueError('ledger manifest mismatch')
    for k in ('model_sha256','runner_sha256','refinement_sha256','optimization_sha256'):
        if l.get(k)!=m.get(k):raise ValueError('model hash mismatch')
    if m['patch'] in ('15.3d','15.4a','15.4b','16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        if 'prediction_ledger.json' not in decoded or 'model_consolidation.json' not in decoded or decoded['model_consolidation.json']!=m.get('consolidation'):raise ValueError('consolidation or ledger missing/mismatch')
        if l.get('consolidation_sha256')!=m['consolidation']['consolidation_sha256']:raise ValueError('registry hash mismatch')
    if m['patch'] in ('15.4a','15.4b','16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        rr=decoded['research_report.json'];rq=decoded['research_report_qa.json']
        if any(x.get('generated')!=m['generated'] or x.get('patch')!=m['patch'] for x in (rr,rq)):raise ValueError('research report mixed snapshot')
        if rr['input_payload_sha256']!=expected or rr['model_hashes']!=m['consolidation']['model_hashes']:raise ValueError('research report manifest mismatch')
        if rq['report_sha256']!=files['research_report.json'] or rq['status']=='FAIL':raise ValueError('research report digest or QA failure')
    if m['patch'] in ('15.4b','16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        from report_exports import ARTIFACTS, exports
        if rr.get('schema_version')!=2 or rq.get('interpretation_qa',{}).get('errors')!=[]:raise ValueError('invalid interpretation report')
        hashes=rq.get('artifact_sha256',{})
        if set(hashes)!=set(ARTIFACTS) or any(files.get('report_artifacts/'+k)!=v for k,v in hashes.items()) or hashes['research_report.html']!=rq.get('html_sha256'):raise ValueError('report artifact digest mismatch')
        # The archive contains the exact output bytes; compare exports against the archived HTML and JSON.
        html=gzip.decompress((root/'blobs'/hashes['research_report.html'][:2]/(hashes['research_report.html']+'.json.gz')).read_bytes()).decode('utf-8')
        if any(digest(raw)!=hashes[name] for name,raw in exports(rr,rq['status'],html).items()):raise ValueError('report export content mismatch')
    if m['patch'] in ('16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        import model_identity as mi
        if not mi.valid(m.get('model_identity')) or l.get('model_identity')!=m['model_identity']:raise ValueError('model identity mismatch')
    if m['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
        import investment_decision as ide
        input_name='taiex_daily_inputs' if m['patch'] in ('16.1h','16.2') else 'taiex_valuation_inputs'
        d,dqa,inputs=(decoded[n+'.json'] for n in ('investment_decision','investment_decision_qa',input_name))
        if m['patch'] in ('16.1h','16.2') and 'taiex_valuation_inputs.json' in files:raise ValueError('retired valuation payload')
        if any(x['patch']!=m['patch'] or x['generated']!=m['generated'] for x in (d,dqa)):raise ValueError('decision mixed archive')
        if dqa['status']=='FAIL' or dqa['decision_sha256']!=files['investment_decision.json'] or d['daily_input_sha256' if m['patch'] in ('16.1h','16.2') else 'valuation_input_sha256']!=files[input_name+'.json'] or d['macro_input_sha256']!=expected or d['report_sha256']!=files['research_report.json']:raise ValueError('decision archive integrity')
        if files.get('decision_artifacts/index.html')!=dqa['homepage_sha256'] or files.get('decision_artifacts/research.html')!=dqa['research_html_sha256'] or dqa['research_html_sha256']!=m['model_sha256']:raise ValueError('decision archive HTML mismatch')
    a=audit_targets(l)
    if a['status']=='FAIL':raise ValueError('prediction target audit failed')
    return {'status':'PASS','run':run,'verified_blobs':len(files),'target_audit':a,'manifest_sha256':digest((root/'runs'/(run+'.json')).read_bytes())}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--run',required=True);a=p.parse_args();print(json.dumps(verify_run(a.archive,a.run)))
