"""Local-only FRED CSV bridge. Python standard library; no API key."""
import http.server, urllib.request, urllib.parse, pathlib, re, webbrowser, datetime, os, json, threading, time
import reliability as rel
import market_data as market
ROOT = pathlib.Path(__file__).resolve().parent
ALLOWED = set(re.findall(r"\['([A-Z0-9]+)','", (ROOT/'index.html').read_text(encoding='utf-8')))
ALLOWED |= market.FRED_IDS
API_KEY = os.environ.get('FRED_API_KEY', '').strip()
API_LOCK = threading.Lock()
LAST_CALL = 0.0

def vintage_rows(series, start, end):
    global LAST_CALL
    a, b = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
    if not datetime.date(1985,1,1) <= a <= b <= datetime.date.today():
        raise ValueError('Invalid period')
    observation_start = datetime.date(a.year-11,1,1).isoformat()
    out, offset = [], 0
    while True:
        params = dict(series_id=series, api_key=API_KEY, file_type='json', output_type=1,
                      realtime_start=start, realtime_end=end, observation_start=observation_start,
                      observation_end=end, limit=100000, offset=offset, sort_order='asc')
        url = 'https://api.stlouisfed.org/fred/series/observations?' + urllib.parse.urlencode(params)
        # Conservative throttle across workers; never print API URL (contains credential).
        with API_LOCK:
            time.sleep(max(0, 0.65-(time.monotonic()-LAST_CALL)))
            LAST_CALL = time.monotonic()
        with urllib.request.urlopen(url, timeout=90) as response:
            raw = response.read(40_000_001)
        if len(raw)>40_000_000: raise ValueError('API page too large')
        j=json.loads(raw); obs=j['observations']
        for r in obs:
            dt, rs, re_ = r['date'], r['realtime_start'], r['realtime_end']
            if not (rs <= re_ and rs <= end and re_ >= start and dt <= end):
                continue
            out.append([dt,r['value'],rs,re_])
        offset += len(obs)
        if offset >= int(j['count']): break
        if not obs or offset>1000000: raise ValueError('Incomplete archive')
    return out

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path in ('/', '/index.html'):
            self.reply(200, (ROOT/'index.html').read_text(encoding='utf-8').replace('<head>','<head><meta name="macro-local-service" content="1">',1).encode('utf-8'), 'text/html; charset=utf-8')
        elif p.path in ('/manifest.webmanifest','/icon-192.png','/icon-512.png','/apple-touch-icon.png'):
            name=p.path[1:]; self.reply(200,(ROOT/name).read_bytes(),'application/manifest+json' if name.endswith('webmanifest') else 'image/png')
        elif p.path == '/api/vintage-status':
            self.reply(200,json.dumps({'configured':bool(API_KEY)}).encode(),'application/json')
        elif p.path == '/api/vintage':
            q=urllib.parse.parse_qs(p.query)
            series=q.get('id',[''])[0]; start=q.get('start',[''])[0]; end=q.get('end',[''])[0]
            if not API_KEY or series not in ALLOWED or series=='USREC':
                self.reply(400,b'Archive mode not configured or invalid series'); return
            try:
                rows=vintage_rows(series,start,end)
                self.reply(200,json.dumps({'rows':rows},separators=(',',':')).encode(),'application/json')
            except Exception as e:
                # Avoid logging exception URLs that may contain API keys.
                self.reply(502,('Archive request failed: '+type(e).__name__).encode())
        elif p.path == '/api/health':
            self.reply(200,json.dumps({'version':'15.0','service':'macro-research','proxy_configured':bool({k:v for k,v in urllib.request.getproxies().items() if k in ('http','https','all')}),'archive_configured':bool(API_KEY),'cache_files':len(list(rel.CACHE.glob('*.json')))}).encode(),'application/json')
        elif p.path == '/api/series':
            q=urllib.parse.parse_qs(p.query); series=q.get('id',[''])[0]
            if series not in ALLOWED: self.reply(400,b'Invalid series'); return
            result=rel.get_fred(series,q.get('force',['0'])[0]=='1')
            self.reply(200,json.dumps(result,ensure_ascii=False).encode(),'application/json')
        elif p.path == '/api/twse':
            q=urllib.parse.parse_qs(p.query); symbol=q.get('symbol',[''])[0]; month=q.get('month',[''])[0]
            try: result=market.get_twse(symbol,month,q.get('force',['0'])[0]=='1')
            except ValueError as e: self.reply(400,str(e).encode()); return
            self.reply(200,json.dumps(result,ensure_ascii=False).encode(),'application/json')
        elif p.path == '/api/taiwan':
            q=urllib.parse.parse_qs(p.query); group=q.get('group',[''])[0]
            if group not in rel.TW_SOURCES: self.reply(400,b'Invalid source'); return
            result=rel.get_tw(group,q.get('force',['0'])[0]=='1')
            self.reply(200,json.dumps(result,ensure_ascii=False).encode(),'application/json')
        elif p.path == '/api/fred':
            series=urllib.parse.parse_qs(p.query).get('id',[''])[0]
            if series not in ALLOWED: self.reply(400,b'Invalid series'); return
            r=rel.get_fred(series)
            if not r.get('rows'): self.reply(502,r['error'].encode()); return
            self.reply(200,('observation_date,'+series+'\n'+'\n'.join(d+','+str(v) for d,v in r['rows'])).encode(),'text/csv; charset=utf-8')
        else: self.reply(404,b'Not found')
    def log_message(self,format,*args):
        pass
    def reply(self,status,body,typ='text/plain; charset=utf-8'):
        self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers()
        try: self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError): pass
if __name__=='__main__':
    with http.server.ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
        url='http://127.0.0.1:'+str(server.server_port)+'/'
        print('Macro Research V15 Dashboard:',url,'\nKeep this window open. Ctrl+C to stop.',flush=True)
        webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
