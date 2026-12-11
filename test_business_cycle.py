import unittest,copy,datetime as dt,json,tempfile,hashlib
from pathlib import Path
import business_cycle as bc,investment_decision as ide

class CycleTests(unittest.TestCase):
    def fixture(self):
        k=2020*4;v={k+j:(-2 if j<2 else 3) for j in range(20)}
        return k,[dict(v),dict(v),dict(v),{}]
    def test_cycle_age_and_maturity(self):
        k,s=self.fixture();rows=bc.calculate('TW',s)
        self.assertEqual(rows[1]['stage'],'CONTRACTION');self.assertEqual(rows[3]['stage'],'RECOVERY')
        self.assertEqual(rows[-1]['stage'],'PROSPERITY');self.assertEqual(rows[-1]['age_quarters'],18)
        self.assertIn('GROWTH',[r['stage'] for r in rows]);self.assertEqual(rows[-1]['anchor'],'2020Q2')
    def test_no_future_leak(self):
        k,s=self.fixture();a=bc.calculate('TW',s);truncated=[{q:v for q,v in d.items() if q<=k+10} for d in s];self.assertEqual(a[:11],bc.calculate('TW',truncated))
    def test_one_bad_quarter_pending(self):
        k,s=self.fixture();s[0][k+18]=-1;rows=bc.calculate('TW',s);self.assertEqual(rows[-2]['stage'],'PROSPERITY');self.assertTrue(rows[-2]['pending']);self.assertEqual(rows[-1]['stage'],'PROSPERITY')
    def test_two_bad_quarters_confirm(self):
        k,s=self.fixture();s[0][k+18]=s[0][k+19]=-1;rows=bc.calculate('TW',s);self.assertEqual(rows[-1]['stage'],'CONTRACTION');self.assertIsNone(rows[-1]['age_quarters'])
    def test_missing_quarter_resets_anchor(self):
        k,s=self.fixture();del s[0][k+12];rows=bc.calculate('TW',s);self.assertEqual(rows[12]['stage'],'UNKNOWN');self.assertEqual(rows[-1]['stage'],'UNKNOWN');self.assertIsNone(rows[-1]['anchor'])
    def test_no_anchor_no_maturity(self):
        k,s=self.fixture();s=[{q:3 for q in d} for d in s];self.assertEqual(bc.calculate('TW',s)[-1]['stage'],'UNKNOWN')
    def test_us_yoy_not_level(self):
        k=2000*4;s={k+j:100+j for j in range(16)};r=bc.calculate('US',[s,s,s,{}]);self.assertAlmostEqual(r[4]['values'][0],4);self.assertEqual(r[3]['stage'],'UNKNOWN')
    def test_data_qualification_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);q={'series':{},'payload_sha256':{}}
            for j,(id,path) in enumerate(bc.SOURCES['TW']):
                if j==3:continue
                f=p/path;f.parent.mkdir(exist_ok=True);obj=json.loads(f.read_text()) if f.exists() else {'series':{}};obj['series'][id]=[['2025-01-01',2],['2025-04-01',3]];f.write_text(json.dumps(obj));q['payload_sha256'][path]=hashlib.sha256(f.read_bytes()).hexdigest();q['series'][id]={'last':'2025-04-01','historical_data_eligible':True,'current_data_eligible':True}
            x=bc.build(p,q,{},'2026-01-01T00:00:00+00:00','TW');self.assertEqual(x['current']['stage'],'UNKNOWN');self.assertIn('過期',x['current']['reason']);(p/'tw/gdp.json').write_text('{}')
            with self.assertRaises(ValueError):bc.build(p,q,{},'2026-01-01T00:00:00+00:00','TW')
    def test_allocation_overlay_never_raises(self):
        def x(stage,pending=False):return {'cycle':{'current':{'stage':stage,'pending':pending}}}
        for base in ide.PRESETS:
            for u in bc.LABELS:
                for t in bc.LABELS:
                    r=ide.integrate_cycle(base,x(u),x(t),'LIMITED','STABLE');self.assertLessEqual(ide.PRESETS[r][0],ide.PRESETS[base][0])
        self.assertEqual(ide.integrate_cycle('GROWTH',x('PROSPERITY'),x('GROWTH'),'LIMITED','STABLE'),'PROSPERITY')
        self.assertEqual(ide.integrate_cycle('GROWTH',x('PROSPERITY',True),x('GROWTH'),'LIMITED','STABLE'),'MIXED')
        self.assertEqual(ide.integrate_cycle('MIXED',x('PROSPERITY'),x('PROSPERITY'),'LIMITED','RISING'),'MIXED')
    def test_proxy_comparison_unknown(self):
        rows=[{'end':'2020-03-31','stage':'UNKNOWN'},{'end':'2020-06-30','stage':'CONTRACTION'}];m={'TW':{'diagnostic_rows':[{'target_period':'2020-03-31','actual':0},{'target_period':'2020-06-30','actual':1}]}};r=bc.compare('TW',rows,m);self.assertEqual((r['n'],r['tp'],r['unknown'],r['agreement_all']),(2,1,1,.5))
