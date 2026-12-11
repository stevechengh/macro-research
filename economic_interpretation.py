"""Fixed, conditional economic explanations. No model changes, causal estimates or forecasts."""
import math
from itertools import combinations
from html import escape

POLICY='V15.4b-interpretation-01'
LIMITS=['經濟傳導為待驗證假設，不是已證明原因；共同變化不能證明因果。','情境為條件式監測，不是預測、機率或投資指令。','美台指標口徑、幣別、發布期與頻率可能不同；不直接比較幅度或推估因果時滯。','未觸發與資料不足必須分開；未觀察到證據不等於不存在。']
# Explicit predeclared descriptions: sign of observed value or change, never a causal claim.
# (role, id, field, operator, threshold)
def C(role,id,field,op,threshold=0):return (role,id,field,op,threshold)
def R(id,field='value',op='gt',threshold=0):return C('regime',id,field,op,threshold)
def M(id,op='gt'):return C('momentum',id,'delta',op)
def K(id,field='value',op='gt',threshold=0,role='risk:3m'):return C(role,id,field,op,threshold)
OPS={'gt':lambda a,b:a>b,'lt':lambda a,b:a<b,'ge':lambda a,b:a>=b,'le':lambda a,b:a<=b,'eq':lambda a,b:a==b}
OP_TEXT={'gt':'>','lt':'<','ge':'≥','le':'≤','eq':'='}
FIELD={'value':'本期值','delta':'差值','previous':'比較期值','signal':'規則訊號'}

def valid(e):
    return e is not None and e.get('signal') is not None and e.get('source',{}).get('current_eligible') is True and isinstance(e.get('date'),str) and type(e.get('value')) in (int,float) and math.isfinite(e['value'])
def index(report):
    return {(r,g['role'],e['id']):e for r,region in report['regions'].items() for g in region['groups'] for e in g['items']}
def check(idx,region,spec):
    role,id,field,op,threshold=spec;e=idx.get((region,role,id));v=e.get(field) if valid(e) else None
    usable=type(v) in (int,float) and math.isfinite(v)
    return {'region':region,'role':role,'id':id,'ref':e['key'] if e else None,'field':field,'operator':op,'threshold':threshold,'value':v if usable else None,'date':e.get('date') if usable else None,'unit':(e.get('delta_unit') if field=='delta' else '規則訊號' if field=='signal' else e.get('unit')) if e else None,'status':('MET' if OPS[op](v,threshold) else 'NOT_MET') if usable else 'UNKNOWN'}
def outcome(conditions):
    return 'CONDITIONS_MET' if conditions and all(c['status']=='MET' for c in conditions) else 'NOT_MET' if any(c['status']=='NOT_MET' for c in conditions) else 'INSUFFICIENT_EVIDENCE'
def context(idx,region,specs):
    return [check(idx,region,s) for s in specs]

