"""Taiwan official keyless structural series. No forecasts or synthetic gap filling."""
import csv, datetime as dt, io, re, urllib.error, urllib.parse, urllib.request, zipfile
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
import reliability as rel
import source_diagnostics as sd
import unicodedata
import threading

POP_PAGE='https://data.gov.tw/dataset/14224'
POP_QUERY='https://statis.moi.gov.tw/micst/webMain.aspx'
POP_RESOURCE='https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/AF3E3AAB-1774-498D-9AAC-9EA4C6425A5F/resource/49EBD688-7D79-4783-B91C-D0FDF8450F34/download'
PAYROLL_PAGE='https://www.stat.gov.tw/News_Content.aspx?n=2723&s=105081'
POP_IDS=['TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO']
TABLES={'productivity':(20,'歷年製造業受僱者勞動生產力指數','TW_PROD_DIRECT'), 'hours':(5,'歷年製造業受僱員工每人每月總工時','TW_HOURS_DIRECT')}

def norm(x):return rel.norm(unicodedata.normalize('NFKC',str(x))).replace('～','~').replace('－','-').replace('–','-').replace('：',':')
def number(x):
    s=norm(x).replace(',',''); return float(s) if re.fullmatch(r'[+-]?\d+(?:\.\d+)?',s) else None

def month(x):
    s=norm(x).replace('民國',''); s=re.sub(r'(?:月底|月\(底\)|月末)$','月',s)
    # Never convert annual or cumulative observations into a month.
    m=re.fullmatch(r'(\d{2,4})(?:年|[./M-])(\d{1,2})(?:月)?',s,re.I) or re.fullmatch(r'(\d{3}|\d{4})(\d{2})(?:\.0)?',s)
    if not m:
        full=re.fullmatch(r'(\d{4})-(\d{2})-01',s)
        if full:m=full
    if not m:return None
    y,n=map(int,m.groups()); y+=1911 if y<1911 else 0
    try:d=dt.date(y,n,1)
    except ValueError:return None
    return d.isoformat() if d<dt.date.today().replace(day=1) and y>=1990 else None

def population_url(start=None,end=None):
    today=dt.date.today(); end=end or (today.replace(day=1)-dt.timedelta(days=32))
    start=start or dt.date(2001,1,1)
    params={'sys':220,'kind':21,'type':1,'funid':'c0110201','cycle':41,'outmode':12,'utf':1,'compmode':0,'outkind':3,'fldlst':1111,'codspc0':'0,2,3,2,6,1,9,1,12,1,15,16,','rdm':'aufy0rpU','ym':f'{start.year-1911}{start.month:02}','ymt':f'{end.year-1911}{end.month:02}'}
    return POP_QUERY+'?'+urllib.parse.urlencode(params)

NATIONAL={'全國','總計','全國總計','台閩地區','台閩地區總計','中華民國','全國合計','台灣地區及金馬地區','總計(全國)','全國(總計)','總計全國','總計(台閩地區)'}
def national(x):return norm(x) in NATIONAL

