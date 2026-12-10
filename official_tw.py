"""Taiwan official keyless structural series. No forecasts or synthetic gap filling."""
import csv, datetime as dt, io, re, urllib.parse, zipfile
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
import reliability as rel

POP_PAGE='https://data.gov.tw/dataset/14224'
POP_QUERY='https://statis.moi.gov.tw/micst/webMain.aspx'
POP_RESOURCE='https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/AF3E3AAB-1774-498D-9AAC-9EA4C6425A5F/resource/49EBD688-7D79-4783-B91C-D0FDF8450F34/download'
PAYROLL_PAGE='https://www.stat.gov.tw/News_Content.aspx?n=2723&s=105081'
POP_IDS=['TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO']
TABLES={'productivity':(20,'歷年製造業受僱者勞動生產力指數','TW_PROD_DIRECT'), 'hours':(5,'歷年製造業受僱員工每人每月總工時','TW_HOURS_DIRECT')}

def norm(x):return rel.norm(x).replace('～','~').replace('－','-').replace('–','-').replace('：',':')
def number(x):
    s=norm(x).replace(',',''); return float(s) if re.fullmatch(r'[+-]?\d+(?:\.\d+)?',s) else None

def month(x):
    s=norm(x).replace('民國','')
    # Never convert annual or cumulative observations into a month.
    m=re.fullmatch(r'(\d{2,4})(?:年|[./M-])(\d{1,2})(?:月)?',s,re.I) or re.fullmatch(r'(\d{3}|\d{4})(\d{2})',s)
    if not m:return None
    y,n=map(int,m.groups()); y+=1911 if y<1911 else 0
    try:d=dt.date(y,n,1)
    except ValueError:return None
    return d.isoformat() if d<dt.date.today().replace(day=1) and y>=1990 else None

def population_url():
    today=dt.date.today(); end=today.replace(day=1)-dt.timedelta(days=32)
    params={'sys':220,'kind':21,'type':1,'funid':'c0110201','cycle':41,'outmode':12,'utf':1,'compmode':0,'outkind':3,'fldlst':1111,'codspc0':'0,2,3,2,6,1,9,1,12,1,15,16,','rdm':'aufy0rpU','ym':'9001','ymt':f'{end.year-1911}{end.month:02}'}
    return POP_QUERY+'?'+urllib.parse.urlencode(params)

def population_csv(raw):
    rows=list(csv.reader(io.StringIO(rel.decode(raw)))); candidates=[]
    for i,h in enumerate(rows[:40]):
        h=[norm(x) for x in h]
        def idx(pred):
            cols=[j for j,v in enumerate(h) if pred(v)];return cols[0] if len(cols)==1 else None
        t=idx(lambda v:v in ('年月','統計年月','統計期','年月別','時間','日期','年/月','date','statistic_yyymm','year_month'))
        g=idx(lambda v:v in ('區域別','地區','地區別','區域','縣市別','區域名稱','site_id','region'))
        def age(v,a):return a in v and not any(k in v for k in ('比率','百分比','比例','%','男','女'))
        a=idx(lambda v:age(v,'0至14') or age(v,'0~14') or age(v,'0-14'))
        b=idx(lambda v:age(v,'15至64') or age(v,'15~64') or age(v,'15-64'))
        c=idx(lambda v:age(v,'65歲以上') or age(v,'65以上'))
        p=idx(lambda v:v in ('人口數','人口數_合計','人口數_統計','總人口數','總人口','人口數合計','合計','總計','people_total'))
        if None in (t,g,a,b,c):continue
        out={k:[] for k in POP_IDS}
        for r in rows[i+1:]:
            if len(r)<=max(t,g,a,b,c,p or 0) or norm(r[g]) not in ('全國','總計','全國總計','台閩地區','台閩地區總計','中華民國','全國合計'):continue
            d=month(r[t]); vals=[number(r[j]) for j in (a,b,c)]
            if not d or any(v is None or v<0 or v!=int(v) for v in vals):continue
            young,work,old=vals; total=sum(vals)
            if not 15_000_000<=total<=30_000_000 or not total*.4<=work<=total*.85:continue
            if p is not None and number(r[p])!=total:continue
            for k,v in zip(POP_IDS,(total,work,old/total*100,(young+old)/work*100)):out[k].append((d,v))
        if out[POP_IDS[0]]:candidates.append({k:rel.valid_rows(v) for k,v in out.items()})
    if len(candidates)!=1 or len(candidates[0][POP_IDS[0]])<24:raise ValueError('MOI: expected national monthly age counts, at least 24 months')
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

