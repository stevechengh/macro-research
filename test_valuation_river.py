import copy, datetime as dt,json,unittest,zipfile
from unittest.mock import patch
import valuation_river as vr,valuation_history as vh,taiex_valuation as tv
from test_investment_decision import fixture

class RiverTests(unittest.TestCase):
    def test_short_history_fixed_and_percentile_separate(self):
        v=tv.evaluate(fixture(3),'2010-04-15');d=vr.build(v,'2010-04-15');self.assertEqual(v['status'],'UNKNOWN');self.assertEqual(len(d['monthly']),3);self.assertTrue(all(r['earnings'] and r['band_pe'] is None for r in d['monthly']));self.assertAlmostEqual(d['monthly'][0]['earnings']*18,8000/12*18);self.assertIn('river-freq',vr.render(v,'2010-04-15'))
    def test_daily_no_future_or_stale(self):
        doc=fixture(3);doc['daily']={**tv.DAILY,'state':'live','rows':[{'date':d,'close':20000} for d in ('2010-03-09','2010-03-10','2010-03-11','2010-04-11','2010-07-01')]};v=tv.evaluate(doc,'2010-07-01');d=vr.build(v,'2010-07-01');self.assertEqual([x['basis'] for x in d['daily']],['2010-01','2010-01','2010-02','2010-03',None]);self.assertIsNone(d['current_estimate']);self.assertAlmostEqual(d['daily'][2]['pe'],20000/(8065/13));self.assertEqual(len(vr.aggregate(d['daily'],'WEEK')),3)
    def test_current_estimate_without_percentile_and_not_used_in_policy(self):
        doc=fixture(3);doc['daily']={**tv.DAILY,'state':'live','rows':[{'date':'2010-04-12','close':21000}]};v=tv.evaluate(doc,'2010-04-12');self.assertEqual(v['valuation'],'UNKNOWN');self.assertIsNotNone(vr.build(v,'2010-04-12')['current_estimate']);doc['sources']['pe']['state']='fallback_cache';self.assertIsNone(vr.build(tv.evaluate(doc,'2010-04-12'),'2010-04-12')['current_estimate'])
    def test_aggregation_uses_last_observed(self):
        rows=vr.build(tv.evaluate(fixture(180),'2025-01-15'),'2025-01-15')['monthly'];self.assertEqual(len(vr.aggregate(rows,'QUAR')),60);self.assertEqual(len(vr.aggregate(rows,'YEAR')),15);self.assertEqual(vr.aggregate(rows,'YEAR')[-1],rows[-1]);self.assertTrue(rows[-1]['band_pe'])
    def test_daily_retention_and_conflict(self):
        old={'rows':[{'date':'2026-11-30','close':100},{'date':'2026-12-01','close':101}]};new={'rows':[{'date':'2026-12-01','close':101},{'date':'2026-12-02','close':102}]};self.assertEqual(vh.preserve_daily(old,new)['retained_days'],1);bad=copy.deepcopy(new);bad['rows'][0]['close']=999;self.assertRaises(ValueError,vh.preserve_daily,old,bad)
    def test_fsc_pagination_contract(self):
        spec=tv.SOURCES['pe'];schema=[{'name':k} for k in ('年月','公告日期','本益比')];rows=[{'年月':'2026-03','公告日期':'2026-04-22','本益比':20},{'年月':'2026-04','公告日期':'2026-05-22','本益比':21}];pages=[{'schema':schema,'data':[r],'total':2,'page':i+1,'limit':1} for i,r in enumerate(rows)]
        with patch.object(vh.rel,'download',side_effect=[json.dumps(x).encode() for x in pages]):self.assertEqual(len(vh.fsc_pages(spec,'pe',tv.parse,tv.norm)['rows']),2)
        pages[1]['data']=pages[0]['data']
        with patch.object(vh.rel,'download',side_effect=[json.dumps(x).encode() for x in pages]):self.assertRaises(ValueError,vh.fsc_pages,spec,'pe',tv.parse,tv.norm)
    def test_invalid_source_conflict(self):
        doc=fixture(180);doc['sources']['pe']['source_conflict']=True;v=tv.evaluate(doc,'2025-01-15');self.assertEqual(v['status'],'UNKNOWN');self.assertTrue(vr.build(v,'2025-01-15')['source_conflict'])