def population_csv(raw, minimum=24):
    text=rel.decode(raw); dialect=csv.excel_tab if '\t' in (text.splitlines() or [''])[0] else csv.excel
    rows=list(csv.reader(io.StringIO(text),dialect)); candidates=[]; shapes=[]
    # MOI CSV combines date / area / sex in a single dimension. Annual rows
    # (e.g. 106年/區域別總計/計) must NEVER be interpreted as January or December.
    for i,h in enumerate(rows[:12]):
        h=[norm(x) for x in h]
        if len(h)>=5 and h[:2]==['人口數','人口數'] and all(a in h[j] for j,a in [(2,'0至14'),(3,'15至64'),(4,'65歲以上')]):
            combined={k:[] for k in POP_IDS}; rejected=0
            for r in rows[i+1:]:
                if len(r)<5:continue
                parts=[norm(x) for x in r[0].split('/')]
                if len(parts)!=3 or parts[1] not in ('區域別總計','全國','全國總計','總計') or parts[2] not in ('計','總計','合計'):continue
                d=month(parts[0]);
                if not d:continue
                try:vals=_population_values(*[number(x) for x in r[1:5]])
                except ValueError:rejected+=1;continue
                for k,v in zip(POP_IDS,vals):combined[k].append((d,v))
            if combined[POP_IDS[0]] and not rejected:candidates.append({k:rel.valid_rows(v) for k,v in combined.items()})
    for i,h in enumerate(rows[:12]):
        h=[norm(x) for x in h]
        def idx(pred):
            cols=[j for j,v in enumerate(h) if pred(v)];return cols[0] if len(cols)==1 else None
        t=idx(lambda v:v in ('年月','統計年月','統計期','統計期別','年月別','時間','時間別','日期','年/月','date','statistic_yyymm','year_month') or v.endswith(('_統計期','_統計期別','_年月','_時間別','_年月別')))
        g=idx(lambda v:v in ('區域別','地區','地區別','區域','縣市別','區域名稱','區域別_區域別','site_id','region') or v.endswith(('_區域別','_地區別','_區域名稱')))
        def age(v,a):return a in v and not any(k in v for k in ('比率','百分比','比例','%','男','女'))
        a=idx(lambda v:age(v,'0至14') or age(v,'0~14') or age(v,'0-14'))
        b=idx(lambda v:age(v,'15至64') or age(v,'15~64') or age(v,'15-64'))
        c=idx(lambda v:age(v,'65歲以上') or age(v,'65以上'))
        if None in (a,b,c):continue
        # The public catalogue lists two identical 人口數 dimensions. Use unique
        # observed date/region columns only after all three age headers match.
        following=rows[i+1:]; other=set(range(len(h)))-{a,b,c}
        def observed(predicate):return [j for j in sorted(other) if sum(len(r)>j and bool(predicate(r[j])) for r in following)>=2]
        t_candidates=observed(month); g_candidates=observed(national)
        if t is None and len(t_candidates)==1:t=t_candidates[0]
        if g is None and len(g_candidates)==1:g=g_candidates[0]
        p=idx(lambda v:v in ('人口數','人口數_合計','人口數_統計','總人口數','總人口','人口數合計','合計','總計','people_total') and h.count(v)==1)
        if p in (t,g):p=None
        shapes.append({'header_row':i+1,'headers':[sd.label(x) for x in h[:20]],'date_candidates':t_candidates,'national_candidates':g_candidates,'age_columns':[a,b,c],'selected_date':t,'selected_region':g,'selected_total':p})
        if None in (t,g) or len({t,g,a,b,c})!=5:continue
        out={k:[] for k in POP_IDS}; rejected=0
        for r in following:
            if len(r)<=max(t,g,a,b,c,p or 0) or not national(r[g]):continue
            d=month(r[t]); vals=[number(r[j]) for j in (a,b,c)]
            if not d:continue # annual or other frequency
            if any(v is None or v<0 or v!=int(v) for v in vals):rejected+=1;continue
            young,work,old=vals; total=sum(vals)
            if not 15_000_000<=total<=30_000_000 or not total*.4<=work<=total*.85:rejected+=1;continue
            if p is not None and number(r[p])!=total:rejected+=1;continue
            for k,v in zip(POP_IDS,(total,work,old/total*100,(young+old)/work*100)):out[k].append((d,v))
        shapes[-1]['accepted_rows']=len(out[POP_IDS[0]]);shapes[-1]['rejected_national_rows']=rejected
        if out[POP_IDS[0]] and not rejected:candidates.append({k:rel.valid_rows(v) for k,v in out.items()})
    if len(candidates)!=1 or len(candidates[0][POP_IDS[0]])<minimum:
        raise sd.StructureError(f'MOI: expected national monthly age counts, at least {minimum} months; candidates={len(candidates)}, rows={len(rows)}',{'format':'CSV','rows':len(rows),'header_preview':sd.headers(rows,3,16),'candidates':shapes[:6]})
    return candidates[0]

