"""Keyless official market inputs. No proprietary quotes or synthetic substitutions."""
import datetime as dt, re, math
from html.parser import HTMLParser
import reliability as rel
URLS={'oil':'https://www.eia.gov/dnav/pet/hist/RWTCD.htm','credit':'https://www.federalreserve.gov/releases/chargeoff/delallsa.htm'}
GROUPS={'oil':('DCOILWTICO',),'credit':('DRBLACBS','DRCLACBS')}
class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.tables=[];self.words=[]
    def handle_starttag(self,tag,attrs):
        if tag=='table':self.stack.append([[],None,None])
        elif self.stack:
            s=self.stack[-1]
            if tag=='tr':s[1]=[]
            elif tag in ('td','th') and s[1] is not None:s[2]=[]
    def handle_data(self,text):
        self.words.append(text)
        if self.stack and self.stack[-1][2] is not None:self.stack[-1][2].append(text)
    def handle_endtag(self,tag):
        if not self.stack:return
        s=self.stack[-1]
        if tag in ('td','th') and s[2] is not None and s[1] is not None:s[1].append(' '.join(' '.join(s[2]).split()));s[2]=None
        elif tag=='tr' and s[1] is not None:s[0].append(s[1]);s[1]=None
        elif tag=='table':self.tables.append(self.stack.pop()[0])
def _html(raw):
    p=Tables();p.feed(raw.decode('utf-8-sig',errors='replace') if isinstance(raw,bytes) else raw);return p

def _number(s):
    if s.strip().casefold() in ('','-','--','na','n/a','n.a.','n.a','w','not available','—','–'):return None
    v=float(s.replace(',',''));return v if math.isfinite(v) else None

def parse_oil(raw, minimum=260):
    p=_html(raw); text=' '.join(' '.join(p.words).split())
    if not re.search(r'Cushing,?\s+OK\s+WTI Spot Price FOB',text,re.I) or not re.search(r'Dollars per Barrel',text,re.I):raise ValueError('EIA title / units mismatch')
    candidates=[]
    for table in p.tables:
        if not any(all(re.search(r'\b'+day+r'\b', ' '.join(r),re.I) for day in ('Mon','Tue','Wed','Thu','Fri')) for r in table):
            # EIA uses Mon/Tue/Wed/Thu/Fri or full weekday names.
            if not any(all(day in ' '.join(r).lower() for day in ('mon','tue','wed','thu','fri')) for r in table):continue
        rows=[]
        for r in table:
            if len(r)!=6:continue
            m=re.fullmatch(r'(\d{4})\s+([A-Za-z]{3})\s*-\s*(\d{1,2})\s+to\s+([A-Za-z]{3})\s*-\s*(\d{1,2})',r[0])
            if not m:continue
            y,mo,d,em,ed=m.groups(); start=dt.datetime.strptime(f'{y} {mo} {d}','%Y %b %d').date();end=start+dt.timedelta(days=4)
            if start.weekday()!=0 or end.strftime('%b').lower()!=em.lower() or end.day!=int(ed):raise ValueError('EIA week date mismatch')
            for i,s in enumerate(r[1:]):
                v=_number(s)
                if v is None:continue
                if not -100<=v<=500:raise ValueError('EIA oil value outside sanity bounds')
                day=start+dt.timedelta(days=i)
                if day>dt.date.today():raise ValueError('EIA future observation')
                rows.append((day.isoformat(),v))
        if len(rows)>=minimum:candidates.append(rel.valid_rows(rows))
    if len(candidates)!=1 or len(candidates[0])<minimum:raise ValueError('EIA daily table missing or ambiguous')
    return {'DCOILWTICO':candidates[0]}

def parse_credit(raw,minimum=40):
    p=_html(raw); text=' '.join(' '.join(p.words).split())
    if not re.search(r'Delinquency Rates\s+All Banks,\s*SA\b',text,re.I):raise ValueError('Fed delinquency table not all banks SA')
    candidates=[]
    for table in p.tables:
        headers=' '.join(' '.join(r) for r in table[:12]).lower()
        if not all(x in headers for x in ('real estate loans','consumer loans','credit cards','c&i loans','agricultural loans','total loans and leases')):continue
        series={k:[] for k in GROUPS['credit']}
        for r in table:
            if not r or not re.fullmatch(r'\d{4}:[1-4]',r[0]):continue
            if len(r)!=12:raise ValueError('Fed delinquency table column count changed')
            y,q=map(int,r[0].split(':')); day=dt.date(y,(q-1)*3+1,1).isoformat()
            for k,i in [('DRBLACBS',9),('DRCLACBS',5)]:
                v=_number(r[i]);
                if v is None:continue
                if not 0<=v<=100:raise ValueError('Fed delinquency rate outside bounds')
                series[k].append((day,v))
        if all(len(v)>=minimum for v in series.values()):candidates.append({k:rel.valid_rows(v) for k,v in series.items()})
    if len(candidates)!=1 or any(len(v)<minimum for v in candidates[0].values()):raise ValueError('Fed delinquency table missing or ambiguous')
    return candidates[0]

def get_market(group):
    url=URLS[group]; parser={'oil':parse_oil,'credit':parse_credit}[group]
    source={'oil':'EIA / Cushing WTI Spot Price FOB, USD/barrel','credit':'Federal Reserve Board / Delinquency Rates, All Banks, SA'}[group]
    return rel.cached('US_DIRECT_MARKET_'+group,lambda:{'series':parser(rel.download(url)),'source':source,'url':url},True)