def latest_payroll(raw):
    found=[]
    for href,label in links(raw):
        m=re.fullmatch(r'(\d{2,3})年(\d{1,2})月薪資與生產力統計月報',norm(label))
        if m:
            y,n=map(int,m.groups())
            if 1<=n<=12 and month(f'{y}年{n}月'):found.append((y*12+n, trusted_url(PAYROLL_PAGE,href,{'www.stat.gov.tw'})))
    if not found:raise ValueError('DGBAS monthly bulletin link missing')
    return max(found)[1]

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
def ods_tables(raw):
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
                value=c.get(O+'value',text)
                cells.extend([value]*min(rep,max(0,100-len(cells))))
                if len(cells)>=100:break
            if any(str(x).strip() for x in cells):
                rep=int(row.get(T+'number-rows-repeated','1'))
                if rep!=1:raise ValueError('Repeated nonempty ODS row')
                rows.append(cells)
                if len(rows)>5000:raise ValueError('Too many ODS rows')
        yield rows

def payroll_rows(raw,group):
    no,title,key=TABLES[group]; candidates=[]
    for rows in ods_tables(raw):
        heading=''.join(norm(v) for r in rows[:16] for v in r)
        if norm(title) not in heading:continue
        # Only exact manufacturing aggregate header, never a subindustry or annual row.
        cols={j for r in rows[:20] for j,v in enumerate(r) if norm(v).lower() in ('製造業','manufacturing','製造業manufacturing','製造業總計','製造業合計','製造業total','總計','總計total','total')}
        if len(cols)!=1:continue
        j=next(iter(cols)); vals=[]; year=None
        for r in rows:
            if len(r)<=j:continue
            d=None
            for k,x in enumerate(r[:min(j,3)]):
                s=norm(x).replace('民國',''); d=month(s)
                if d:
                    year=int(d[:4]);break
                m=re.fullmatch(r'(\d{2,4})年',s) or (re.fullmatch(r'(\d{3,4})',s) if k==0 else None)
                if m:year=int(m[1]);continue
                m=re.fullmatch(r'(\d{1,2})月',s) or (re.fullmatch(r'(\d{1,2})',s) if k==1 else None)
                if m and year:d=month(f'{year}年{m[1]}月');break
            if not d:continue
            v=number(r[j]); limit=(10,500) if group=='productivity' else (20,350)
            if v is not None and limit[0]<=v<=limit[1]:vals.append((d,v))
        vals=rel.valid_rows(vals)
        if len(vals)>=24:candidates.append(vals)
    if len(candidates)!=1:raise ValueError('DGBAS ODS: manufacturing monthly aggregate not uniquely recognized')
    return {key:candidates[0]}

def get(group,force=False):
    if group=='population':
        def load():
            url=population_url(); errors=[]
            for u in (url,POP_RESOURCE):
                try:return {'series':population_csv(rel.download(u)),'source':'內政部 / 戶籍人口三段年齡組（全國；老年占比、扶養比自行計算）','url':u}
                except Exception as e:errors.append(rel.error_text(e))
            raise ValueError(' | '.join(errors))
    else:
        def load():
            page=latest_payroll(rel.download(PAYROLL_PAGE));url=table_link(rel.download(page),page,TABLES[group][0]);return {'series':payroll_rows(rel.download(url),group),'source':'主計總處 / 薪資與生產力統計月報 表'+str(TABLES[group][0]),'url':url}
    return rel.cached('TW_15e_'+group,load,force)
