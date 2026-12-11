import copy,datetime as dt,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import taiex_valuation as tv,independent_valuation as iv,valuation_river as vr
from test_investment_decision import fixture

class IndependentTests(unittest.TestCase):
    def test_direct_monthly_without_metadata(self):
        spec=tv.DGBAS['pe'];data={'structure':{'name':spec['name'],'dimensions':{'series':[{'values':[{'id':'4','name':'本益比(%)'}]}],'observation':{'values':[{'id':'2024-M12'}]}}},'data':{'series':{'0':{'observations':{'0':[20]}}}}}
        with patch.object(tv.rel,'download',side_effect=[b'{"error":"no structure"}',b'{"error":"no structure"}',json.dumps(data).encode()]) as fetch:
            out=tv.load_dgbas(spec,'pe',dt.date(2025,1,15));self.assertEqual(out['query_mode'],'direct_monthly_candidate');self.assertEqual(out['rows'][0]['value'],20);self.assertIn('/4.M&startTime=',fetch.call_args.args[0]);self.assertIn('top-level keys',out['full_table_error'])
        data['structure']['dimensions']['series'][0]['values'][0]['name']='其他'
        with patch.object(tv.rel,'download',side_effect=[b'{}',b'{}',json.dumps(data).encode()]):
            with self.assertRaises(ValueError):tv.load_dgbas(spec,'pe',dt.date(2025,1,15))
    def test_manual_seed_validated_and_not_fresh(self):
        with tempfile.TemporaryDirectory() as t,patch.object(iv,'SEED',Path(t)/'valuation_history'):
            p=Path(t)/'pe.csv';i=Path(t)/'index.csv'
            p.write_text('年月,本益比(%)\n2024-11,20\n2024-12,21\n');i.write_text('年月,臺灣加權指數(月底)\n2024-11,21000\n2024-12,22000\n')
            with self.assertRaises(ValueError):iv.install(p,i,'2025-01-15')
            self.assertEqual(iv.install(p,i,'2025-01-15',True)['paired_months'],2)
            seed=iv.read_seed('pe',dt.date(2025,1,16));self.assertEqual(seed['rows'][0]['announced'],None);self.assertEqual(seed['rows'][0]['observed_on'],'2025-01-15')
            (iv.SEED/'dgbas_pe.dat').write_bytes(b'bad')
            with self.assertRaises(ValueError):iv.read_seed('pe',dt.date(2025,1,16))
        for bad in ['年月,平均加權指數\n2024-12,21000','年月,台灣加權指數\n2024,21000','年月,台灣加權指數\n2025-02,21000']:
            with self.assertRaises(ValueError):iv.parse_export(bad.encode(),'index','2025-01-15')
    def test_t36_only_verified_older_months(self):
        rows=fixture(15)['sources']['pe']['rows'];p={'rows':rows[-3:],'observed_months':[r['month'] for r in rows[-3:]],'state':'live'};extra={'rows':rows,'state':'live'}
        r=tv.t36_supplement(p,extra);self.assertEqual(len(r['rows']),15);self.assertEqual(r['rows'][0]['source_dataset'],'103937');self.assertEqual(r['t36_diagnostics']['retained'],12)
        bad=copy.deepcopy(extra);bad['rows'][-1]['value']+=1;self.assertTrue(tv.t36_supplement(p,bad)['source_conflict']);self.assertEqual(len(tv.t36_supplement(p,bad)['rows']),3)
        self.assertEqual(tv.parse('年月,公告日期,臺灣\n2024-12,2025-01-10,20'.encode(),'pe',tv.T36['field'])['rows'][0]['value'],20)
    def test_independent_policy_goodinfo_never_called(self):
        with patch.object(tv.gi,'collect',side_effect=AssertionError('network must not run')):
            doc=tv.collect(False)
        self.assertEqual(doc['independent_policy'],'OFFICIAL_ONLY_V1');self.assertEqual(tv.evaluate(doc,'2026-12-11')['goodinfo_status']['state'],'NOT_REQUIRED')
        doc['goodinfo']['authorization_attested']=True
        with self.assertRaises(ValueError):tv.evaluate(doc,'2026-12-11')
    def test_manual_history_complete_but_unverified_latest_not_eligible(self):
        d=fixture();d['schema_version']=3;d['history']={};d['independent_policy']='OFFICIAL_ONLY_V1'
        for k,spec in tv.DGBAS.items():
            rows=d['sources'][k]['rows'];d['history'][k]={**spec,'rows':[{**r,'announced':None,'observed_on':'2025-01-15'} for r in rows],'state':'manual_seed'};d['sources'][k]['rows']=rows[-4:-1]
        v=tv.evaluate(d,'2025-01-15');self.assertEqual(len(v['points']),180);self.assertEqual(v['status'],'UNKNOWN');self.assertEqual(v['latest']['rank'] is not None,True);self.assertGreater(vr.audit(v,'2025-01-15')['monthly_fixed_spans'],100)
