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

def period_audit(rows, freq, today=None):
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
            'recent_observation':age is not None and 0<=age<={'M':90,'Q':180,'W':21,'D':14}.get(freq,90),
            'coverage_only':True}


def common_coverage(available, ids, freq):
    missing=[k for k in ids if not available.get(k)]
    result={'required_series':ids,'missing_series':missing,'frequency':freq,'coverage_only':True,'not_vintage':True}
    if missing:return dict(result,state='incomplete',common_count=0,first='',last='',missing_periods=None)
    common=set.intersection(*[{r[0] for r in available[k]} for k in ids])
    audit=period_audit([[d,0] for d in sorted(common)],freq)
    return dict(result,state='available' if common else 'no_overlap',common_count=len(common),first=audit['first'],last=audit['last'],missing_periods=audit['missing_periods'],missing_examples=audit['missing_examples'])
