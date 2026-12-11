"""Evaluate externally curated momentum/shock labels; no inferred labels or automatic promotion.
Input list: region,date,kind,label,source,published_at. Labels must be independently curated.
"""
import argparse,json
from pathlib import Path
from datetime import date,datetime
from collections import Counter

ALLOWED={'momentum':{'IMPROVING','DETERIORATING','MIXED'},'shock':{'ALERT','NO_ALERT'}}
def evaluate(report,labels):
    results={};seen=set();cut=datetime.fromisoformat(report['generated'].replace('Z','+00:00'))
    if cut.tzinfo is None:raise ValueError('report timestamp timezone required')
    for row in labels:
        region,day,kind,label=(row[k] for k in ('region','date','kind','label'));k=(region,day,kind)
        pub=datetime.fromisoformat(row['published_at'].replace('Z','+00:00'))
        if region not in ('US','TW') or kind not in ALLOWED or label not in ALLOWED[kind] or not row['source'].startswith('https://') or pub.tzinfo is None or pub>cut or pub.date()<date.fromisoformat(day) or k in seen:raise ValueError('invalid, duplicate or future label: '+str(k))
        seen.add(k)
        by={r['date']:r for r in report[region].get('optimization',{}).get('refinement',{}).get('rows',[])}
        r=by.get(day);p=r.get(kind) if r else None
        if kind=='shock':p='ALERT' if p in ('SINGLE_DOMAIN_ALERT','MULTI_DOMAIN_STRESS') else 'NO_ALERT' if p=='NO_OBSERVED_ALERT' else None
        if p not in ALLOWED[kind]:p=None
        results.setdefault((region,kind),[]).append({'date':day,'actual':label,'prediction':p,'source':row['source'],'published_at':row['published_at']})
    groups=[]
    for (region,kind),rows in results.items():
        n=len(rows);classes=sorted(ALLOWED[kind]);counts=Counter((r['actual'],r['prediction'] or 'UNKNOWN') for r in rows)
        groups.append({'region':region,'kind':kind,'n':n,'coverage':sum(r['prediction'] is not None for r in rows)/n,'all_sample_accuracy':sum(r['prediction']==r['actual'] for r in rows)/n,'confusion':{a:{p:counts[a,p] for p in classes+['UNKNOWN']} for a in classes},'rows':rows})
    return {'status':'REVIEW_REQUIRED' if groups else 'NOT_TESTED','promotion_gate':'BLOCKED','scope':'operator-supplied labels; independence, completeness and source provenance require review; revised historical replay only','groups':groups}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',type=Path,required=True);p.add_argument('--labels',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.write_text(json.dumps(evaluate(json.loads(a.report.read_text()),json.loads(a.labels.read_text())),ensure_ascii=False,indent=2),encoding='utf8')
