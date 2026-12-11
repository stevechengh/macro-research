"""Bounded official FSC pagination and persistent same-source history recovery.
Manual files must be exact authorized FSC exports, not third-party estimates.
"""
import csv, io, json, datetime as dt, hashlib
from pathlib import Path
import reliability as rel

ROOT=Path(__file__).resolve().parent
SEED=ROOT/'valuation_history'

def fsc_pages(spec,kind,parse,normalize):
    # Documented schema/data/total/page/limit. Enforce complete pagination and same fields.
    base=spec['url'].rsplit('/',1)[0]+'/data';all_rows=[];schema=None;total=None
    for page in range(1,21):
        obj=json.loads(rel.download(f'{base}?page={page}&limit=500'))
        if obj['page']!=page or type(obj['total']) is not int or not 0<obj['total']<=10000 or not 1<=obj['limit']<=500:raise ValueError('FSC pagination metadata invalid')
        if total is None:total=obj['total'];schema=obj['schema']
        if obj['total']!=total or obj['schema']!=schema:raise ValueError('FSC pagination changed while reading')
        data=obj['data']
        if not isinstance(data,list) or not data or len(data)>obj['limit']:raise ValueError('FSC page rows invalid')
        all_rows.extend(data)
        if len(all_rows)>=total:break
    if len(all_rows)!=total:raise ValueError('FSC incomplete pagination')
    names=[]
    for field in ('年月','公告日期',spec['field']):
        keys=[c['name'] for c in schema if normalize(c.get('display_name') or c['name'])==normalize(field) or normalize(c['name'])==normalize(field)]
        if len(keys)!=1:raise ValueError('FSC JSON field missing/ambiguous: '+field)
        names.append(keys[0])
    out=io.StringIO();writer=csv.writer(out);writer.writerow(['年月','公告日期',spec['field']]);seen=set()
    for r in all_rows:
        if not isinstance(r,dict) or not all(k in r for k in names):raise ValueError('FSC JSON row invalid')
        key=tuple(str(r[k]) for k in names)
        if key in seen:raise ValueError('FSC repeated pagination row')
        seen.add(key);writer.writerow([r[k] for k in names])
    return {**parse(out.getvalue().encode(),kind),'query_mode':'paginated_json','query_url':base,'reported_total':total}

def fsc_load(spec,kind,parse,normalize):
    csv_result=None;csv_error=''
    try:csv_result={**parse(rel.download(spec['url']),kind),'query_mode':'csv_export','query_url':spec['url']}
    except Exception as e:csv_error=rel.error_text(e)
    # No additional requests once a full history is available in the CSV.
    if csv_result and len(csv_result['rows'])>=180:return csv_result
    try:pages=fsc_pages(spec,kind,parse,normalize)
    except Exception as e:
        if csv_result:return {**csv_result,'pagination_note':rel.error_text(e)}
        raise ValueError('CSV: '+csv_error+'; JSON: '+rel.error_text(e)) from e
    if not csv_result:return {**pages,'pagination_note':'CSV unavailable: '+csv_error}
    a={r['month']:r for r in csv_result['rows']};b={r['month']:r for r in pages['rows']};common=set(a)&set(b)
    if len(common)<min(2,len(a)) or any(a[k]!=b[k] for k in common):return {**csv_result,'pagination_note':'CSV/JSON conflict; not spliced','source_conflict':True}
    return {**(pages if len(b)>len(a) else csv_result),'reported_total':pages['reported_total'],'pagination_note':'CSV and JSON overlapping rows match'}

def seed(kind,parse):
    # Explicit repository-owned opt-in manifest. Exact FSC source identity, not a
    # generic CSV importer. Attestation is operator responsibility, not proof of license.
    manifest=SEED/'manifest.json';path=SEED/('fsc_'+kind+'.csv')
    if not manifest.exists() and not path.exists():return None
    if not manifest.exists() or not path.exists():raise ValueError('history seed files incomplete')
    m=json.loads(manifest.read_text(encoding='utf-8'));item=m['files'][kind];raw=path.read_bytes()
    if m.get('authorization')!='GOVERNMENT_OPEN_DATA_LICENSE_V1_CONFIRMED' or item['dataset']!=({'pe':'104039','index':'104142'}[kind]) or item['sha256']!=hashlib.sha256(raw).hexdigest():raise ValueError('history seed provenance/hash mismatch')
    observed=dt.date.fromisoformat(item['retrieved_on']);r=parse(raw,kind)
    if observed>dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date() or any(dt.date.fromisoformat(x['announced'])>observed for x in r['rows']):raise ValueError('history seed dates invalid')
    return {**r,'seed_sha256':item['sha256'],'seed_retrieved_on':item['retrieved_on']}

