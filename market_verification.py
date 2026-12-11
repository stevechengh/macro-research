"""Published-market arithmetic cross-check; not verification of vendor identity or ETF total return."""
import datetime as dt,json,math,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SERIES={'DGS10':'rate','DGS2':'rate','DEXTAUS':'price','DTWEXBGS':'price','DCOILWTICO':'oil','DRBLACBS':'quarterRate','DRCLACBS':'quarterRate','SP500':'price','NASDAQCOM':'price'}

def reference(rows,kind,span):
    if not rows:return None
    end=dt.date.fromisoformat(rows[-1][0]);start=end-dt.timedelta(days=span)
    base=next((x for x in reversed(rows) if dt.date.fromisoformat(x[0])<=start),None)
    if not base or (start-dt.date.fromisoformat(base[0])).days>(110 if kind=='quarterRate' else 10) or (kind=='quarterRate' and span<90):return None
    v=rows[-1][1];b=base[1]
    return v-b if kind in ('rate','quarterRate') else (v/b-1)*100 if b>0 and v>0 else None

def audit(site,qa):
    site=Path(site);cases=[];errors=[];skipped=[]
    for k,kind in SERIES.items():
        entry=qa.get('series',{}).get(k,{})
        if not entry.get('current_data_eligible'):skipped.append(k);continue
        try:
            raw=(site/'data/us'/f'{k}.json').read_bytes()
            import hashlib
            if hashlib.sha256(raw).hexdigest()!=qa['payload_sha256'].get(f'us/{k}.json'):raise ValueError('hash mismatch')
            rows=json.loads(raw)['rows']
            for span in (30,90,365):cases.append({'id':k,'kind':kind,'span':span,'rows':rows,'expected':reference(rows,kind,span)})
        except (OSError,ValueError,KeyError,TypeError) as e:errors.append(f'{k}: {e}')
    try:
        if cases:
            script="const E=require('./market_engine');const a=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(a.map(x=>E.stats(x.rows,x.kind,x.rows.at(-1)[0],x.span,true).change)))"
            actual=json.loads(subprocess.run(['node','-e',script],input=json.dumps(cases),text=True,cwd=ROOT,capture_output=True,check=True,timeout=30).stdout)
            if len(actual)!=len(cases):raise ValueError('case count mismatch')
            for case,v in zip(cases,actual):
                e=case['expected'];case.pop('rows');case['actual']=v
                if (e is None)!=(v is None) or (e is not None and not math.isclose(e,v,rel_tol=1e-10,abs_tol=1e-10)):errors.append(f"{case['id']} {case['span']} arithmetic mismatch")
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        errors.append(str(e));cases=[{k:v for k,v in c.items() if k!='rows'} for c in cases]
    return {'status':'FAIL' if errors else 'PASS' if any(c.get('actual') is not None for c in cases) else 'BLOCKED','cases':cases,'checked':len(cases),'numeric':sum(c.get('actual') is not None for c in cases),'skipped':skipped,'errors':errors,'etf_total_return':'NOT_TESTED','sensitivity':'SYNTHETIC_ONLY','scope':'published eligible US market series, JS vs Python period changes; no independent external source verification or real ETF total return validation'}