# All hypotheses remain conditional even when conditions are met. No coefficient or new weight.
HYPOTHESES={
'US':[
 ('US_DEMAND','消費與總體需求',[R('GDPC1'),R('PCECC96')],[R('RRSFS',op='lt'),R('PAYEMS',op='lt')], '消費擴張可能透過商品與服務需求支撐產出。','GDP 成長也可能來自投資、庫存或政府支出；總消費正成長不表示每個零售類別都改善。','核對 GDP 支出貢獻、實質所得、服務消費及零售分項。'),
 ('US_DEMAND_DIVERGENCE','消費與零售分歧',[R('PCECC96'),R('RRSFS',op='lt')],[R('PAYEMS',op='lt'),K('UNRATE','delta','ge',.3)],'商品零售與總消費可能因服務支出或資料期間不同而分歧。','不同頻率、季節調整及基期也可能解釋差異，不能據此認定消費全面轉弱。','觀察同期間商品與服務消費、零售銷售及所得。'),
 ('US_HOUSING','住宅投資壓力',[K('PRFIC1',op='lt')],[R('GPDIC1'),K('T10Y2Y',op='ge',role='risk:6m')],'融資條件、可負擔性及住宅需求可能透過建設活動影響投資。','私人投資仍可能因設備或其他項目擴張；殖利率差不是房貸利率，不能推定貨幣政策造成下降。','核對房貸利率、房屋開工、建照、信貸及投資分項。'),
 ('US_LABOR','就業與消費風險',[R('PAYEMS',op='lt')],[K('UNRATE','delta','lt',.3),K('ICSA','signal','eq',1)],'就業轉弱若持續，可能經所得及信心傳導至消費。','單月就業變動可能反映修訂、調查噪音或產業變化；失業率與請領資料仍需交叉確認。','觀察連續就業、工時、失業率、實質薪資與失業救濟金。')],
'TW':[
 ('TW_EXTERNAL','出口與生產',[R('TW_EXPORT'),R('TW_IP')],[M('TW_EXPORT','lt'),M('TW_IP','lt')],'外部需求若增加，可能透過接單、產能利用及生產支撐經濟活動。','名目新台幣出口亦受價格、匯率及基期影響；生產可能由庫存或國內需求驅動。','核對出口量、美元出口、產業別訂單、庫存及目的地。'),
 ('TW_DOMESTIC','民間消費與內需',[R('TW_CONS')],[M('TW_CONS','lt'),K('TW_UNEMP','delta','ge',.2,role='risk:6m')],'消費正成長可與總體擴張並存，但增速放緩可能反映內需支撐變弱。','出口、投資及消費權重不同；實質消費變動不等於家戶所得或信心變動。','核對實質所得、服務與商品消費、就業和價格。'),
 ('TW_PMI','製造業門檻與減速',[K('TW_PMI','value','ge',50),K('TW_PMI','delta','lt')],[R('TW_IP'),K('TW_LEAD','delta','gt')],'PMI 未低於門檻但較前期下滑，可能意味擴張廣度減弱或接近中性。','PMI 是擴散指數，不是產量成長率；單月變動未必代表轉折。','觀察後續 PMI、新訂單、出口量及工業生產。'),
 ('TW_CYCLE','領先與同時指標',[K('TW_LEAD','delta','gt'),R('TW_COIN','delta','gt')],[M('TW_CONS','lt'),K('TW_PMI','delta','lt')],'領先及同時指標同向上升可作為活動與領先訊號的一致性觀察。','兩者與官方景氣認定依據可能重疊；不等於已證明未來轉折。','核對後續指標變化及正式景氣循環認定。')]
}
SCENARIOS={
'US': [('BASE','基準／現況延續',[R('GDPC1'),R('PCECC96')],'若產出及消費保持正成長，且弱項未擴散，擴張訊號可能延續。'),('UPSIDE','上行情境',[R('RRSFS'),R('PAYEMS'),K('PRFIC1',op='ge')],'若零售、就業與住宅投資回穩，擴張證據將更廣泛。'),('DOWNSIDE','下行情境',[R('RRSFS',op='lt'),R('PAYEMS',op='lt'),K('PRFIC1',op='lt')],'若需求、就業、住宅弱勢持續並擴散，應重新檢視收縮風險。')],
'TW': [('BASE','基準／現況延續',[R('TW_GDP'),R('TW_IP'),R('TW_EXPORT')],'若產出、生產與出口維持正成長，擴張訊號可能延續。'),('UPSIDE','上行情境',[M('TW_CONS'),K('TW_PMI','delta','gt'),M('TW_EXPORT')],'若內需、PMI 和出口增速同步改善，擴張證據將更廣泛。'),('DOWNSIDE','下行情境',[M('TW_EXPORT','lt'),M('TW_IP','lt'),K('TW_PMI','value','lt',50)],'若出口及生產減速且 PMI 跌破門檻，應重新檢視景氣及外需風險。')]
}
LINKS=[('GDP','總體產出同向觀察',('US',R('GDPC1')),('TW',R('TW_GDP')),'若雙方需求同步變化，貿易與投資可能構成傳導渠道。','季增率與年增率不可直接比較；全球共同因素亦可能造成同向。'),('DEMAND_TRADE','美國需求與台灣外需',('US',R('PCECC96')),('TW',R('TW_EXPORT')),'美國最終需求可能經進口、供應鏈及訂單傳導至台灣出口。','台灣出口為名目新台幣總出口，非對美出口量；不同觀測期及第三國需求均可能影響。'),('INVEST_PRODUCTION','美國投資與台灣生產',('US',R('GPDIC1')),('TW',R('TW_IP')),'資本支出可能經設備及零組件訂單影響生產。','總私人投資不是科技設備採購；總工業生產不是特定供應鏈產量。')]

