"""Bounded source structure diagnostics. No raw files, cookies, values of form fields,
credentials, or request query strings are published. Diagnostic strings are public headers.
"""
import re, math, datetime as dt

class StructureError(ValueError):
    def __init__(self, message, detail):
        super().__init__(message)
        self.detail=detail

def label(value, limit=100):
    s=' '.join(str(value).split())[:limit]
    # Hide long token-like strings, URLs, email addresses and control characters.
    if re.search(r'https?://|@|[A-Za-z0-9_-]{40,}',s):return '[redacted]'
    return s

def headers(rows, limit=12, cols=12):
    return [[label(c) for c in r[:cols]] for r in rows[:limit]]

# Official release dates (Census schedule checked 2026-12-11). Dates are
# conservative day-level deadlines, not a claim about the precise release time.
MTIS_SCHEDULE={'2026-09-01':'2026-11-17','2026-10-01':'2026-12-16','2026-11-01':'2027-01-15','2026-12-01':'2027-02-17','2027-01-01':'2027-03-16','2027-02-01':'2027-04-16','2027-03-01':'2027-05-14','2027-04-01':'2027-06-16','2027-05-01':'2027-07-16','2027-06-01':'2027-08-16','2027-07-01':'2027-09-16','2027-08-01':'2027-10-15','2027-09-01':'2027-11-16','2027-10-01':'2027-12-15'}
def freshness(id, last, freq, today=None):
    today=today or dt.date.today()
    limit=120 if id in ('ISRATIO','TW_COST') else {'M':90,'Q':180,'W':21,'D':14}.get(freq,90)
    result={'policy':'age_threshold_heuristic','max_age_days':limit,'expected_latest_period':None,'schedule_url':None}
    recent=bool(last and 0<=(today-last).days<=limit)
    # Only apply the dated calendar during its verified range. One calendar-day
    # grace avoids calling a series overdue before the US release time.
    if id=='ISRATIO' and dt.date(2026,11,18)<=today<=dt.date(2027,12,16):
        due=max((d for d,p in MTIS_SCHEDULE.items() if dt.date.fromisoformat(p)<today),default=None)
        result.update(policy='dated_official_schedule_with_one_day_grace',expected_latest_period=due,schedule_url='https://www.census.gov/mtis/release_schedule.html')
        recent=bool(last and last<=today and due and last.isoformat()>=due)
    # Verified DOL release of 2026-12-10 contains week ending 2026-12-05.
    # This is a dated lower bound, not an ongoing release calendar or an imputed value.
    if id=='ICSA' and today>=dt.date(2026,12,11):
        floor=dt.date(2026,12,5)
        result.update(policy='age_threshold_and_dated_release_floor',expected_latest_period=floor.isoformat(),schedule_url='https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20261767.pdf')
        recent=bool(recent and last>=floor)
    return dict(result,recent_observation=recent)

def period_audit(rows, freq, today=None, id=None):
    today=today or dt.date.today()
    dates=sorted(dt.date.fromisoformat(r[0]) for r in rows)
    first=dates[0] if dates else None;last=dates[-1] if dates else None
    step={'M':1,'Q':3}.get(freq)
    gaps=[];bad=0;expected=None
    if step:
        periods=[d.year*12+d.month-1 for d in dates]
        bad=sum(d.day!=1 or (freq=='Q' and (d.month-1)%3!=0) for d in dates)
        expected=(periods[-1]-periods[0])//step+1 if periods else 0
        known=set(periods)
        if periods:
            for i in range(periods[0],periods[-1]+1,step):
                if i not in known:gaps.append(f'{i//12:04}-{i%12+1:02}-01')
        missing=len(gaps)
    elif freq=='W':
        bad=sum(d.weekday()!=dates[0].weekday() for d in dates) if dates else 0
        expected=(last-first).days//7+1 if dates else 0
        known=set(dates)
        if dates:
            for i in range(expected):
                d=first+dt.timedelta(days=i*7)
                if d not in known:gaps.append(d.isoformat())
        missing=len(gaps)
    else:
        missing=None # Daily series have market-specific holidays; no calendar-day gap count.
    age=(today-last).days if last else None
    return {'frequency':freq,'count':len(dates),'first':first.isoformat() if first else '',
            'last':last.isoformat() if last else '', 'expected_periods':expected,
            'missing_periods':missing,'missing_examples':gaps[:24], 'misaligned_dates':bad,
            'duplicates':len(dates)-len(set(dates)), 'age_days':age,
            **freshness(id,last,freq,today),
            'coverage_only':True}


