"""V16.1 uniform research allocation, no personal inputs or fitted return model.
Existing QA-eligible macro data plus monthly valuation from one eligible source.
Deterministic rule policy, distinct from frozen economic model identity.
"""
import datetime as dt, hashlib, json, math
from pathlib import Path
import taiex_valuation as tv
import valuation_river as vr
PATCH='16.1f'; POLICY='V16.1-allocation-01'
PRESETS={'RECOVERY':(80,15,5),'GROWTH':(75,15,10),'OVERHEAT':(45,30,25),'CONTRACTION':(30,45,25),'MIXED':(60,25,15)}
ADJUST={'VERY_LOW':10,'LOW':5,'FAIR':0,'HIGH':-10,'VERY_HIGH':-20,'UNKNOWN':0}
LABEL={'RECOVERY':'復甦候選','GROWTH':'溫和成長','OVERHEAT':'成長與通膨壓力','CONTRACTION':'收縮／防禦','MIXED':'訊號分歧／轉折未明','UNKNOWN':'核心資料不足'}
STRATEGY={'RECOVERY':'復甦觀察・分批布局','GROWTH':'續抱為主・拉回評估加碼','OVERHEAT':'降低股票曝險・保留流動性','CONTRACTION':'防禦為主・等待止穩','MIXED':'中性配置・避免追高','UNKNOWN':'暫不發布新配置'}