def build(report):
    idx=index(report);regions={};links=[]
    for region,r in report['regions'].items():
        observations=[];hypotheses=[];scenarios=[];divergences=[]
        # One observation per regime indicator; attach momentum only with the same measure/date.
        for g in r['groups']:
            if g['role']!='regime':continue
            for e in g['items']:
                m=idx.get((region,'momentum',e['id'])); usable=valid(e); pair=usable and valid(m) and e['date']==m['date'] and e['mode']==m['mode'] and e['unit']==m['unit']
                observations.append({'id':e['id'],'name':e['name'],'ref':e['key'],'momentum_ref':m['key'] if pair else None,'observation':'UNKNOWN' if not usable else e['classification'],'growth_momentum':m['classification'] if pair else None,'note':'同一期同口徑，方向與動能為不同概念。' if pair else '僅解讀原規則方向；無同口徑動能配對。'})
                if pair and e['signal'] in (-1,1) and m['signal'] in (-1,1) and e['signal']!=m['signal']:
                    divergences.append({'kind':'DIRECTION_MOMENTUM','refs':[e['key'],m['key']],'note':'方向與變化速度不同，不是公式矛盾。'})
        for id,title,conditions,counter,mechanism,alternative,verify in HYPOTHESES[region]:
            c=context(idx,region,conditions);a=context(idx,region,counter)
            hypotheses.append(dict(id=id,title=title,status=outcome(c),conditions=c,counter_checks=a,mechanism=mechanism,alternative=alternative,verification=verify,causal_status='NOT_TESTED'))
        for id,title,conditions,implication in SCENARIOS[region]:
            c=context(idx,region,conditions);scenarios.append(dict(id=id,title=title,conditions=c,status=outcome(c),implication=implication,scope='當前條件觀測；持續性尚待未來資料確認，不是預測'))
        risks=[g for g in r['groups'] if g['role'].startswith('risk:')]
        for a,b in combinations(risks,2):
            if a['state']!=b['state'] and a['state'] not in (None,'INSUFFICIENT_DATA') and b['state'] not in (None,'INSUFFICIENT_DATA'):
                divergences.append({'kind':'HORIZON_DIVERGENCE','roles':[a['role'],b['role']],'states':[a['state'],b['state']],'models':[a['model'],b['model']],'note':'模型或目標期間不同；不能解讀為同一目標矛盾，也不代表風險隨時間下降。'})
        regions[region]={'observations':observations,'hypotheses':hypotheses,'scenarios':scenarios,'divergences':divergences}
    for id,title,(ra,sa),(rb,sb),mechanism,alternative in LINKS:
        a,b=check(idx,ra,sa),check(idx,rb,sb);ea,eb=idx.get((ra,sa[0],sa[1])),idx.get((rb,sb[0],sb[1]));usable=valid(ea) and valid(eb)
        same=usable and ea['frequency']==eb['frequency'] and ea['date']==eb['date']
        av,bv=(ea['signal'],eb['signal']) if usable else (None,None)
        links.append(dict(id=id,title=title,conditions=[a,b],status='INSUFFICIENT_EVIDENCE' if not usable else 'SAME_DIRECTION' if av==bv and av in (-1,1) else 'DIVERGENT_OR_NEUTRAL',period_alignment='SAME_REFERENCE_PERIOD' if same else 'DIFFERENT_PERIOD_OR_FREQUENCY' if usable else 'UNKNOWN',comparison_scope='方向觀察，非幅度比較；不同期不得稱同步',mechanism=mechanism,alternative=alternative,causal_status='NOT_TESTED'))
    return {'policy':POLICY,'regions':regions,'linkage':links,'limits':LIMITS,'causal_validation':'NOT_TESTED','scenario_validation':'NOT_TESTED'}

def audit(report):
    """Check references, condition values, statuses and same-measure numeric contradictions."""
    extension=report.get('interpretation',{});errors=[];idx=index(report); bykey={e['key']:e for e in idx.values()};checked=0;duplicates=0
    for region,r in report['regions'].items():
        known={}
        for g in r['groups']:
            for e in g['items']:
                if not valid(e):continue
                k=(e['id'],e['mode'],e['unit'],e['date'])
                if k in known:
                    duplicates+=1
                    if not math.isclose(e['value'],known[k]['value'],rel_tol=1e-8,abs_tol=1e-8):errors.append('same-measure value contradiction '+e['key'])
                else:known[k]=e
    nodes=[]
    for region,r in extension.get('regions',{}).items():nodes.extend(r.get('hypotheses',[])+r.get('scenarios',[]))
    nodes.extend(extension.get('linkage',[]))
    for node in nodes:
        for c in node.get('conditions',[])+node.get('counter_checks',[]):
            checked+=1
            try:
                expected=check(idx,c['region'],(c['role'],c['id'],c['field'],c['operator'],c['threshold']))
                if c!=expected:errors.append('condition mismatch '+node['id'])
                if c['ref'] and c['ref'] not in bykey:errors.append('invalid evidence reference '+node['id'])
            except (KeyError,TypeError,ValueError):errors.append('malformed condition')
    if extension!=build(report):errors.append('interpretation differs from fixed evidence policy')
    return {'checked_conditions':checked,'same_measure_comparisons':duplicates,'errors':errors,'causal_validation':'NOT_TESTED','scenario_validation':'NOT_TESTED'}