def common_coverage(available, ids, freq):
    missing=[k for k in ids if not available.get(k)]
    result={'required_series':ids,'missing_series':missing,'frequency':freq,'coverage_only':True,'not_vintage':True}
    if missing:return dict(result,state='incomplete',common_count=0,first='',last='',missing_periods=None,longest_contiguous_periods=0,latest_contiguous_periods=0,minimum_research_periods=20 if freq=='Q' else 60,research_eligible=False,current_window_eligible=False)
    def eligible_dates(rows):
        dates=set(); invalid=set()
        for r in rows:
            try:
                d=dt.date.fromisoformat(r[0]); v=float(r[1])
                if d>dt.date.today() or d.day!=1 or (freq=='Q' and d.month not in (1,4,7,10)) or not math.isfinite(v):continue
                if d.isoformat() in dates:invalid.add(d.isoformat())
                dates.add(d.isoformat())
            except (ValueError,TypeError,IndexError):continue
        return dates-invalid
    common=set.intersection(*[eligible_dates(available[k]) for k in ids])
    audit=period_audit([[d,0] for d in sorted(common)],freq)
    seq=sorted(common); runs=[]; run=0; previous=None; step=3 if freq=='Q' else 1
    for d in seq:
        date=dt.date.fromisoformat(d); p=date.year*12+date.month-1
        run=run+1 if previous is not None and p-previous==step else 1
        runs.append(run);previous=p
    minimum=20 if freq=='Q' else 60
    longest=max(runs,default=0);latest_run=runs[-1] if runs else 0
    return dict(result,state='available' if common else 'no_overlap',common_count=len(common),first=audit['first'],last=audit['last'],missing_periods=audit['missing_periods'],missing_examples=audit['missing_examples'],longest_contiguous_periods=longest,latest_contiguous_periods=latest_run,minimum_research_periods=minimum,research_eligible=longest>=minimum,current_window_eligible=latest_run>=minimum)

# Explicit, sourced exceptions. Never invent numeric replacements.
KNOWN_MISSING={
    'CPIAUCSL':('2025-10-01','https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm','BLS CPI not collected/published during appropriations lapse'),
    'CPILFESL':('2025-10-01','https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm','BLS CPI not collected/published during appropriations lapse'),
    'UNRATE':('2025-10-01','https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm','BLS CPS not collected during appropriations lapse'),
    'UEMPLT5':('2025-10-01','https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm','BLS CPS not collected during appropriations lapse'),
    'RRSFS':('2025-10-01','https://www.bls.gov/bls/bls-handling-of-missing-data.htm','Derived real retail requires missing CPI; no substitution'),
}

def quality(id, record, audit, rows=None):
    """Coverage/collection quality, NOT independent numeric or economic validation.
    Multiple flags may coexist; primary status preserves the most actionable issue."""
    state=record.get('state','failed');reason=record.get('reason_code','');count=audit.get('count',0)
    flags=[];known=[];missing=audit.get('missing_periods');missing_examples=audit.get('missing_examples',[])
    if reason=='not_approved':flags.append('NOT_APPROVED')
    elif not count or state=='failed':
        err=record.get('error','').lower(); diagnostics=record.get('source_diagnostics',[])
        # A download and parser failure can both happen across alternative sources.
        if any(x in err for x in ('http ','timeout','dns','tls','ssl','urlerror')):flags.append('FETCH_FAILED')
        if any(x in err for x in ('structureerror','parse','recognized','欄位','convert','insufficient')):flags.append('PARSE_FAILED')
        if not flags:flags.append('FETCH_FAILED')
    else:
        if state=='fallback_cache':flags.append('FALLBACK_CACHE')
        if audit.get('misaligned_dates') or audit.get('duplicates') or audit.get('range_outliers'):flags.append('INVALID_STRUCTURE')
        if not audit.get('recent_observation',False):flags.append('STALE')
        if id in KNOWN_MISSING:
            d,url,why=KNOWN_MISSING[id]
            # Only classify a missing observation within the actual coverage window.
            if audit.get('first','')<=d<=audit.get('last','') and (d in missing_examples or rows is not None and not any(r[0]==d for r in rows)):
                known.append({'period':d,'reason':why,'url':url});flags.append('SOURCE_MISSING')
        if missing and missing>len(known):flags.append('UNEXPLAINED_GAPS')
        # 60 months is the local structural-research target, not agency methodology.
        target=60 if id in ('TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO','TW_PROD_DIRECT','TW_HOURS_DIRECT') else {'M':24,'Q':12,'W':52,'D':60}.get(audit.get('frequency'),2)
        if count<target:flags.append('INSUFFICIENT_HISTORY')
        if id in ('ISRATIO','ICSA') and 'mixed vintages' in record.get('source',''):flags.append('MIXED_VINTAGES')
        if record.get('history_warning'):flags.append('HISTORY_WARNING')
        if not flags:flags.append('VALID')
    return {'status':flags[0],'flags':flags,'known_source_missing':known,'unexplained_missing_periods':max(0,missing-len(known)) if missing is not None else None,'count':count,'first':audit.get('first',''),'last':audit.get('last',''),'collection_state':state,'coverage_only':True,'numeric_validation':'not_independently_verified','freshness_policy':audit.get('policy'),'expected_latest_period':audit.get('expected_latest_period'),'max_age_days':audit.get('max_age_days'),'history_target_months':60 if id in ('TW_POP_DIRECT','TW_WORKAGE_DIRECT','TW_OLD_SHARE','TW_DEP_RATIO','TW_PROD_DIRECT','TW_HOURS_DIRECT') else None}
