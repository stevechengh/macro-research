"""Official DOL dated PDF tail. No fabricated values or unmarked revisions."""
import datetime as dt,re,subprocess
LATEST='https://www.dol.gov/ui/data.pdf'
BRIDGE='https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20261732.pdf'
DEC03='https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20261749.pdf'
DEC10='https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20261767.pdf'
MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
NUMBER=r'[+-]?[\d,]+'
def parse(text,today):
    # Require the release date, regular state programs table, 3 weekly columns and SA row.
    m=re.search(r'\(Eastern\)\s+\w+,\s+('+MONTH+r'\s+\d{1,2},\s+\d{4})',text,re.I)
    if not m:raise ValueError('DOL PDF release date missing')
    release=dt.datetime.strptime(m[1].title(),'%B %d, %Y').date()
    if release>today:raise ValueError('DOL future release')
    t=re.search(r'UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS\s+WEEK ENDING\s+('+MONTH+r'\s+\d{1,2})\s+('+MONTH+r'\s+\d{1,2})\s+Change\s+('+MONTH+r'\s+\d{1,2})\s+Prior Year[^\n]*\n\s*Initial Claims \(SA\)\s+('+NUMBER+r')\s+('+NUMBER+r')\s+('+NUMBER+r')\s+('+NUMBER+r')\s+('+NUMBER+r')',text,re.I)
    if not t:raise ValueError('DOL PDF regular state SA table missing')
    days=[]
    for x in t.group(1,2,3):
        d=dt.datetime.strptime(x.title()+f' {release.year}','%B %d %Y').date()
        if d>release:d=dt.datetime.strptime(x.title()+f' {release.year-1}','%B %d %Y').date()
        days.append(d)
    if not 1<=(release-days[0]).days<=10 or any(x.weekday()!=5 for x in days) or any((a-b).days!=7 for a,b in zip(days,days[1:])):raise ValueError('DOL PDF week dates invalid')
    a,b,change,c,prior=map(lambda v:int(v.replace(',','')),t.group(4,5,6,7,8))
    if a-b!=change or not all(1000<=v<=20_000_000 for v in (a,b,c,prior)):raise ValueError('DOL PDF numeric identity failed')
    lead=re.search(r'In the week ending\s+('+MONTH+r'\s+\d{1,2}),\s+the advance figure for seasonally adjusted\s+initial claims\s+was\s+([\d,]+)',text,re.I)
    if not lead or lead[1].lower()!=t[1].lower() or int(lead[2].replace(',',''))!=a:raise ValueError('DOL PDF headline/table mismatch')
    return release.isoformat(),[[d.isoformat(),v] for d,v in zip(days,[a,b,c])]
def pdf_text(raw):
    if not raw.startswith(b'%PDF-'):raise ValueError('DOL not PDF')
    p=subprocess.run(['pdftotext','-layout','-f','1','-l','5','-','-'],input=raw,capture_output=True,timeout=20,check=True)
    return p.stdout.decode('utf-8')
def extend(history,download,today):
    old=dict(history);latest=history[-1][0];current=dict(old);sources={};attempts=[];reports=[]
    for url in (BRIDGE,DEC10,DEC03,LATEST):
        try:
            text=pdf_text(download(url));release,rows=parse(text,today)
            # Documented prior-week revision may resolve a historical overlap; require a
            # separate unchanged historical overlap and the explicit old/new values.
            headline=re.search(r"In the week ending.*?The 4-week moving average",text,re.I|re.S)
            revision=re.search(r"previous week's level was revised (?:up|down) by [\d,]+ from ([\d,]+) to ([\d,]+)",headline[0],re.I) if headline else None
            documented=tuple(int(x.replace(',','')) for x in revision.groups()) if revision else None
            reports.append((release,url,rows,documented))
            attempts.append({'url':url,'release':release,'last':rows[0][0]})
        except Exception as e:attempts.append({'url':url,'error':type(e).__name__+': '+str(e)[:100]})
    # The oldest report must overlap the unchanged historical series. Subsequent reports
    # may revise previously appended weeks. Original HTML history may change only for an explicit prior-week revision corroborated by another matching week.
    for release,url,rows,documented in sorted(reports,key=lambda x:(x[0],x[1]==LATEST)):
        if rows[0][0]<=latest or rows[0][0]<max(current):continue
        overlap=[(d,v) for d,v in rows if d in current]; original=[(d,v) for d,v in overlap if d in old]
        mismatches=[(d,v) for d,v in original if current[d]!=v]
        allowed_revision=bool(len(mismatches)==1 and any(old[d]==v for d,v in original) and mismatches[0][0]==rows[1][0] and documented==(old[mismatches[0][0]],mismatches[0][1]))
        if not overlap or (mismatches and not allowed_revision):attempts.append({'url':url,'state':'rejected','reason':'no overlap or historical revision mismatch'});continue
        revisions={d:v for d,v in mismatches} if allowed_revision else {}
        proposed=current|revisions|{d:v for d,v in rows if d>latest};tail=sorted(d for d in proposed if d>=latest)
        if any((dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days!=7 for a,b in zip(tail,tail[1:])):attempts.append({'url':url,'state':'rejected','reason':'noncontiguous tail'});continue
        current=proposed;sources.update({d:{'url':url,'release':release,'vintage':'advance_or_revised_release'} for d,v in rows if d>latest});sources.update({d:{'url':url,'release':release,'vintage':'explicit_official_revision','previous_html_value':old[d]} for d in revisions});attempts.append({'url':url,'state':'merged','revised_historical_dates':list(revisions)})
    return sorted([list(x) for x in current.items()]),sources,attempts