STATUS={'CONDITIONS_MET':'本期條件符合（不是未來結果）','NOT_MET':'本期至少一項條件未符合','INSUFFICIENT_EVIDENCE':'證據不足','SAME_DIRECTION':'兩項規則方向相同','DIVERGENT_OR_NEUTRAL':'方向分歧或中性','MET':'符合','UNKNOWN':'未知','SAME_REFERENCE_PERIOD':'相同觀測期','DIFFERENT_PERIOD_OR_FREQUENCY':'不同觀測期／頻率','POSITIVE':'正向','NEGATIVE':'負向','NEUTRAL':'中性'}
def render(report,region=None):
    x=report['interpretation'];e=lambda v:escape(str(v),quote=True);out=[]
    def condition(c):
        label=c['region']+' '+c['id']+' '+FIELD[c['field']]+' '+OP_TEXT[c['operator']]+' '+str(c['threshold']);v='—' if c['value'] is None else format(c['value'],'.6g');s=e(label)+'；觀測 '+e(v)+' '+e(c['unit'] or '')+'｜'+e(c['date'] or '無有效觀測期')+'；'+e(STATUS.get(c['status'],c['status']))
        if c['ref']:s+='｜<a href="#ev-'+e(c['ref'])+'">證據 '+e(c['ref'])+'</a>'
        return '<li>'+s+'</li>'
    if region:
        r=x['regions'][region];out.append('<article><h3>經濟解釋與傳導假設</h3><p>先區分已觀測現象與可能機制；下列因果假設均未獨立驗證。</p>')
        for a in r['observations']:
            out.append('<p>'+e(a['name'])+'：'+e(STATUS.get(a['observation'],a['observation']))+'；'+e('動能 '+STATUS.get(a['growth_momentum'],str(a['growth_momentum'])) if a['momentum_ref'] else a['note'])+'｜<a href="#ev-'+e(a['ref'])+'">方向證據</a>'+('｜<a href="#ev-'+e(a['momentum_ref'])+'">動能證據</a>' if a['momentum_ref'] else '')+'</p>')
        for a in r['hypotheses']:
            out.append('<details open><summary>'+e(a['title'])+'｜'+e(STATUS[a['status']])+'</summary><p>觀測條件：</p><ul>'+''.join(condition(c) for c in a['conditions'])+'</ul><p>可能機制（假設）：'+e(a['mechanism'])+'</p><p>反向／補充檢查：</p><ul>'+''.join(condition(c) for c in a['counter_checks'])+'</ul><p>其他解釋與限制：'+e(a['alternative'])+'</p><p>後續驗證：'+e(a['verification'])+'</p></details>')
        out.append('</article><article><h3>情境分析｜條件式監測</h3><p>不是預測、機率或投資指令；條件當期符合不代表未來持續。各情境條件並非互斥，基準與下行警示可同時符合。</p>')
        for a in r['scenarios']:out.append('<h4>'+e(a['title'])+'｜'+e(STATUS[a['status']])+'</h4><ul>'+''.join(condition(c) for c in a['conditions'])+'</ul><p>'+e(a['implication'])+'</p>')
        out.append('</article><article><h3>訊號分歧與矛盾檢查</h3>')
        for a in r['divergences']:
            out.append('<p>'+e(' / '.join(a.get('roles',a.get('refs',[]))))+'：'+e(' / '.join(a.get('states',[])))+' '+e(a['note'])+'</p>')
        if not r['divergences']:out.append('<p>未列出方向／動能或時間尺度分歧；不代表模型正確或資料完整。</p>')
        out.append('</article>')
    else:
        out.append('<section id="linkage"><h2>美台經濟關聯｜傳導假設</h2><p>只比較各自規則方向，不是因果分析、幅度比較或領先落後估計。</p>')
        for a in x['linkage']:
            out.append('<article><h3>'+e(a['title'])+'</h3><p>'+e(STATUS[a['status']])+'；'+e(STATUS.get(a['period_alignment'],a['period_alignment']))+'。</p><ul>'+''.join(condition(c) for c in a['conditions'])+'</ul><p>可能傳導：'+e(a['mechanism'])+'</p><p>替代解釋：'+e(a['alternative'])+'</p></article>')
        out.append('<ul>'+''.join('<li>'+e(s)+'</li>' for s in x['limits'])+'</ul></section>')
    return ''.join(out)
