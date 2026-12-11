"""Independent regional quarterly cycle candidate, not an author/NBER replica.
All thresholds are explicit research assumptions; revised history is not vintage data.
No UI, other region, inflation or portfolio variables enter stage classification.
"""
import datetime as dt, calendar, hashlib, json, math, statistics
from pathlib import Path
POLICY='V16.2-quarterly-cycle-01'
PARAMETERS={'confirmation_quarters':2,'recovery_quarters':4,'maturity_quarters':8,'breadth_window':8,'breadth_min':6,'strength_window':20,'labor_stress_pp':0.5,'max_age_days':150}
SOURCES={'US':(('GDPC1','us/GDPC1.json'),('PCECC96','us/PCECC96.json'),('GPDIC1','us/GPDIC1.json'),('UNRATE','us/UNRATE.json')),'TW':(('TW_GDP','tw/gdp.json'),('TW_CONS','tw/exp.json'),('TW_INV','tw/exp.json'),('TW_UNEMP','tw/ndc.json'))}
LABELS={'RECOVERY':'復甦期','GROWTH':'成長期','PROSPERITY':'榮景期','CONTRACTION':'衰退期','UNKNOWN':'週期待確認'}
def num(x):return type(x) in (int,float) and math.isfinite(x)
def quarter(d):return d.year*4+(d.month-1)//3
def qname(k):return f'{k//4}Q{k%4+1}'
def qend(k):
    y=k//4;m=(k%4+1)*3;return dt.date(y,m,calendar.monthrange(y,m)[1])