def preserve_daily(old,new):
    """Daily open feed is a latest-month snapshot. Preserve previous months only.
    On conflicting overlap, reject the refresh (fallback cache remains visible).
    A month explicitly present in a new snapshot is not backfilled from older rows.
    """
    a={r['date']:r for r in (old or {}).get('rows',[])};b={r['date']:r for r in new['rows']}
    if not b:return new
    if any(a[k]['close']!=b[k]['close'] for k in set(a)&set(b)):raise ValueError('daily source revision conflict; review cache before merge')
    earliest=min(b)[:7];keep={k:v for k,v in a.items() if k[:7]<earliest}
    return {**new,'rows':list(v for _,v in sorted({**keep,**b}.items())),'retained_days':len(keep)}

def restore_inputs(doc):
    """Restore missing caches only, from independently hash-checked published input.
    Importing an older snapshot does not make it fresh; next collection must refresh.
    """
    import taiex_valuation as tv
    if doc.get('schema_version') not in (1,2,3):raise ValueError('unsupported archive valuation schema')
    # Validate exact metadata, dates, numeric records and duplicate constraints.
    import os,goodinfo_valuation as gi
    permitted=False  # V16.1g: never restore Goodinfo into the independent source cache
    tv.evaluate(doc if permitted else {k:v for k,v in doc.items() if k!='goodinfo'},dt.datetime.now(tv.TZ_TW).isoformat())
    items=[]
    for k in tv.SOURCES:
        items.append(('FSC_TAIEX_'+k,doc['sources'][k]));items.append(('DGBAS_TAIEX_'+k,doc.get('history',{}).get(k)))
    items.append(('TWSE_TAIEX_DAILY',doc.get('daily')))
    g=doc.get('goodinfo') or {};mode=(os.getenv('GOODINFO_INPUT_MODE') or 'web').lower()
    if permitted and g.get('authorization_attested') is True and g.get('source')==gi.SOURCE and g.get('mode')==mode and mode in ('web','csv'):
        for freq,k in [('MONTH','monthly'),('DATE','daily')]:
            if g.get(k):items.append(('GOODINFO_AUTH_'+freq+'_'+mode,{'rows':g[k],'raw_sha256':g.get(k+'_raw_sha256'),'state':'restored_stale'}))
    restored=[]
    for key,obj in items:
        if not obj or not obj.get('rows') or rel.readcache(key) is not None:continue
        value=dict(obj,restored_from_archive=True)
        rel.CACHE.mkdir(parents=True,exist_ok=True);p=rel.CACHE/(key+'.json');tmp=p.with_suffix('.restore.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False),encoding='utf-8');tmp.replace(p);restored.append(key)
    return restored

def restore_archive(root):
    import gzip,re
    from archive_integrity import verify_run
    from prediction_archive import digest,read
    root=Path(root);candidates=[]
    for p in (root/'runs').glob('*.json'):
        if not re.fullmatch(r'\d+-\d+',p.stem):continue
        try:
            record=read(p)
            if 'taiex_valuation_inputs.json' in record['files']:candidates.append((record['generated'],p.stem))
        except (ValueError,KeyError,OSError):continue
    for _,run in sorted(candidates,reverse=True)[:5]:
        try:
            verified=verify_run(root,run)
            if verified['status']!='PASS':continue
            sha=read(root/'runs'/(run+'.json'))['files']['taiex_valuation_inputs.json'];raw=gzip.decompress((root/'blobs'/sha[:2]/(sha+'.json.gz')).read_bytes())
            if digest(raw)!=sha:raise ValueError('archive valuation digest mismatch')
            return {'run':run,'restored':restore_inputs(json.loads(raw))}
        except (ValueError,KeyError,OSError,TypeError) as e:print('Archive candidate rejected:',run,rel.error_text(e))
    return {'restored':[],'note':'No verified valuation archive available'}

def restore_bundle(path):
    import zipfile
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or sum(x.file_size for x in z.infolist())>250_000_000:raise ValueError('invalid bundle')
        manifest=json.loads(z.read('bundle_manifest.json'));name='data/taiex_valuation_inputs.json';raw=z.read(name)
        if hashlib.sha256(raw).hexdigest()!=manifest['files'][name]:raise ValueError('valuation bundle digest mismatch')
        return {'restored':restore_inputs(json.loads(raw)),'scope':'valuation input hash checked only; no full bundle certification'}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Recover missing valuation caches without making old observations current.');g=parser.add_mutually_exclusive_group(required=True);g.add_argument('--archive',type=Path);g.add_argument('--bundle',type=Path);a=parser.parse_args();print(json.dumps(restore_archive(a.archive) if a.archive else restore_bundle(a.bundle),ensure_ascii=False))
