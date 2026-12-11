import datetime as dt,json,tempfile,unittest
from pathlib import Path
import taiex_daily as td,investment_decision as ide,decision_dashboard as dd,publish_web as pw,verification_bundle as vb
class DecisionTests(unittest.TestCase):
    def test_policy_boundaries(self):
        for rg in list(ide.PRESETS)+['UNKNOWN']:
            for credit in ('UNKNOWN','LIMITED','EASING','STRESS'):
                for shock in (False,True):
                    a=ide.allocate(rg,credit,shock)
                    if rg=='UNKNOWN':self.assertIsNone(a);continue
                    self.assertEqual(sum(a[k] for k in ('stock','bond','cash')),100)
                    self.assertLessEqual(a['stock'],40 if credit=='STRESS' or shock else 60 if credit=='UNKNOWN' else 80)
                    self.assertNotIn('applied_valuation_adjustment',a)
        self.assertEqual(ide.allocate('GROWTH','LIMITED')['stock'],75)
        self.assertEqual(ide.allocate('MIXED','LIMITED')['stock'],60)
    def test_daily_only(self):
        raw='日期,收盤指數\n114/01/14,"20,123.45"\n114/01/15,"20,222.22"\n'.encode()
        data=td.parse_daily(raw,dt.date(2025,1,15));doc={'daily':{**td.DAILY,**data,'state':'live'}}
        out=td.evaluate_daily(doc,'2025-01-15T06:00:00+00:00');self.assertEqual(out['status'],'TODAY_CLOSE');self.assertEqual(out['latest']['close'],20222.22)
        self.assertIn('20,222.22',dd.daily_panel({'daily_index':out}));self.assertEqual(td.evaluate_daily(doc,'2025-02-01')['status'],'STALE')
        self.assertEqual(set(td.collect(False)),{'schema_version','daily'})
    def test_raw_hash_and_no_gap_interpolation(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);p=d/'us/CPIAUCSL.json';p.parent.mkdir();p.write_text(json.dumps({'state':'live','rows':[['2024-01-01',100],['2025-01-01',105],['2025-04-01',108]]}));q={'series':{'CPIAUCSL':{'current_data_eligible':True,'last':'2025-04-01'}},'payload_sha256':{'us/CPIAUCSL.json':ide.sha(p.read_bytes())}}
            m=ide.metric(d,q,'CPIAUCSL','us/CPIAUCSL.json','yoy',3);self.assertIsNone(m['value']);self.assertAlmostEqual(m['previous'],5);self.assertIsNone(m['delta']);p.write_text('{}')
            with self.assertRaises(ValueError):ide.metric(d,q,'CPIAUCSL','us/CPIAUCSL.json','yoy',3)
    def test_empty_build_bundle_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            site=Path(t)/'site';pw.build(site,False);res=vb.verify(site/vb.BUNDLE);self.assertFalse(res['errors'],res);self.assertEqual(res['investment_decision_qa']['status'],'BLOCKED')
            d=ide.read(site/'data/investment_decision.json');self.assertIsNone(d['allocation']);self.assertEqual(ide.sha((site/'research.html').read_bytes()),ide.read(site/'data/model_validation.json')['model_sha256']);self.assertIn('資產配置決策中心',(site/'index.html').read_text());self.assertNotIn('個人風險設定',(site/'index.html').read_text())
            d['action']='tampered';(site/'data/investment_decision.json').write_bytes(ide.encode(d));vb.build(site);self.assertEqual(vb.verify(site/vb.BUNDLE)['status'],'FAIL')

if __name__=='__main__':unittest.main()