def load(data,q,id,path,monthly=False):
    meta=q.get('series',{}).get(id,{})
    if not meta.get('historical_data_eligible'):return {},False
    raw=(data/path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=q.get('payload_sha256',{}).get(path):raise ValueError('cycle input digest mismatch: '+path)
    obj=json.loads(raw);rows=obj['rows'] if path.startswith('us/') else obj['series'][id]
    out={};last=None
    for date,v in rows:
        d=dt.date.fromisoformat(date)
        if last is not None and d<=last or not num(v):raise ValueError('cycle invalid rows: '+id)
        last=d;k=d.year*12+d.month-1 if monthly else quarter(d)
        if k in out or (not monthly and (d.month-1)%3):raise ValueError('cycle duplicate/frequency: '+id)
        out[k]=v
    if rows and rows[-1][0]!=meta.get('last'):raise ValueError('cycle last date mismatch: '+id)
    return out,meta.get('current_data_eligible') is True

def calculate(region,series):
    """One forward pass. A missing quarter clears anchor; no bridging gaps.
    First two weak quarters establish local contraction, then two broad-positive
    quarters establish recovery. Maturity = age + breadth, not inflation.
    """
    g,c,i,l=series;rows=[];stage='UNKNOWN';anchor=None;pending=None;run=0;lastweak=None
    if not g or not c or not i:return rows
    start=max(min(g),min(c),min(i));end=min(max(g),max(c),max(i))
    def yoy(s,k):
        a,b=s.get(k),s.get(k-4)
        return (a/b-1)*100 if num(a) and num(b) and b>0 else None
    for k in range(start,end+1):
        vals=[yoy(s,k) if region=='US' else s.get(k) for s in (g,c,i)]
        qoq=(g[k]/g[k-1]-1)*100 if region=='US' and k in g and g.get(k-1,0)>0 else None
        prev_qoq=rows[-1]['gdp_qoq'] if rows else None
        if not all(num(v) for v in vals):
            stage='UNKNOWN';anchor=None;lastweak=None;pending=None;run=0
            rows.append({'quarter':qname(k),'end':qend(k).isoformat(),'stage':stage,'candidate':'UNKNOWN','age_quarters':None,'values':vals,'gdp_qoq':qoq,'reason':'核心季度資料缺漏，重置週期追蹤','broad_positive':None});continue
        broad=vals[0]>0 and vals[1]>0
        weak=vals[0]<0 or sum(v<0 for v in vals)>=2 or (num(qoq) and qoq<0 and num(prev_qoq) and prev_qoq<0)
        prior=rows[-PARAMETERS['breadth_window']+1:];breadth=sum(r.get('broad_positive') is True for r in prior)+int(broad)
        age=k-anchor if anchor is not None else None
        prev=rows[-1] if rows else {};strength=[]
        for j,v in enumerate(vals):
            hist=[r['values'][j] for r in rows[-20:] if num(r['values'][j])]
            strength.append(v>=statistics.median(hist) if len(hist)>=12 else None)
        months=[k//4*12+(k%4)*3+j for j in range(3)]
        def labor_mean(ms):return statistics.mean(l[m] for m in ms) if all(m in l for m in ms) else None
        labor=labor_mean(months);before=labor_mean([m-12 for m in months]);labor_delta=labor-before if num(labor) and num(before) else None
        if weak:
            raw='CONTRACTION';reason='GDP 負成長、廣泛弱化或連續兩季 GDP 季減（美國）'
        elif broad:
            if stage=='CONTRACTION' or (age is not None and age<=4):raw='RECOVERY';reason='收縮後需求恢復，仍處初期'
            elif age is not None and age>=8 and breadth>=6 and vals[2]>0 and prev.get('values',[None]*3)[2] is not None and prev['values'][2]>0:
                raw='PROSPERITY';reason='已觀察到收縮後擴張持續至少8季，近8季至少6季 GDP／消費正成長，投資連續兩季正成長'
            elif stage=='PROSPERITY':raw='PROSPERITY';reason='成熟擴張延續，GDP／消費仍正成長；投資或廣度轉弱須監控'
            elif anchor is not None:raw='GROWTH';reason='收縮後擴張，尚未滿足成熟條件'
            else:raw='UNKNOWN';reason='活動正成長，但缺少可確認的歷史收縮錨點'
        else:raw='UNKNOWN';reason='需求分歧，暫不確認新的週期'
        # Unknown is displayed immediately, without inventing a new stage; one weak
        # quarter is pending and cannot erase the established expansion history.
        if raw==pending:run+=1
        else:pending=raw;run=1
        if raw=='CONTRACTION' and (run>=2 or stage=='CONTRACTION'):
            stage='CONTRACTION';lastweak=k;anchor=None
        elif raw=='RECOVERY' and run>=2:
            if stage=='CONTRACTION' and lastweak is not None:anchor=lastweak
            stage='RECOVERY'
        elif raw in ('GROWTH','PROSPERITY') and run>=2:stage=raw
        elif raw=='UNKNOWN' and run>=2:stage='UNKNOWN';anchor=None;lastweak=None
        shown='UNKNOWN' if raw=='UNKNOWN' else stage
        age=k-anchor if anchor is not None else None
        rows.append({'quarter':qname(k),'end':qend(k).isoformat(),'stage':shown,'candidate':raw,'pending':raw!=shown,'confirmation_run':run,'age_quarters':age,'anchor':qname(anchor) if anchor is not None else None,'values':vals,'gdp_qoq':qoq,'broad_positive':broad,'breadth_8q':breadth,'above_trailing_median':strength,'labor_rate':labor,'labor_delta_yoy_pp':labor_delta,'labor_stress':labor_delta>=.5 if num(labor_delta) else None,'reason':reason})
    return rows

def compare(region,rows,model):
    # Same observation period comparison, not a forecast or independent 4-phase label.
    labels={r.get('target_period'):r.get('actual') for r in model.get(region,{}).get('diagnostic_rows',[]) if r.get('actual') in (0,1)}
    n=unknown=unknown_positive=unknown_negative=tp=tn=fp=fn=0
    for r in rows:
        y=labels.get(r['end'])
        if y not in (0,1):continue
        n+=1
        if r['stage']=='UNKNOWN':
            unknown+=1;unknown_positive+=int(y==1);unknown_negative+=int(y==0);continue
        p=r['stage']=='CONTRACTION';tp+=int(p and y==1);tn+=int(not p and y==0);fp+=int(p and y==0);fn+=int(not p and y==1)
    return {'status':'DESCRIPTIVE' if n else 'NOT_TESTED','label':'NDC 當季最後月份收縮標籤（非四階段）' if region=='TW' else '同目標季度 GDP 季減代理（與輸入重疊，非 NBER）','n':n,'unknown':unknown,'unknown_positive':unknown_positive,'unknown_negative':unknown_negative,'recall_all':tp/(tp+fn+unknown_positive) if tp+fn+unknown_positive else None,'tp':tp,'tn':tn,'fp':fp,'fn':fn,'agreement_all':(tp+tn)/n if n else None,'scope':'修訂資料、觀測期對齊；非即時回測、非獨立四週期準確率'}

def build(data,q,model,generated,region):
    sources=SOURCES[region];loaded=[load(Path(data),q,id,path,j==3) for j,(id,path) in enumerate(sources)]
    today=dt.datetime.fromisoformat(generated.replace('Z','+00:00')).date();series=[x[0] for x in loaded]
    # Ignore incomplete/future observation quarters, even if present in a source.
    series[:3]=[{k:v for k,v in s.items() if qend(k)<=today} for s in series[:3]]
    rows=calculate(region,series);last=rows[-1] if rows else {};current=dict(last)
    reason=[]
    if not all(x[1] for x in loaded[:3]):reason.append('季度核心來源未通過即時資料資格')
    if not last or (today-dt.date.fromisoformat(last['end'])).days>150:reason.append('季度共同觀測期不足或過期')
    if any(s and max(s)!=max(series[0],default=-1) for s in series[:3]):reason.append('核心季度最新觀測期不一致')
    if not loaded[3][1]:current.update(labor_rate=None,labor_delta_yoy_pp=None,labor_stress=None)
    if reason:current.update(stage='UNKNOWN',reason='；'.join(reason),pending=False,age_quarters=None,anchor=None)
    current.setdefault('stage','UNKNOWN');current.setdefault('reason','缺少共同季度歷史資料')
    return {'policy':POLICY,'parameters':PARAMETERS,'engine_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'current':current,'history':rows,'comparison':compare(region,rows,model),'sources':[{'id':id,'path':path,'sha256':q.get('payload_sha256',{}).get(path),'current_eligible':loaded[j][1]} for j,(id,path) in enumerate(sources)],'scope':'工具自訂季度候選規則；修訂資料；非愛榭克原始演算法、非官方景氣日期或獨立實證'}
