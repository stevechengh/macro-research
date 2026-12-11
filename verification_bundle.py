"""Single downloadable release acceptance bundle, using only already-published files.
The manifest is a consistency check, not a signature or an independent source certification.
"""
import argparse, hashlib, json, re, tempfile, zipfile
from pathlib import Path, PurePosixPath
from report_exports import ARTIFACTS, exports

BUNDLE='verification_bundle.zip'
DECISION_FILES={'data/investment_decision.json','data/investment_decision_qa.json','data/taiex_valuation_inputs.json','index.html','research.html'}
DAILY_DECISION_FILES=(DECISION_FILES-{'data/taiex_valuation_inputs.json'})|{'data/taiex_daily_inputs.json'}
RC_FILES={'data/archive_receipt.json','data/market_verification.json','data/release_acceptance.json','release_acceptance.html'}
MANDATORY={'data/'+x for x in ('health.json','qa.json','model_validation.json','prediction_ledger.json','model_consolidation.json','research_report.json','research_report_qa.json')}|set(ARTIFACTS)
def digest(b):return hashlib.sha256(b).hexdigest()
def allowed(name):
    p=PurePosixPath(name)
    return (name in ARTIFACTS or name in ('release_acceptance.html','index.html','research.html') or (p.parts[:1]==('data',) and p.suffix=='.json' and not any(x in ('.','..') for x in p.parts) and p.as_posix()==name and re.fullmatch(r'data/[A-Za-z0-9_./-]+\.json',name) is not None))