def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def encode(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def number(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def monthnum(s):d=dt.date.fromisoformat(s);return d.year*12+d.month-1

def input_series(data,q,id,path):
    """Qualified source + exact digest + chronological numeric rows; missing isn't neutral."""
    if not q.get('series',{}).get(id,{}).get('current_data_eligible'):return None
    p=data/path
    if not p.is_file() or sha(p.read_bytes())!=q.get('payload_sha256',{}).get(path):raise ValueError('decision input digest mismatch: '+path)
    obj=read(p)
    if obj.get('state') not in ('live','recent_cache'):raise ValueError('decision input collection state: '+id)
    rows=obj.get('rows') if path.startswith('us/') else obj.get('series',{}).get(id)
    if not rows:return None
    if any(not number(x[1]) for x in rows) or any(a[0]>=b[0] for a,b in zip(rows,rows[1:])):raise ValueError('decision invalid observations: '+id)
    if rows[-1][0]!=q['series'][id].get('last'):raise ValueError('decision source date mismatch: '+id)
    return rows

def metric(data,q,id,path,mode,comparison):
    rows=input_series(data,q,id,path)
    if not rows:return {'id':id,'path':path,'value':None,'previous':None,'delta':None,'date':None,'mode':mode,'unit':'%' if mode!='spread' else '百分點','comparison_months':comparison,'reason':'無合格即時資料或比較基期'}
    # Daily spread: use latest observation only; monthly or quarterly compare exact calendar periods.
    latest=rows[-1];n=monthnum(latest[0]);d={monthnum(x[0]):x for x in rows}
    def val(k):
        a=d.get(k);b=d.get(k-12)
        if not a:return None
        if mode=='yoy':return (a[1]/b[1]-1)*100 if b and b[1]>0 else None
        return a[1]
    value=latest[1] if mode=='spread' else val(n);prev=val(n-comparison) if comparison else None
    delta=value-prev if number(value) and number(prev) else None
    return {'id':id,'path':path,'value':value,'previous':prev,'delta':delta,'date':latest[0],'previous_date':d[n-comparison][0] if comparison and n-comparison in d else None,'mode':mode,'unit':'百分點' if mode=='spread' else '%','comparison_months':comparison,'sha256':q['payload_sha256'][path]}

def read_group(report,region,role):
    a=[x for x in report.get('regions',{}).get(region,{}).get('groups',[]) if x.get('role')==role]
    if len(a)>1:raise ValueError('duplicate research group')
    return a[0] if a else {}

def region_summary(report,q,region):
    g=read_group(report,region,'regime');mom=read_group(report,region,'momentum');risk=read_group(report,region,'risk:3m');shock=read_group(report,region,'shock')
    items=g.get('items',[]);valid=[e for e in items if e.get('signal') in (-1,0,1) and q.get('series',{}).get(e['id'],{}).get('current_data_eligible') is True and e.get('source',{}).get('current_eligible') is True]
    # Frozen model's breadth already accounts for observed domains; additionally require >=3 evidence items.
    state=g.get('state','INSUFFICIENT');score=g.get('score');usable=len(valid)>=3 and number(score) and state in ('EXPANSION','SLOWDOWN','RECOVERY','CONTRACTION','TRANSITION')
    return {'state':state if usable else 'INSUFFICIENT','score':score if usable else None,'momentum':mom.get('state','INSUFFICIENT') if usable else 'INSUFFICIENT','risk_3m':risk.get('state','INSUFFICIENT') if usable else 'INSUFFICIENT','shock':shock.get('state','INSUFFICIENT') if usable else 'INSUFFICIENT','positive':sum(e['signal']==1 for e in valid),'negative':sum(e['signal']==-1 for e in valid),'neutral':sum(e['signal']==0 for e in valid),'valid':len(valid),'total':len(items),'usable':usable,'positive_evidence':[{'id':e['id'],'name':e['name'],'value':e['value'],'unit':e['unit'],'date':e['date'],'mode':e['mode'],'ref':e['key']} for e in valid if e['signal']==1],'negative_evidence':[{'id':e['id'],'name':e['name'],'value':e['value'],'unit':e['unit'],'date':e['date'],'mode':e['mode'],'ref':e['key']} for e in valid if e['signal']==-1]}

def credit_state(a,b):
    if any(not number(x['delta']) for x in (a,b)):return 'UNKNOWN'
    ds=[a['delta'],b['delta']]
    if min(ds)>=.1 or max(ds)>=.25:return 'STRESS'
    if max(ds)<=0 and min(ds)<=-.1:return 'EASING'
    return 'LIMITED' # bank delinquency proxy only, not market credit or sentiment confirmed

def inflation_state(m):
    if any(not number(x.get('delta')) or not number(x.get('value')) for x in m):return 'UNKNOWN'
    # US CPI/core CPI yoy, TW CPI already yoy. Explicit engineering conditions, not official targets.
    up=[x['delta']>=.3 for x in m];down=[x['delta']<=-.3 for x in m]
    if all(up):return 'RISING'
    if all(down):return 'FALLING'
    if any(up) and any(down):return 'MIXED'
    if any(up):return 'MIXED'
    if any(down):return 'MIXED'
    return 'STABLE'

def classify(u,t,credit,inf):
    if not u['usable'] or not t['usable']:return 'UNKNOWN'
    # Strong signals are never inferred from unavailable sentiment or a single indicator.
    negative=[x['score']<0 for x in (u,t)];positive=[x['score']>=.25 for x in (u,t)]
    if all(negative) or (any(negative) and credit=='STRESS' and any(x['risk_3m']=='HIGH' for x in (u,t))):return 'CONTRACTION'
    if all(x['score']>=.6 and x['negative']==0 and x['state']=='EXPANSION' and x['risk_3m']=='LOW' and x['momentum']=='IMPROVING' for x in (u,t)) and inf=='RISING':return 'OVERHEAT'
    if credit=='EASING' and any(x['state']=='RECOVERY' for x in (u,t)) and all(x['momentum']=='IMPROVING' for x in (u,t)) and inf in ('STABLE','FALLING'):return 'RECOVERY'
    if all(positive) and all(x['negative']==0 and x['risk_3m']=='LOW' and x['state']=='EXPANSION' for x in (u,t)) and credit in ('LIMITED','EASING') and inf in ('STABLE','FALLING'):return 'GROWTH'
    return 'MIXED'

def allocate(regime,valuation,credit,shock=False):
    if regime=='UNKNOWN':return None
    s,b,c=PRESETS[regime];adj=ADJUST[valuation]
    # No valuation-driven increase in unresolved recession, stress, or missing credit proxy.
    if regime in ('CONTRACTION','MIXED','OVERHEAT') or credit in ('STRESS','UNKNOWN') or shock:adj=min(adj,0)
    target=max(10,min(90,s+adj));caps=[]
    # Delinquency is not a market sentiment measure; no aggressive allocation without confirmation.
    if target>80:target=80;caps.append('缺少市場情緒及即時信用利差，股票上限80%')
    if credit=='UNKNOWN' and target>60:target=60;caps.append('貸款逾期率資料不足，股票上限60%')
    if credit=='STRESS' and target>40:target=40;caps.append('貸款逾期壓力，股票上限40%')
    if shock and target>40:target=40;caps.append('經濟衝擊規則觸發，股票上限40%')
    # Cash/bond ratio fixed by regime; round to nearest 5 points, no duration/FX recommendation.
    bond=5*math.floor(((100-target)*b/(b+c))/5+.5);cash=100-target-bond
    return {'stock':target,'bond':bond,'cash':cash,'base_stock':s,'requested_valuation_adjustment':ADJUST[valuation],'applied_valuation_adjustment':adj,'net_stock_change':target-s,'caps':caps}

def build(site,h,q,m,report,rqa,valuation_input):
    site=Path(site);data=site/'data';generated=h['generated']
    if any(x.get('generated')!=generated or x.get('patch')!=PATCH for x in (h,q,m,report,rqa)):raise ValueError('decision mixed snapshot')
    val=tv.evaluate(valuation_input,generated)
    u,t=(region_summary(report,q,r) for r in ('US','TW'))
    a=metric(data,q,'DRBLACBS','us/DRBLACBS.json','level',6);b=metric(data,q,'DRCLACBS','us/DRCLACBS.json','level',6)
    spread=metric(data,q,'T10Y2Y','us/T10Y2Y.json','spread',0)
    infl=[metric(data,q,'CPIAUCSL','us/CPIAUCSL.json','yoy',3),metric(data,q,'CPILFESL','us/CPILFESL.json','yoy',3),metric(data,q,'TW_CPI','tw/cpi.json','level',3)]
    credit=credit_state(a,b);inf=inflation_state(infl)
    r=classify(u,t,credit,inf)
    if rqa.get('status') not in ('PASS','WARN') or q.get('counts',{}).get('FAIL',0) or any(x.get('status')=='FAIL' for x in q.get('checks',[])) or m.get('status')=='ERROR' or m.get('consolidation',{}).get('production_model')!='K2':r='UNKNOWN'
    shock=any(x['shock']=='ALERT' or x['shock']=='SHOCK_ALERT' for x in (u,t))
    # Actual shock state from frozen engine includes 'OBSERVED_ALERT'; do not drop positive triggers.
    shock=shock or any(e.get('signal')==1 for reg in ('US','TW') for e in read_group(report,reg,'shock').get('items',[]))
    alloc=allocate(r,val['valuation'],credit,shock)
    limits=['本配置為未經投資報酬回測的統一研究規則，非個人化建議。','銀行逾期率為落後的信用壓力代理，缺少高收益債利差及市場情緒，不能確認恐慌落底或中期修正。','台股估值只作台股曝險研究的配置調節；不代表美股或所有 ETF 估值。','債券比例不代表推薦長天期債、信用債或未避險外幣債；利率及匯率仍有風險。','正式景氣模型維持 K2；此處使用已凍結研究候選，前瞻驗證尚未完成。']
    if val['status']!='VALID':limits.append('估值未知：不進行估值調整。'+ '；'.join(val['reasons']))
    missing=sorted(k for k,v in q.get('series',{}).items() if k in ('ICSA','RRSFS','TW_HOURS_DIRECT','TW_PROD_DIRECT') and not v.get('current_data_eligible'))
    if missing:limits.append('目前未納入不合格即時資料：'+', '.join(missing))
    if inf=='RISING' and r=='MIXED':reasons_extra='通膨升溫且實體訊號分歧，不確認全面榮景過熱。'
    else:reasons_extra=None
    if inf=='UNKNOWN':limits.append('通膨比較基期不足，不確認通膨四象限。')
    reasons=[f"美國：{u['positive']}項正向、{u['negative']}項負向；3M風險 {u['risk_3m']}。",f"台灣：{t['positive']}項正向、{t['negative']}項負向；3M風險 {t['risk_3m']}。",'信用壓力代理：'+{'LIMITED':'未觸發逾期壓力門檻','EASING':'逾期壓力緩和','STRESS':'逾期壓力上升','UNKNOWN':'資料不足'}[credit]+'；通膨方向：'+{'RISING':'升溫','FALLING':'降溫','STABLE':'相對平穩','MIXED':'訊號分歧','UNKNOWN':'資料不足'}[inf]+'。']
    if reasons_extra:reasons.append(reasons_extra)
    if alloc:reasons.append(f"基準股票 {alloc['base_stock']}%，估值規則調節 {alloc['applied_valuation_adjustment']:+d} 個百分點；最終股票 {alloc['stock']}%。" )
    if shock:reasons.append('至少一項衝擊規則已觸發，降低配置上限。')
    if alloc:reasons+=alloc['caps']
    action=STRATEGY[r]
    if alloc and (credit=='STRESS' or shock):action='防禦優先・降低曝險'
    elif alloc and val['valuation'] in ('HIGH','VERY_HIGH') and r in ('GROWTH','RECOVERY','MIXED'):action='續抱核心・控制新增股票部位'
    return {'schema_version':1,'patch':PATCH,'generated':generated,'policy':POLICY,'policy_sha256':sha(Path(__file__).read_bytes()),'production_model':'K2','promotion_gate':'BLOCKED','status':'BLOCKED' if not alloc else 'RESEARCH_ONLY','regime':r,'regime_label':LABEL[r],'action':action,'allocation':alloc,'regions':{'US':u,'TW':t},'credit':{'state':credit,'metrics':[a,b,spread],'scope':'銀行逾期率6個月變化；利差僅背景，非信用利差'},'inflation':{'state':inf,'metrics':infl,'scope':'最新年增率與3個月前比較，±0.3pp工程門檻'},'valuation':val,'valuation_input_sha256':sha(encode(valuation_input)),'macro_input_sha256':m.get('input_payload_sha256',{}),'model_identity':m.get('model_identity'),'report_sha256':rqa.get('report_sha256'),'reasons':reasons,'limitations':limits,'triggers':{'increase':'美台活動轉為廣泛正向、3M風險不再分歧，信用壓力未觸發且估值不偏高。若現有資料不足，維持觀察。','decrease':'活動同步轉負、信用逾期壓力或衝擊規則觸發；或月度估值上升進入較高百分位。'},'scope':'deterministic research policy; no investment return validation; no automatic trading or personal portfolio inputs'}

def audit(site,h,q,m,report,rqa,doc,result):
    errors=[];river_qa={}
    try:
        expected=build(site,h,q,m,report,rqa,doc)
        if expected!=result:errors.append('decision deterministic replay mismatch')
        a=result.get('allocation')
        if a and (any(type(a[k])!=int or not 0<=a[k]<=100 for k in ('stock','bond','cash')) or sum(a[k] for k in ('stock','bond','cash'))!=100):errors.append('invalid allocation sum')
        river_qa=vr.audit(result['valuation'],h['generated']);errors.extend(river_qa['errors'])
        for p in result['valuation']['points']:
            if p['bands'] and (p['bands']!=sorted(p['bands']) or any(not math.isclose(x,p['implied_earnings']*y,rel_tol=1e-12) for x,y in zip(p['bands'],p['band_pe']))):errors.append('invalid valuation bands')
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError) as e:errors.append(str(e))
    return {'schema_version':1,'patch':PATCH,'generated':h['generated'],'status':'FAIL' if errors else 'BLOCKED' if result.get('status')=='BLOCKED' else 'PASS','errors':errors,'valuation_status':result.get('valuation',{}).get('status'),'valuation_diagnostics':result.get('valuation',{}).get('diagnostics',{}),'valuation_crosscheck':result.get('valuation',{}).get('crosscheck',{}),'daily_index_status':result.get('valuation',{}).get('daily_index',{}).get('status','UNAVAILABLE'),'river_qa':river_qa,'goodinfo_status':result.get('valuation',{}).get('goodinfo_status'),'active_valuation_source':result.get('valuation',{}).get('active_source','OFFICIAL'),'decision_sha256':sha(encode(result)),'scope':'policy, arithmetic and evidence replay only; not investment performance or independent source certification'}