class Links(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.current=[dict(attrs).get('href',''),'']
    def handle_data(self,data):
        if self.current is not None:self.current[1]+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.current is not None:self.links.append(self.current);self.current=None

def links(raw):
    p=Links();p.feed(rel.decode(raw));return p.links

def trusted_url(base,href,hosts):
    u=urllib.parse.urljoin(base,href); p=urllib.parse.urlsplit(u)
    if p.scheme!='https' or p.hostname not in hosts or p.username or p.password:raise ValueError('Untrusted official link')
    return urllib.parse.urlunsplit((p.scheme,p.netloc,urllib.parse.quote(p.path,safe="/%:@"),p.query,p.fragment))

def payroll_links(raw):
    found=[]
    for href,label in links(raw):
        m=re.fullmatch(r'(\d{2,3})年(\d{1,2})月薪資與生產力統計月報',norm(label))
        if m:
            y,n=map(int,m.groups())
            if 1<=n<=12 and month(f'{y}年{n}月'):found.append((y*12+n, trusted_url(PAYROLL_PAGE,href,{'www.stat.gov.tw'})))
    if not found:raise ValueError('DGBAS monthly bulletin link missing')
    return sorted(set(found),reverse=True)

def latest_payroll(raw):return payroll_links(raw)[0][1]

def table_link(raw,base,no):
    candidates=[]
    for href,label in links(raw):
        u=urllib.parse.urljoin(base,href); path=urllib.parse.unquote(urllib.parse.urlsplit(u).path)
        if norm(label).upper() in ('(ODS)','ODS') and re.search(r'/(?:表|table\s*)0?'+str(no)+r'\.ods$',path,re.I):candidates.append(trusted_url(base,href,{'ws.dgbas.gov.tw','www.stat.gov.tw'}))
    if len(set(candidates))!=1:raise ValueError('DGBAS table '+str(no)+' ODS link missing/ambiguous')
    return candidates[0]

T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
P='{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
def ods_tables(raw, metadata=None):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.getinfo('content.xml').file_size>rel.MAX:raise ValueError('ODS XML too large')
        content=z.read('content.xml')
    if b'<!DOCTYPE' in content.upper() or b'<!ENTITY' in content.upper():raise ValueError('Unsafe XML')
    root=ET.fromstring(content)
    for tab in root.iter(T+'table'):
        rows=[]
        for row in tab.iter(T+'table-row'):
            cells=[]
            for c in row:
                if c.tag not in (T+'table-cell',T+'covered-table-cell'):continue
                rep=int(c.get(T+'number-columns-repeated','1'))
                if rep<1:raise ValueError('Invalid ODS repetition')
                text=' '.join(''.join(p.itertext()) for p in c.iter(P+'p')).strip()
                value=c.get(O+'date-value',c.get(O+'value',c.get(O+'string-value',text)))
                cells.extend([value]*min(rep,max(0,100-len(cells))))
                if len(cells)>=100:break
            if any(str(x).strip() for x in cells):
                rep=int(row.get(T+'number-rows-repeated','1'))
                if rep!=1:raise ValueError('Repeated nonempty ODS row')
                rows.append(cells)
                if len(rows)>5000:raise ValueError('Too many ODS rows')
        if metadata is not None:metadata.append({'name':sd.label(tab.get(T+'name','')),'rows':len(rows),'header_preview':sd.headers(rows,12,10)})
        yield rows

def _payroll_period(prefix,year):
    # Annual and year-to-date rows establish the year only. Do not output their averages.
    for x in prefix:
        d=month(x)
        if d:return d,int(d[:4])
    joined=''.join(norm(x).replace('民國','') for x in prefix)
    explicit=re.fullmatch(r'(\d{2,4})年(\d{1,2})月(?:Jan\.?|Feb\.?|Mar\.?|Apr\.?|May|June?|July?|Aug\.?|Sept?\.?|Oct\.?|Nov\.?|Dec\.?)',joined,re.I)
    if explicit:
        d=month(f'{explicit[1]}年{explicit[2]}月')
        if d:return d,int(d[:4])
    # Actual bilingual publication: 112年平均 Ave.,2023; 113年1至4月 Ave.,2024.
    m=re.match(r'^(\d{2,4})年(?:平均|[0-9]{1,2}(?:至|~|-)[0-9]{1,2}月|)',joined)
    if m:
        y=int(m[1]); y+=1911 if y<1911 else 0
        if 1990<=y<=dt.date.today().year:year=y
        # A date split over separate year and month cells is a monthly observation.
        if len(prefix)>1 and re.fullmatch(r'\d{2,4}年',norm(prefix[0])):
            mm=re.fullmatch(r'(\d{1,2})月?',norm(prefix[1]))
            if mm:return month(f'{year}年{mm[1]}月'),year
        return None,year
    # Numeric year and month cells in spreadsheets.
    if len(prefix)>1:
        y=re.fullmatch(r'(\d{2,4})(?:\.0)?',norm(prefix[0]))
        if y:
            y=int(y[1]); y+=1911 if y<1911 else 0
            if 1990<=y<=dt.date.today().year:
                year=y
                mm=re.fullmatch(r'(\d{1,2})(?:月|\.0)?',norm(prefix[1]))
                if mm:return month(f'{year}年{mm[1]}月'),year
                return None,year
    if not year:return None,year
    for k,x in enumerate(prefix):
        s=norm(x)
        m=re.fullmatch(r'(\d{1,2})月(?:Jan\.?|Feb\.?|Mar\.?|Apr\.?|May|June?|July?|Aug\.?|Sept?\.?|Oct\.?|Nov\.?|Dec\.?)?',s,re.I)
        if not m and k==1:m=re.fullmatch(r'(\d{1,2})(?:\.0)?',s)
        if m:return month(f'{year}年{m[1]}月'),year
    return None,year

def payroll_rows(raw,group,minimum=24,meta=None,release=None):
    no,title,key=TABLES[group]; candidates=[]; structures=[]; decisions=[]
    for rows in ods_tables(raw,structures):
        heading=''.join(norm(v) for r in rows[:20] for v in r)
        metric=('勞動生產力指數' if group=='productivity' else '每人每月總工時')
        if norm(title) not in heading and not ('製造業' in heading and metric in heading):continue
        cols={j for r in rows[:20] for j,v in enumerate(r) if norm(v).lower().strip('()') in ('製造業','manufacturing','製造業manufacturing','製造業(manufacturing','製造業總計','製造業合計','製造業total')}
        if not cols and norm(title) in heading:
            cols={j for r in rows[:20] for j,v in enumerate(r) if norm(v).lower() in ('總計','總計total','total','合計','合計total')}
        decision={'aggregate_columns':sorted(cols),'metric_header':metric};decisions.append(decision)
        if len(cols)!=1:continue
        j=next(iter(cols)); vals=[]; year=None
        # Verify base-year for safe historical combination. No automatic rebasing.
        bases=set()
        for m in re.finditer(r'(?:基期:?(?:民國)?|baseperiod:?)?(\d{2,4})(?:年)?=100',heading,re.I):
            by=int(m[1]); by+=1911 if by<1911 else 0
            if 1990<=by<=dt.date.today().year:bases.add(by)
        base=next(iter(bases)) if len(bases)==1 else None
        for r in rows:
            if len(r)<=j:continue
            d,year=_payroll_period(r[:min(j,3)],year)
            if not d:continue
            if release and d>release:continue
            v=number(r[j]); limit=(10,500) if group=='productivity' else (20,350)
            if v is not None and limit[0]<=v<=limit[1]:vals.append((d,v))
        vals=rel.valid_rows(vals);decision.update(monthly_rows=len(vals),base_year=base)
        if len(vals)>=minimum and (not release or vals[-1][0]==release):candidates.append((vals,base))
    if len(candidates)!=1:
        raise sd.StructureError(f'DGBAS ODS: manufacturing monthly aggregate not uniquely recognized; candidate sheets={len(candidates)}',{'format':'ODS','table_number':no,'minimum_months':minimum,'sheets':structures[:4],'decisions':decisions[:8]})
    if meta is not None:meta.update(base_year=candidates[0][1],sheets=structures[:4],decisions=decisions[:8])
    return {key:candidates[0][0]}

def _download(url):
    # More generous timeout only for the slow Taiwan structural sources.
    req=urllib.request.Request(url,headers={'User-Agent':'MacroResearch/15.1g','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=30) as res:raw=res.read(rel.MAX+1)
    if len(raw)>rel.MAX:raise ValueError('Response too large')
    return raw

def population_windows(today=None):
    today=today or dt.date.today(); end=today.year*12+today.month-1-2
    def date(i):return dt.date(i//12,i%12+1,1)
    for i in range(3):
        hi=end-i*12;lo=max(2001*12,hi-11)
        if hi>=lo:yield date(lo),date(hi)

def population_history(download=_download):
    # Only publish explicitly dated national monthly releases with per-period URLs.
    # The annual MOI resource is intentionally excluded: V15.1i had 12 rows
    # whose provenance could not be established from its health snapshot.
    news,details=population_news_history(download)
    provenance=details[0].get('accepted_periods',{})
    dates={d for d,_ in news[POP_IDS[0]]}
    if dates!=set(provenance) or any(not re.fullmatch(r'https://www\.ris\.gov\.tw/info-liferay/app/channel/news(?:English)?Detail/\d{7,10}',url) for url in provenance.values()) or any({d for d,_ in news[k]}!=dates for k in POP_IDS):
        raise sd.StructureError('Population provenance mismatch',{'format':'HTML','stage':'monthly provenance','count':len(dates),'provenance_count':len(provenance)})
    if len(dates)<12:raise sd.StructureError('MOI: insufficient verified monthly news observations',{'format':'HTML','valid_months':len(dates),'attempts':details})
    audit=sd.period_audit(news[POP_IDS[0]],'M')
    warning=[]
    if audit['missing_periods']:warning.append(f"{audit['missing_periods']} missing monthly periods; no interpolation")
    if len(dates)<60:warning.append(f"{len(dates)} verified months; structural research target 60 months")
    return {'series':news,'source':'內政部戶政司 / 全國戶籍人口月報（逐月來源驗證；不混入年度資料）','url':RIS_NEWS,'history_warning':'; '.join(warning),'source_diagnostics':details,'observation_sources':provenance}


_PAYROLL_LOCK=threading.Lock()
_PAYROLL_LIST=None

def reset_payroll_list():
    global _PAYROLL_LIST
    with _PAYROLL_LOCK:_PAYROLL_LIST=None

def _payroll_list(download,share):
    global _PAYROLL_LIST
    with _PAYROLL_LOCK:
        if share and _PAYROLL_LIST is not None:return _PAYROLL_LIST,[]
        errors=[]
        for landing in (PAYROLL_PAGE,'https://www.stat.gov.tw/News_Content.aspx?n=3102&s=105081'):
            try:
                found=payroll_links(download(landing))
                if share:_PAYROLL_LIST=found
                return found,errors
            except Exception as e:errors.append(rel.error_text(e))
        raise sd.StructureError('DGBAS monthly bulletin list unavailable',{'format':'HTML','errors':errors})

def payroll_history(group, download=_download, share=False):
    found,errors=_payroll_list(download,share);details=[]
    latest=found[0]; y=(latest[0]-1)//12; key=TABLES[group][2]; chosen=[latest]
    # Download the latest bulletin plus year-end editions to obtain monthly histories.
    for prev in range(y-1,y-4,-1):
        item=next((x for x in found if x[0]==prev*12+12),None)
        if item:chosen.append(item)
    # One earlier transition-year bulletin may contain a longer same-base overlap.
    # No rebasing or ratio stitching without separately verified overlap.
    if group=='productivity':
        extra=next((x for x in found if x[0]==(y-2)*12+6),None)
        if extra and extra not in chosen:chosen.append(extra)
    chosen.sort(reverse=True)
    merged={};base=None;first_url=''
    for stamp,page in chosen:
        period=month(f'{(stamp-1)//12}年{(stamp-1)%12+1}月');stage='bulletin links'
        try:
            url=table_link(download(page),page,TABLES[group][0]);stage='ODS download';raw=download(url);stage='ODS parse';meta={}
            result=payroll_rows(raw,group,minimum=6,meta=meta,release=period)
            if not merged:
                base=meta['base_year'];first_url=url
            elif group=='productivity' and (base is None or meta['base_year']!=base):raise ValueError('DGBAS different or unknown productivity base year; history not merged')
            for d,v in result[key]:merged.setdefault(d,v)
            details.append({'period':period,'state':'parsed','monthly_rows':len(result[key]),'base_year':meta['base_year']})
        except Exception as e:
            errors.append(f'{period} {stage}: '+rel.error_text(e));details.append({'period':period,'stage':stage,'error':rel.error_text(e),**({'structure':e.detail} if hasattr(e,'detail') else {})})
            if not merged:raise sd.StructureError('DGBAS latest bulletin failed; '+errors[-1],{'format':'ODS','attempts':details})
    if len(merged)<12:raise sd.StructureError('DGBAS fewer than 12 verified monthly observations',{'format':'ODS','attempts':details})
    if len(merged)<24:errors.append(f'Only {len(merged)} verified monthly observations; short history, target >=24')
    return {'series':{key:rel.valid_rows(merged.items())},'source':'主計總處 / 薪資與生產力統計月報 表'+str(TABLES[group][0])+'（歷期月資料；非年度平均）','url':first_url,'history_warning':' | '.join(errors),'source_diagnostics':details[:6]}

def get(group,force=False):
    return rel.cached(('TW_15j_' if group=='population' else 'TW_15e_')+group,lambda:population_history(_download) if group=='population' else payroll_history(group,_download,share=True),force)

RIS_NEWS='https://www.ris.gov.tw/info-liferay/app/channel/newsEnglish/1?view=top'
RIS_DETAIL='https://www.ris.gov.tw/info-liferay/app/channel/newsEnglishDetail/'
RIS_ZH_DETAIL='https://www.ris.gov.tw/info-liferay/app/channel/newsDetail/'
RIS_ZH_SEEDS={'2026-10-01':'26309287','2026-11-01':'26337285','2025-07-01':'25219065','2025-06-01':'25185990','2025-05-01':'25156920','2025-04-01':'25126909','2025-03-01':'25100906','2025-02-01':'25065876','2025-01-01':'25041866','2024-12-01':'25010858'}
# Verified public monthly report URLs, not hard-coded economic observations.
# The live index supplies subsequent releases; every document verifies its own period.
RIS_SEEDS={'2025-08-01':'26245243','2025-09-01':'26245245','2025-10-01':'26245246','2025-11-01':'26245248','2025-12-01':'26245250','2026-01-01':'26245251','2026-02-01':'26245253','2026-03-01':'26245255','2026-04-01':'26245256','2026-05-01':'26245257','2026-06-01':'26245259','2026-07-01':'26245260','2026-08-01':'26247263','2026-09-01':'26278262'}

def _population_values(total,young,work,old):
    if any(v is None or v<0 or v!=int(v) for v in (total,young,work,old)) or not 15_000_000<=total<=30_000_000 or young+work+old!=total or not .4*total<=work<=.85*total:
        raise ValueError('MOI national age counts do not reconcile')
    return total,work,old/total*100,(young+old)/work*100

class RISPage(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.text=[];self.anchors=[];self.a=None;self.hidden=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style'):self.hidden+=1
        if tag=='a':self.a=[a,[]]
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.hidden=max(0,self.hidden-1)
        if tag=='a' and self.a:self.anchors.append(self.a);self.a=None
    def handle_data(self,data):
        if self.hidden:return
        self.text.append(data)
        if self.a:self.a[1].append(data)

def _news_period(text):
    m=re.search(r'Household registration statistics data analysis in\s+([A-Za-z]+)\s+(20\d{2})',text,re.I)
    if not m:return None
    for fmt in ('%b %Y','%B %Y'):
        try:return dt.datetime.strptime(' '.join(m.groups()),fmt).date().isoformat()
        except ValueError:pass
    return None

def _zh_news_period(text):
    m=re.search(r'(?:民國)?(\d{2,3})\s*年\s*(\d{1,2})\s*月\s*戶口統計資料分析',text)
    return month(f'{m[1]}年{m[2]}月') if m else None

def ris_news_links(raw):
    p=RISPage();p.feed(rel.decode(raw)); found={}
    for a,t in p.anchors:
        title=' '.join(' '.join(t).split());d=_news_period(title);zh=False
        if not d:d=_zh_news_period(title);zh=True
        if not d:continue
        # Accept direct links or an official JavaScript detail link containing
        # exactly one numeric news id; never execute JS.
        attrs=' '.join(a.get(k,'') for k in ('href','onclick','data-href','data-url'))
        ids=set(re.findall(r'news(?:English)?Detail/(\d{7,10})\b',attrs))
        if not ids:ids=set(re.findall(r"(?<!\d)(\d{8})(?!\d)",attrs))
        if len(ids)==1:found[d]=(RIS_ZH_DETAIL if zh else RIS_DETAIL)+next(iter(ids))
    return found

def parse_ris_news(raw,expected,raw_counts=False):
    p=RISPage();p.feed(rel.decode(raw)); text=' '.join(' '.join(p.text).split()); d=_news_period(text);zh=False
    if not d:d=_zh_news_period(text);zh=True
    if d!=expected or not month(d or ''):raise ValueError('RIS report title/period mismatch')
    # National total and explicit age brackets from the same report.
    patterns=[r'\bthe total population was\s+([\d,]+)\b',r'\bpopulation aged\s+0\s*(?:to|[-–])\s*14\s+was\s+([\d,]+)\b',r'\bpopulation aged\s+15\s*(?:to|[-–])\s*64\s+was\s+([\d,]+)\b',r'\bpopulation aged\s+(?:over\s+65|65\s*(?:and over|or over|and above|and older))\s+was\s+([\d,]+)\b']
    if zh:
        patterns=[r'(?:民國)?\d{2,3}\s*年\s*\d{1,2}\s*月\s*底人口數為\s*([\d,]+)\s*人',r'0\s*(?:至|[-～~])\s*14歲人口數為\s*([\d,]+)\s*人',r'15\s*(?:至|[-～~])\s*64歲人口數為\s*([\d,]+)\s*人',r'65歲以上人口數為\s*([\d,]+)\s*人']
    vals=[]
    for pattern in patterns:
        matches=set(re.findall(pattern,text,re.I))
        if len(matches)!=1:raise sd.StructureError('RIS national population or age group not uniquely recognized',{'format':'HTML','period':expected,'matched_fields':len(vals)})
        vals.append(int(matches.pop().replace(',','')))
    validated=_population_values(*vals)
    return tuple(vals) if raw_counts else validated

def population_news_history(download=_download):
    import time
    found={d:RIS_DETAIL+i for d,i in RIS_SEEDS.items()};found.update({d:RIS_ZH_DETAIL+i for d,i in RIS_ZH_SEEDS.items()}); errors=[]
    # The first two official pages expose ~40 releases. Bounded requests.
    for url in ('https://www.ris.gov.tw/info-liferay/app/channel/news/1?view=top',RIS_NEWS,'https://www.ris.gov.tw/info-liferay/app/channel/newsEnglish/2?view=top','https://www.ris.gov.tw/info-liferay/app/channel/newsEnglish/3?view=top','https://www.ris.gov.tw/info-liferay/app/channel/newsEnglish/4?view=top'):
        try:found.update(ris_news_links(download(url)))
        except Exception as e:errors.append(rel.error_text(e))
    out={k:[] for k in POP_IDS}; failed=[]; accepted=[]; accepted_urls={}; started=time.monotonic(); consecutive=0
    for d,u in sorted(found.items(),reverse=True)[:36]:
        if not month(d):continue
        if time.monotonic()-started>180 or consecutive>=4:
            errors.append('RIS bounded request budget reached');break
        cachekey='TW_RIS_MONTH_15j_'+d[:7].replace('-','')
        try:
            old=rel.readcache(cachekey)
            if old and old.get('url')==u and old.get('period')==d and 'raw_age_counts' in old:
                age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(old['fetched'])).total_seconds()
                if 0<=age<30*86400:counts=old['raw_age_counts']
                else:old=None
            else:old=None
            if not old:
                def load():return {'raw_age_counts':list(parse_ris_news(download(u),d,raw_counts=True)),'period':d,'url':u}
                r=rel.cached(cachekey,load,True)
                if r.get('state') not in ('live','recent_cache') or r.get('period')!=d or r.get('url')!=u:raise ValueError(r.get('error','RIS download failed'))
                counts=r['raw_age_counts'];time.sleep(.25)
            vals=_population_values(*counts)
            for k,v in zip(POP_IDS,vals):out[k].append((d,v))
            accepted.append(d);accepted_urls[d]=u;consecutive=0
        except Exception as e:
            consecutive+=1;failed.append({'period':d,'error':rel.error_text(e)})
    # Return verified real monthly rows only, even when the archive has gaps.
    return {k:rel.valid_rows(v) for k,v in out.items()},[{'format':'HTML','stage':'RIS national monthly releases','discovered_months':len(found),'parsed_months':len(accepted),'latest':max(accepted,default=''),'accepted_periods':accepted_urls,'index_errors':errors,'failed':failed[:12]}]
