"""Independent official valuation history import, no third-party network requests.
Only original DGBAS API JSON, or explicit normalized monthly official exports.
Manual exports have acquisition date, never invented original publication dates.
"""
import argparse,csv,datetime as dt,hashlib,io,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SEED=ROOT/'valuation_history'
ATTEST='DGBAS_OFFICIAL_EXPORT_AND_OPEN_REUSE_CONFIRMED'


def parse_export(raw,kind,observed_on):
    import taiex_valuation as tv
    if raw.lstrip(b'\xef\xbb\xbf \r\n\t').startswith(b'{'):
        return tv.parse_dgbas(raw.decode('utf-8-sig'),kind,observed_on)
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:text=raw.decode('cp950')
    reader=csv.reader(io.StringIO(text));header=[tv.norm(x) for x in next(reader,[])]
    labels=tv.DGBAS[kind]['labels'];fields=[x for x in header if x in labels]
    if len(header)!=2 or header.count('年月')!=1 or len(fields)!=1:raise ValueError('Expected two columns: 年月 and exact official indicator name (not annual or average)')
    i,j=header.index('年月'),header.index(fields[0]);seen={};observed=set();skipped=0;today=dt.date.fromisoformat(observed_on)
    for row in reader:
        if not any(tv.norm(x) for x in row):continue
        if len(row)!=2:raise ValueError('CSV row width mismatch')
        m=tv.period(row[i]);v=tv.norm(row[j]).replace(',','')
        if not m or tv.end(m)>today or m in observed:raise ValueError('Invalid, duplicate or future month')
        observed.add(m)
        if v in ('','-','--','—','…','...','NA','N/A','不適用'):skipped+=1;continue
        n=float(v)
        if not math.isfinite(n) or n>(500 if kind=='pe' else 1000000):raise ValueError('Value outside sanity bounds')
        if n<=0:
            if kind=='pe':skipped+=1;continue
            raise ValueError('Nonpositive index')
        seen[m]={'month':m,'value':n,'announced':None,'observed_on':observed_on}
    if not seen:raise ValueError('No monthly observations')
    return {'rows':list(v for _,v in sorted(seen.items())),'observed_months':sorted(observed),'skipped':skipped,'selected_label':fields[0]}


def read_seed(kind,today):
    import taiex_valuation as tv
    p=SEED/'dgbas_manifest.json'
    if not p.exists():return None
    obj=json.loads(p.read_text(encoding='utf-8'));item=obj['files'][kind];raw=(SEED/('dgbas_'+kind+'.dat')).read_bytes();day=item['retrieved_on']
    if obj.get('authorization')!=ATTEST or item['table']!=tv.DGBAS[kind]['table'] or item['sha256']!=hashlib.sha256(raw).hexdigest() or dt.date.fromisoformat(day)>today:raise ValueError('DGBAS seed identity, attestation, hash or date invalid')
    return {**parse_export(raw,kind,day),'seed_sha256':item['sha256'],'seed_retrieved_on':day,'query_mode':'manual_official_export'}


def install(pe,index,retrieved_on,confirmed=False):
    import taiex_valuation as tv
    today=dt.datetime.now(tv.TZ_TW).date()
    if not confirmed or dt.date.fromisoformat(retrieved_on)>today:raise ValueError('Confirm official source/open reuse and actual retrieval date')
    parsed={};files={};raws={}
    for k,p in [('pe',pe),('index',index)]:
        raw=Path(p).read_bytes();raws[k]=raw;parsed[k]=parse_export(raw,k,retrieved_on)
        files[k]={'table':tv.DGBAS[k]['table'],'sha256':hashlib.sha256(raw).hexdigest(),'retrieved_on':retrieved_on,'source':tv.DGBAS[k]['url']}
    common=set(r['month'] for r in parsed['pe']['rows'])&set(r['month'] for r in parsed['index']['rows'])
    if len(common)<2:raise ValueError('At least two same-month pairs required')
    SEED.mkdir(exist_ok=True)
    for k,raw in raws.items():(SEED/('dgbas_'+k+'.dat')).write_bytes(raw)
    (SEED/'dgbas_manifest.json').write_text(json.dumps({'authorization':ATTEST,'files':files},ensure_ascii=False,indent=2),encoding='utf-8')
    return {'paired_months':len(common),'first':min(common),'last':max(common),'note':'Operator-attested export. FSC overlap still required; not proof of live freshness.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pe',required=True);p.add_argument('--index',required=True);p.add_argument('--retrieved-on',required=True);p.add_argument('--confirm-official-open-data',action='store_true');a=p.parse_args()
    print(json.dumps(install(a.pe,a.index,a.retrieved_on,a.confirm_official_open_data),ensure_ascii=False,indent=2))
