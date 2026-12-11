"""Opt-in, local-only NBER cycle-label import. No scraping, redistribution or promotion.
Input requires source, review confirmation, known-through date and complete peak/trough pairs.
Do not interpret the absence of a published cycle date as a confirmed expansion.
"""
import argparse,datetime as dt,json,re
from pathlib import Path
SOURCE='https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions'

def month(s):
    if not re.fullmatch(r'\d{4}-\d{2}',s):raise ValueError('expected YYYY-MM')
    return dt.date.fromisoformat(s+'-01')
def next_month(d):return dt.date(d.year+d.month//12,d.month%12+1,1)
def expand(doc):
    if doc.get('source')!=SOURCE or doc.get('operator_verified_complete') is not True or doc.get('authorized_local_use') is not True:raise ValueError('independently verify source, complete period and local-use authorization first')
    first,last=map(month,(doc['first_month'],doc['confirmed_through']))
    published=dt.date.fromisoformat(doc['reviewed_on'])
    if first>last or last>=published.replace(day=1):raise ValueError('invalid confirmed window')
    cycles=[];prior=None
    for c in doc['cycles']:
        p,t=map(month,(c['peak'],c['trough']))
        if p>=t or t>last or (prior is not None and p<=prior):raise ValueError('overlapping, open or unsorted cycle')
        cycles.append((p,t));prior=t
    rows=[];d=first
    while d<=last:
        rows.append({'date':d.isoformat(),'label':int(any(p<d<=t for p,t in cycles))});d=next_month(d)
    return {'status':'REVIEW_REQUIRED','target':'NBER month; peak exclusive, trough inclusive','source':SOURCE,'reviewed_on':doc['reviewed_on'],'scope':'operator-confirmed complete historical window only; no NBER data bundled; not GDP proxy, no model promotion or vintage certification','rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.write_text(json.dumps(expand(json.loads(a.input.read_text())),ensure_ascii=False,indent=2),encoding='utf-8')
