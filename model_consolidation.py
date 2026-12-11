"""V15.3d: freeze model roles, compare matched decisions, do not promote models.
No parameter fitting. Historical comparison is exploratory, not independent.
"""
from datetime import date
import hashlib,json
from pathlib import Path
POLICY='V15.3d-registry-01'
ROLES={'US':{'3m':'V15.3c','6m':'V15.3b'},'TW':{'1m':'V15.3c','3m':'V15.3c','6m':'V15.3b'}}
# TW 6m retained as comparator only; neither version meets research target.
def metrics(rows,key):
    n=len(rows); p=sum(r['y']==1 for r in rows); q=n-p
    tp=sum(r['y']==1 and r[key]==1 for r in rows); tn=sum(r['y']==0 and r[key]==0 for r in rows)
    fp=sum(r['y']==0 and r[key]==1 for r in rows); fn=sum(r['y']==1 and r[key]==0 for r in rows)
    up=p-tp-fn; un=q-tn-fp
    return dict(n=n,positives=p,negatives=q,tp=tp,tn=tn,fp=fp,fn=fn,unknown_positive=up,unknown_negative=un,coverage=(tp+tn+fp+fn)/n if n else None,all_sample_accuracy=(tp+tn)/n if n else None,recall=tp/p if p else None,precision=tp/(tp+fp) if tp+fp else None,false_alert_rate=fp/q if q else None,balanced_accuracy_penalized=(tp/p+tn/q)/2 if p and q else None)
def month(s):
    d=date.fromisoformat(s);return d.year*12+d.month-1

def matched(opt,h):
    old=opt.get('horizons',{}).get(h,{}).get('rows',[])
    new=opt.get('refinement',{}).get('rows',[])
    by={r['date']:r for r in new}; result=[]; excluded=[]
    for r in old:
        if r.get('partition')!='EXPLORATORY':continue
        x=by.get(r['date']); risk=(x or {}).get('risk',{}).get(h)
        if risk is None or r.get('y') not in (0,1) or r.get('baseline')!=(x or {}).get('baseline'):
            excluded.append(r['date']);continue
        result.append(dict(date=r['date'],target_period=r['target_period'],y=r['y'],old=r['risk'],new=risk['prediction'],baseline=r['baseline'],td01=r.get('td01')))
    return result,excluded

def regression(rows):
    a,b,c=(metrics(rows,k) for k in ('old','new','baseline'))
    keys=('coverage','recall','balanced_accuracy_penalized')
    deltas={k:b[k]-a[k] if b[k] is not None and a[k] is not None else None for k in keys}
    # No arbitrary tolerance; trade-offs explicitly flagged rather than silently promoted.
    status='BLOCKED' if any(v is None for v in deltas.values()) else 'REGRESSION' if deltas['balanced_accuracy_penalized']< -1e-12 or deltas['recall']< -1e-12 else 'TRADE_OFF' if deltas['coverage']< -1e-12 or (b['false_alert_rate'] or 0)>(a['false_alert_rate'] or 0)+1e-12 else 'NO_REGRESSION_OBSERVED'
    return dict(status=status,old=a,new=b,baseline=c,delta=deltas,scope='same dates, same target, same payload; revised-data exploration only; no automatic switch')

