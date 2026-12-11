"""Compare two verified archived research reports without retroactively recomputing them.
python compare_research_reports.py --archive /path/to/archive --old 123-1 --new 124-1
"""
import argparse,gzip,json
from datetime import datetime
from pathlib import Path
from archive_integrity import verify_run
from prediction_archive import read,digest

def load(root,run):
    verify_run(root,run)
    record=read(root/'runs'/(run+'.json'));files=record['files']
    def obj(name):
        sha=files[name];raw=gzip.decompress((root/'blobs'/sha[:2]/(sha+'.json.gz')).read_bytes())
        if digest(raw)!=sha:raise ValueError('report blob corrupt')
        return json.loads(raw)
    r,q=obj('research_report.json'),obj('research_report_qa.json')
    if q['status'] not in ('PASS','WARN'):raise ValueError('report has no eligible QA status')
    return r,q

def compare(old,new):
    if datetime.fromisoformat(old['generated'].replace('Z','+00:00'))>=datetime.fromisoformat(new['generated'].replace('Z','+00:00')):raise ValueError('old must precede new')
    same=old['model_hashes']==new['model_hashes'];groups=[];values=[]
    for region in ('US','TW'):
        def gmap(r):return {g['role']:g for g in r['regions'][region]['groups']}
        a,b=gmap(old),gmap(new)
        for role in sorted(set(a)|set(b)):
            x,y=a.get(role),b.get(role)
            if not x or not y:
                groups.append(dict(region=region,role=role,status='GROUP_ADDED_OR_REMOVED'));continue
            compatible=same and x['model']==y['model'] and x.get('target_definition')==y.get('target_definition') and x.get('target_period')==y.get('target_period')
            groups.append(dict(region=region,role=role,old_model=x['model'],new_model=y['model'],old_state=x['state'],new_state=y['state'],old_target=x.get('target_period'),new_target=y.get('target_period'),status='MATCHED_CONTRACT' if compatible else 'DIFFERENT_MODEL_OR_TARGET',state_changed=x['state']!=y['state'] if compatible else None))
            def emap(g):return {(e['id'],e['mode'],e['unit'],e['frequency'],e['rule'],str(e['comparison_periods'])):e for e in g['items']}
            xx,yy=emap(x),emap(y)
            for k in sorted(set(xx)|set(yy),key=str):
                u,v=xx.get(k),yy.get(k)
                z=dict(region=region,role=role,indicator=k[0],measure=k[1],unit=k[2],old_ref=u['key'] if u else None,new_ref=v['key'] if v else None,old_date=u.get('date') if u else None,new_date=v.get('date') if v else None,old_value=u.get('value') if u else None,new_value=v.get('value') if v else None,change=None)
                if not u or not v:z['status']='MEASURE_ADDED_OR_REMOVED'
                elif any(e.get('signal') is None or not e['source']['current_eligible'] or e.get('value') is None for e in (u,v)):z['status']='UNAVAILABLE'
                elif not same or x['model']!=y['model']:z['status']='DIFFERENT_MODEL_CONTRACT'
                elif v['date']<u['date']:z['status']='OBSERVATION_MOVED_BACKWARD'
                else:
                    z['change']=v['value']-u['value'];z['status']='NEW_OBSERVATION' if v['date']>u['date'] else 'SAME_PERIOD_REVISION_OR_CHANGED_INPUT' if z['change']!=0 else 'UNCHANGED'
                values.append(z)
    return {'old':old['generated'],'new':new['generated'],'same_model_hashes':same,'groups':groups,'evidence_changes':values,'scope':'Archived report comparison only; same period changes may be revisions; no causal, forecast or outcome inference; changed target periods are not the same forecast.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--old',required=True);p.add_argument('--new',required=True);p.add_argument('--output',type=Path);a=p.parse_args();r=compare(load(a.archive,a.old)[0],load(a.archive,a.new)[0]);s=json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)
    if a.output:a.output.write_text(s,encoding='utf-8')
    else:print(s)