def build(site):
    site=Path(site);paths={p.relative_to(site).as_posix():p for p in (site/'data').rglob('*.json')}
    paths.update({name:site/name for name in ARTIFACTS})
    if (site/'release_acceptance.html').exists():paths['release_acceptance.html']=site/'release_acceptance.html'
    h=json.loads(paths['data/health.json'].read_bytes())
    if h['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):paths.update({name:site/name for name in ('index.html','research.html')})
    if not MANDATORY<=set(paths):raise ValueError('missing release verification inputs')
    if any(not allowed(k) for k in paths):raise ValueError('unexpected file in public data')
    files={k:p.read_bytes() for k,p in paths.items()};h=json.loads(files['data/health.json'])
    if h['patch'] in ('16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2') and not RC_FILES<=set(files):raise ValueError('missing RC acceptance artifacts')
    if h['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2') and not (DAILY_DECISION_FILES if h['patch'] in ('16.1h','16.2') else DECISION_FILES)<=set(files):raise ValueError('missing decision artifacts')
    manifest={'schema_version':1,'patch':h['patch'],'generated':h['generated'],'files':{k:digest(v) for k,v in sorted(files.items())},'scope':'exact public release files only; consistency hashes not signatures; no secrets or raw caches'}
    path=site/BUNDLE;tmp=site/(BUNDLE+'.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for k,v in sorted(files.items()):z.writestr(k,v)
        z.writestr('bundle_manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2).encode())
    tmp.replace(path);return path

def verify(path):
    import research_report as rr
    import prediction_archive as pa
    from archive_integrity import audit_targets
    errors=[]
    try:
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or len(names)>2000 or sum(i.file_size for i in z.infolist())>250_000_000:raise ValueError('invalid or oversized package')
            if 'bundle_manifest.json' not in names or any(not allowed(n) for n in names if n!='bundle_manifest.json'):raise ValueError('unexpected package member')
            manifest=json.loads(z.read('bundle_manifest.json'));files=manifest['files']
            if set(names)-{'bundle_manifest.json'}!=set(files) or not MANDATORY<=set(files):raise ValueError('package manifest coverage')
            raw={k:z.read(k) for k in files}
        if any(digest(raw[k])!=v for k,v in files.items()):raise ValueError('package SHA-256 mismatch')
        def obj(n):return json.loads(raw['data/'+n+'.json'])
        h,q,m,l,c,r,a=(obj(n) for n in ('health','qa','model_validation','prediction_ledger','model_consolidation','research_report','research_report_qa'))
        if any(x.get('patch')!=manifest['patch'] or x.get('generated')!=manifest['generated'] for x in (h,q,m,l,c,r,a)):raise ValueError('mixed snapshot')
        if q.get('payload_sha256')!=m.get('input_payload_sha256') or any(files.get('data/'+k)!=v for k,v in m['input_payload_sha256'].items()):raise ValueError('input manifest mismatch')
        if l!=pa.ledger(m) or c!=m['consolidation']:raise ValueError('ledger or consolidation mismatch')
        if a.get('report_sha256')!=files['data/research_report.json'] or a.get('html_sha256')!=files['research_report.html'] or a.get('artifact_sha256')!={k:files[k] for k in ARTIFACTS}:raise ValueError('report or artifact digest mismatch')
        if any(raw[k]!=v for k,v in exports(r,a['status'],raw['research_report.html'].decode()).items()):raise ValueError('report export mismatch')
        receipt=json.loads(raw['data/archive_receipt.json']) if 'data/archive_receipt.json' in raw else None
        if receipt is not None and any(x!=receipt for x in (h.get('archive_receipt'),q.get('archive_receipt'),m.get('archive',{}).get('receipt'))):raise ValueError('archive receipt mismatch')
        if manifest['patch'] in ('16.0-rc1','16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
            import release_acceptance as ra
            if not RC_FILES<=set(files):raise ValueError('missing RC acceptance artifacts')
            release=obj('release_acceptance');market=obj('market_verification')
            if release!=ra.build(h,q,m,l,a,receipt,market) or raw['release_acceptance.html']!=ra.render(release).encode():raise ValueError('release acceptance mismatch')
            if release['software_gate']=='FAIL':raise ValueError('release gate failed')
        else:release=None
        target=audit_targets(l);errors.extend(str(x) for x in target['errors'])
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for k in m['input_payload_sha256']:
                # Only previously allowlisted package paths may be materialized.
                p=root/'data'/k
                if 'data/'+k not in files or not allowed('data/'+k):raise ValueError('invalid source path')
                p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw['data/'+k])
            result=rr.audit(r,h,q,m,root/'data',raw['research_report.html'].decode() if a['status']!='FAIL' else None)
            if manifest['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2'):
                import investment_decision as ide, decision_dashboard as dd
                if manifest['patch'] in ('16.1h','16.2') and 'data/taiex_valuation_inputs.json' in files:raise ValueError('retired valuation payload')
                if not (DAILY_DECISION_FILES if manifest['patch'] in ('16.1h','16.2') else DECISION_FILES)<=set(files):raise ValueError('missing decision artifacts')
                decision=obj('investment_decision');dqa=obj('investment_decision_qa');inputs=obj('taiex_daily_inputs' if manifest['patch'] in ('16.1h','16.2') else 'taiex_valuation_inputs')
                replay=ide.audit(root,h,q,m,r,a,inputs,decision)
                replay.update(homepage_sha256=files['index.html'],research_html_sha256=files['research.html'])
                if dqa!=replay or replay['status']=='FAIL' or raw['index.html']!=dd.render(decision,raw['research.html'].decode('utf-8')).encode() or files['research.html']!=m['model_sha256']:errors.append('decision QA or homepage replay mismatch')
                if h.get('investment_decision_summary')!=dqa or next((c['status'] for c in q['checks'] if c['id']=='QA-05.4'),None)!=dqa['status']:errors.append('decision QA manifest mismatch')
                if manifest['patch'] in ('16.1c','16.1e','16.1f','16.1g') and next((c['status'] for c in q['checks'] if c['id']=='QA-06.5'),None)!=dqa['river_qa']['status']:errors.append('river QA manifest mismatch')
            if release is not None:
                import market_verification as mkv
                if market!=mkv.audit(root,q):errors.append('market replay mismatch')
        errors.extend(result['errors'])
        if a['status']!='FAIL' and result['status']!=a['status']:errors.append('report status mismatch')
        if a['status']=='FAIL':errors.append('publisher report QA failed')
        if q.get('counts',{}).get('FAIL',0):errors.append('publisher overall QA has FAIL')
        return {'status':'FAIL' if errors else result['status'],'patch':manifest['patch'],'generated':manifest['generated'],'files_verified':len(files),'report_replay':result,'target_audit':target,'publisher_qa':q.get('counts'),'investment_decision_qa':obj('investment_decision_qa') if manifest['patch'] in ('16.1','16.1a','16.1b','16.1c','16.1e','16.1f','16.1g','16.1h','16.2') else None,'archive_receipt':receipt,'release_acceptance':release,'errors':errors,'scope':'bundle integrity and report arithmetic replay; no remote access or independent economic certification'}
    except (OSError,KeyError,TypeError,ValueError,zipfile.BadZipFile) as e:return {'status':'FAIL','errors':[str(e)]}

if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True);b=sub.add_parser('build');b.add_argument('--site',type=Path,default=Path('_site'));v=sub.add_parser('verify');v.add_argument('bundle',type=Path);a=p.parse_args()
    if a.action=='build':print(build(a.site))
    else:
        result=verify(a.bundle);print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(1 if result['status']=='FAIL' else 0)
