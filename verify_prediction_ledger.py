"""Offline evaluation of frozen archived predictions against operator-supplied dated outcomes.
No downloads, no automatic certification, no overwriting predictions. Input outcomes require
region,target_period,y,published_at,source; publication provenance still needs human review.
"""
import argparse, datetime as dt, json, pathlib
from prediction_archive import read
from archive_integrity import verify_run

def timestamp(v):
    t=dt.datetime.fromisoformat(v.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('timezone required')
    return t

def evaluate(archive,outcomes,asof):
    cut=timestamp(asof);labels={};rejected=[]
    for o in outcomes:
        k=(o['region'],o['target_period']);pub=timestamp(o['published_at'])
        if k[0] not in ('US','TW') or o['y'] not in (0,1) or not o.get('source','').startswith('https://') or pub.date()<=dt.date.fromisoformat(k[1]):raise ValueError('invalid outcome '+str(k))
        if pub>cut:continue
        if k in labels:raise ValueError('duplicate outcome '+str(k))
        labels[k]=o
    # Earliest archived decision per region/origin period/horizon, including abstentions.
    # Never select the best of six daily runs or repeated monthly observations.
    selected={}
    for path in sorted((archive/'runs').glob('*.json')):
        r=read(path);l=r['ledger'];g=timestamp(l['generated'])
        if g>cut or l.get('policy')!='V15.3c-frozen-01':continue
        if l.get('schema_version')==2:
            try:verify_run(archive,r['run'])
            except (OSError,EOFError,ValueError,KeyError,TypeError) as e:
                rejected.append({'run':r['run'],'reason':'archive integrity: '+str(e)});continue
        for p in l['predictions']+l.get('registry_predictions',[]):
            origin=dt.date.fromisoformat(p['origin_date']);period=f'{origin.year}-Q{(origin.month-1)//3+1}' if p['region']=='US' else origin.isoformat()[:7];key=(p['region'],period,p['horizon'],l['refinement_sha256'],l.get('model_identity',{}).get('sha256') or l['model_sha256'],l.get('runner_sha256'),l.get('optimization_sha256'),p.get('model_version','V15.3c'))
            if p['evidence_qa']=='FAIL' or g.date()!=origin or origin>=dt.date.fromisoformat(p['target_period']):rejected.append({'run':r['run'],'key':key});continue
            if key not in selected or g<selected[key][0]:selected[key]=(g,p,r['run'])
    groups={};pending=0
    for key,(g,p,run) in selected.items():
        o=labels.get((p['region'],p['target_period']))
        if not o or timestamp(o['published_at'])<=g:pending+=1;continue
        row={**p,'run':run,'generated':g.isoformat(),'outcome':o};groups.setdefault((key[0],key[2],key[3],key[4],key[5],key[6],key[7]),[]).append(row)
    def score(rows,key):
        n=len(rows);pos=sum(r['outcome']['y']==1 for r in rows);neg=n-pos;tp=sum(r[key]==1 and r['outcome']['y']==1 for r in rows);tn=sum(r[key]==0 and r['outcome']['y']==0 for r in rows);classified=sum(r[key] in (0,1) for r in rows)
        return {'n':n,'positives':pos,'negatives':neg,'coverage':classified/n if n else None,'recall':tp/pos if pos else None,'balanced_accuracy_penalized':(tp/pos+tn/neg)/2 if pos and neg else None}
    return {'status':'REVIEW_REQUIRED','promotion_gate':'BLOCKED','asof':asof,'pending':pending,'rejected':rejected,'scope':'operator-provided outcomes; schema 2 archive content checked locally, older runs not integrity certified; legacy HTML hash groups remain separate from executable identity groups; remote provenance and labels require independent review; no automatic promotion','groups':[{'region':k[0],'horizon':k[1],'refinement_sha256':k[2],'identity_or_legacy_html_sha256':k[3],'runner_sha256':k[4],'optimization_sha256':k[5],'model_version':k[6],'candidate':score(v,'prediction'),'baseline':score(v,'baseline'),'td01':score(v,'td01') if k[0]=='TW' else None,'rows':v} for k,v in groups.items()]}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',type=pathlib.Path,required=True);p.add_argument('--outcomes',type=pathlib.Path,required=True);p.add_argument('--asof',required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();a.output.write_text(json.dumps(evaluate(a.archive,read(a.outcomes),a.asof),ensure_ascii=False,indent=2),encoding='utf8')