def onset(rows,region,h):
    """A new onset within (origin, origin+h], only retrospectively noncontraction origins.
    Require contiguous known labels. Signals are existing risk flags, not an onset-trained model.
    """
    step=3 if region=='US' else 1; n=int(h[:-1]); labels={month(r['date']):r.get('actual') for r in rows}; out=[]; censored=0; ongoing=0; unknown_origin=0
    for r in rows:
        i=month(r['date']); current=labels[i]
        if current not in (0,1):unknown_origin+=1;continue
        if current==1:ongoing+=1;continue
        future=[labels.get(i+j) for j in range(step,n+1,step)]
        if any(v not in (0,1) for v in future):censored+=1;continue
        out.append(dict(date=r['date'],y=int(1 in future),candidate=r.get('risk',{}).get(h,{}).get('prediction'),baseline=r.get('baseline'),td01=r.get('td01')))
    def warning(key):
        m=metrics(out,key); runs=[]; run=[]
        for r in out:
            bad=r[key]==1 and r['y']==0
            if run and (not bad or month(r['date'])-month(run[-1])!=step):runs.append(run);run=[]
            if bad:run.append(r['date'])
        if run:runs.append(run)
        m.update(false_alert_runs=[dict(start=r[0],end=r[-1],periods=len(r)) for r in runs],longest_false_alert_run=max(map(len,runs),default=0));return m
    return dict(status='WARN' if out else 'BLOCKED',target='new contraction onset within future window; excludes already contracting origins',signal_model='V15.3c risk flags reused; not onset-trained',scope='retrospective conditional evaluation; current actual label not available as live gate',candidate=warning('candidate'),baseline=warning('baseline'),td01=warning('td01') if region=='TW' else None,censored=censored,ongoing=ongoing,unknown_origin=unknown_origin,rows=out)

def contract(region,item):
    live=item.get('live_research') or {}; old=item.get('live_optimization') or {}; result=[]
    def add(role,version,obj,scope):
        if not obj:return
        items=obj.get('evidence',[])
        result.append(dict(role=role,model=version,as_of=live.get('date'),state=obj.get('state'),score=obj.get('score'),score_kind='directional rule score; not probability',evidence=items,signal_semantics='1=adverse, 0=non-adverse, null=unavailable' if role.startswith('risk:') or role=='shock' else '+1=positive/improving, -1=negative/deteriorating, 0=neutral, null=unavailable',missing=[e.get('id') for e in items if e.get('signal') is None],support=obj.get('support',[]),counter=obj.get('counter',[]),scope=scope))
    for k in ('regime','momentum','shock'):add(k,'V15.3c',live.get(k),'descriptive candidate; not independently certified')
    for h,v in ROLES[region].items():
        obj=live.get('risk',{}).get(h) if v=='V15.3c' else old.get('risk')
        add('risk:'+h,v,obj,'frozen research comparator only' if region=='TW' and h=='6m' else 'frozen research role; no production promotion')
    if region=='TW' and live:
        result.append(dict(role='confirmation',model='TD01',as_of=live.get('date'),state={0:'NOT_CONFIRMED',1:'CONFIRMED'}.get(live.get('td01'),'UNKNOWN'),score=None,evidence=live.get('td01_evidence',[]),scope='rule confirmation only; not an onset forecast'))
    return result

def build(report):
    regions={}
    for region in ('US','TW'):
        item=report.get(region,{});opt=item.get('optimization',{});ref=opt.get('refinement',{}); hs={}
        for h,selected in ROLES[region].items():
            rows,excluded=matched(opt,h); g=regression(rows);g['excluded_dates']=excluded
            if excluded:g['status']='BLOCKED_UNMATCHED'
            hs[h]=dict(registry_model=selected,role_status='COMPARATOR_ONLY' if region=='TW' and h=='6m' else 'RESEARCH_ONLY',regression=g,turning_point=onset(ref.get('rows',[]),region,h),event_level=ref.get('horizons',{}).get(h,{}).get('turning_point'),rows=rows)
        regions[region]=dict(horizons=hs,confirmation={'model':'TD01','status':'RESEARCH_ONLY','metrics':opt.get('td01_benchmark'),'limitation':'NDC label overlap; not onset forecast'} if region=='TW' else {'status':'BLOCKED','reason':'official recession labels unavailable'},momentum_validation={'status':'NOT_TESTED','reason':'independent dated momentum labels needed'},shock_validation={'status':'NOT_TESTED','reason':'independent dated shock event catalog needed'},evidence_contract=contract(region,item))
    return dict(schema_version=1,policy=POLICY,patch=report['patch'],generated=report['generated'],status='INCOMPLETE',production_model='K2',promotion_gate='BLOCKED',registry=ROLES,model_hashes={k:report.get(k) for k in ('runner_sha256','model_sha256','optimization_sha256','refinement_sha256')},consolidation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),scope='fixed research roles chosen after reviewed historical results; no independent validation or refitting',regions=regions)
