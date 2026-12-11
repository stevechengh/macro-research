"""Offline synthetic valuation + policy boundaries and published bundle replay tests."""
import copy,datetime as dt,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import taiex_valuation as tv,investment_decision as ide,decision_dashboard as dd
import publish_web as pw,verification_bundle as vb,model_identity as mi

def fixture(months=180):
    result={}
    for k,src in tv.SOURCES.items():
        rows=[]
        for i in range(months):
            y,m=divmod(2010*12+i,12);month=f'{y:04}-{m+1:02}';a=tv.end(month)+dt.timedelta(days=10)
            rows.append({'month':month,'value':12+i%19 if k=='pe' else 8000+65*i,'announced':a.isoformat()})
        result[k]={**src,'rows':rows,'state':'live','fetched':'2025-01-15T01:00:00+00:00','error':''}
    return {'schema_version':1,'sources':result}

def r(state='EXPANSION',score=1,mom='IMPROVING',risk='LOW',negative=0,usable=True):return {'state':state,'score':score,'momentum':mom,'risk_3m':risk,'negative':negative,'usable':usable}

class DecisionTests(unittest.TestCase):
    def test_fsc_csv_exact_header_and_period(self):
        p=tv.parse('公告日期,本益比,年月,其他\n115/12/10,23.5,115年11月,x\n115/01/02,20,114年,x\n2026-11-10,--,202610,x\n'.encode(),'pe')
        self.assertEqual(p['rows'],[{'month':'2026-11','value':23.5,'announced':'2026-12-10'}]);self.assertEqual(p['skipped'],2)
        i=tv.parse('年月,臺灣加權指數,公告日期\n2026/11,"26,000.25",2026-12-10\n'.encode('cp950'),'index');self.assertEqual(i['rows'][0]['value'],26000.25)
        for b in ['年月,公告日期,平均本益比\n202611,20261210,23','年月,公告日期,本益比\n202611,20261101,23','年月,公告日期,本益比\n202611,20261210,23\n202611,20261210,24']:
            with self.assertRaises(ValueError):tv.parse(b.encode(),'pe')
    def test_river_rolling_and_no_future(self):
        d=fixture();out=tv.evaluate(d,'2025-01-15');last=out['latest'];self.assertEqual(out['status'],'VALID');self.assertEqual(last['prior_count'],120);self.assertEqual(last['month'],'2024-12');self.assertAlmostEqual(last['index']/last['pe'],last['implied_earnings']);self.assertEqual(last['bands'],sorted(last['bands']))
        prior=[x['value'] for x in d['sources']['pe']['rows'][-121:-1]];self.assertEqual(last['band_pe'],[tv.quantile(prior,p) for p in (.1,.3,.5,.7,.9)])
        d['sources']['pe']['rows'].append({'month':'2025-01','value':499,'announced':'2025-02-10'});self.assertEqual(tv.evaluate(d,'2025-01-15')['latest'],last)
        self.assertIn('<svg',dd.river(out));self.assertIn('非估值河流圖',dd.river(tv.evaluate(fixture(12),'2011-01-15')));self.assertIn('<svg',dd.river(tv.evaluate(fixture(12),'2011-01-15')))
    def test_daily_quote_separate_and_local_date(self):
        d=fixture();before=tv.evaluate(d,'2025-01-15T06:00:00+00:00');raw='日期,開盤指數,最高指數,最低指數,收盤指數\n114/01/14,20000,21000,19000,"20,123.45"\n114/01/15,20000,21000,19000,"20,222.22"\n'.encode();daily=tv.parse_daily(raw,dt.date(2025,1,15));d['daily']={**tv.DAILY,**daily,'state':'live'};out=tv.evaluate(d,'2025-01-15T06:00:00+00:00');self.assertEqual(out['daily_index']['status'],'TODAY_CLOSE');self.assertEqual(out['daily_index']['latest']['close'],20222.22);self.assertEqual(out['latest'],before['latest']);self.assertEqual(out['valuation'],before['valuation']);self.assertIn('當日收盤指數',dd.daily_panel(out));self.assertIn('20,222.22',dd.daily_panel(out));self.assertEqual(tv.evaluate_daily(d,'2025-01-16')['status'],'LATEST_CLOSE');self.assertEqual(tv.evaluate_daily(d,'2025-02-01')['status'],'STALE');self.assertEqual(tv.evaluate_daily(d,'2025-01-14T16:00:00+00:00')['status'],'TODAY_CLOSE')
        for invalid in (b'wrong,header\n1,2', '日期,收盤指數\n114/01/16,22000'.encode(), '日期,收盤指數\n114/01/15,22000\n114/01/15,22001'.encode()):
            with self.assertRaises(ValueError):tv.parse_daily(invalid,dt.date(2025,1,15))
    def test_filtered_dgbas_fallback(self):
        spec=tv.DGBAS['pe'];structure={'name':spec['name'],'dimensions':{'series':[{'values':[{'id':'2','name':'本益比'}]}],'observation':[{'values':[{'id':'2024-M12'}]}]}};meta={'structure':structure,'data':{'series':{}}};data={'structure':structure,'data':{'series':{'0':{'observations':{'0':[20]}}}}}
        with patch.object(tv.rel,'download',side_effect=[ValueError('full unavailable'),json.dumps(meta).encode(),json.dumps(data).encode()]) as fetch:
            out=tv.load_dgbas(spec,'pe',dt.date(2025,1,15));self.assertEqual(out['query_mode'],'monthly_filtered');self.assertEqual(out['rows'][0]['value'],20);self.assertIn('/2.M&startTime=',fetch.call_args.args[0])
    def test_stale_missing_conflict(self):
        d=fixture();self.assertEqual(tv.evaluate(d,'2025-05-01')['valuation'],'UNKNOWN');d['sources']['index']['state']='fallback_cache';self.assertEqual(tv.evaluate(d,'2025-01-15')['status'],'UNKNOWN');d['sources']['index']['state']='live';d['sources']['index']['rows'].pop();self.assertEqual(tv.evaluate(d,'2025-01-15')['valuation'],'UNKNOWN')
        d=fixture();d['sources']['pe']['rows'].pop(-2);self.assertEqual(tv.evaluate(d,'2025-01-15')['valuation'],'UNKNOWN');d=fixture(60);self.assertEqual(tv.evaluate(d,'2015-01-15')['valuation'],'UNKNOWN')
    def test_dgbas_metadata_and_missing_months(self):
        for k,spec in tv.DGBAS.items():
            obj={'structure':{'name':spec['name'],'dimensions':{'series':[{'values':[{'name':'其他'},{'name':spec['labels'][0]}]}],'observation':[{'values':[{'id':'2024'},{'id':'2024-Q4'},{'id':'2024-M11'},{'id':'2024-M12'},{'id':'2025-M01'}]}]}},'data':{'series':{'1':{'observations':{'0':[99],'1':[99],'2':[20],'3':[],'4':[22]}}}}}
            out=tv.parse_dgbas(json.dumps(obj).encode(),k,'2025-01-15');self.assertEqual(out['rows'],[{'month':'2024-11','value':20.,'announced':None,'observed_on':'2025-01-15'}]);self.assertEqual(out['observed_months'],['2024-11','2024-12'])
            obj['structure']['name']='錯誤統計表'
            with self.assertRaises(ValueError):tv.parse_dgbas(json.dumps(obj).encode(),k,'2025-01-15')
    def test_history_recovery_and_conflict(self):
        d=fixture();d['schema_version']=2;d['history']={}
        for k,spec in tv.DGBAS.items():
            rows=d['sources'][k]['rows'];d['history'][k]={**spec,'rows':[{**r,'announced':None,'observed_on':'2025-01-15'} for r in rows],'state':'live'};d['sources'][k]['rows']=rows[-3:]
        out=tv.evaluate(d,'2025-01-15');self.assertEqual(out['status'],'VALID');self.assertEqual(out['latest']['prior_paired_count'],120);self.assertEqual(len(out['points']),180);self.assertEqual(out['crosscheck']['pe']['overlap'],3);self.assertEqual(out['points'][0]['announced'],None);self.assertEqual(out['latest']['providers']['pe'],'FSC');self.assertIn('<svg',dd.river(out))
        bad=copy.deepcopy(d);bad['history']['pe']['rows'][-1]['value']+=1;self.assertEqual(tv.evaluate(bad,'2025-01-15')['valuation'],'UNKNOWN')
        bad=copy.deepcopy(d);bad['sources']['index']['observed_months']=['2024-09','2024-10','2024-11','2024-12'];self.assertEqual(tv.evaluate(bad,'2025-01-15')['valuation'],'UNKNOWN')
        bad=copy.deepcopy(d);bad['history']['index']['rows']=bad['history']['index']['rows'][-50:];self.assertEqual(tv.evaluate(bad,'2025-01-15')['valuation'],'UNKNOWN')
    def test_preserve_verified_history_only(self):
        rows=fixture(15)['sources']['pe']['rows'];old={'rows':rows};new={'rows':rows[-3:],'observed_months':[r['month'] for r in rows[-3:]]};self.assertEqual(len(tv.preserve_history(old,new,'pe')['rows']),15)
        bad=copy.deepcopy(new);bad['rows'][-1]['value']+=1;self.assertEqual(len(tv.preserve_history(old,bad,'pe')['rows']),3)
        bad=copy.deepcopy(new);bad['rows'].pop(1);self.assertEqual(len(tv.preserve_history(old,bad,'pe')['rows']),14)
    def test_credit_inflation_boundaries(self):
        self.assertEqual(ide.credit_state({'delta':None},{'delta':.1}),'UNKNOWN');self.assertEqual(ide.credit_state({'delta':.1},{'delta':.1}),'STRESS');self.assertEqual(ide.credit_state({'delta':.3},{'delta':-.1}),'STRESS');self.assertEqual(ide.credit_state({'delta':-.2},{'delta':0}),'EASING');self.assertEqual(ide.inflation_state([{'value':3,'delta':.5}]*3),'RISING');self.assertEqual(ide.inflation_state([{'value':3,'delta':.5},{'value':2,'delta':-.6}]),'MIXED')
    def test_five_regimes_and_unknown(self):
        self.assertEqual(ide.classify(r(),r(),'LIMITED','STABLE'),'GROWTH');self.assertEqual(ide.classify(r(),r(),'LIMITED','RISING'),'OVERHEAT');self.assertEqual(ide.classify(r('CONTRACTION',-1),r('CONTRACTION',-1),'LIMITED','FALLING'),'CONTRACTION');self.assertEqual(ide.classify(r('RECOVERY',-.4),r(),'EASING','FALLING'),'RECOVERY');self.assertEqual(ide.classify(r(risk='MIXED'),r(),'LIMITED','STABLE'),'MIXED');self.assertEqual(ide.classify(r(score=.25,risk='MIXED',negative=2),r(),'LIMITED','RISING'),'MIXED');self.assertEqual(ide.classify(r(usable=False),r(),'LIMITED','STABLE'),'UNKNOWN')
    def test_allocation_matrix(self):
        n=0
        for rg in list(ide.PRESETS)+['UNKNOWN']:
            for v in ide.ADJUST:
                for c in ('UNKNOWN','LIMITED','EASING','STRESS'):
                    for s in (False,True):
                        a=ide.allocate(rg,v,c,s);n+=1
                        if rg=='UNKNOWN':self.assertIsNone(a);continue
                        self.assertEqual(a['stock']+a['bond']+a['cash'],100);self.assertTrue(all(0<=a[k]<=100 for k in ('stock','bond','cash')));self.assertLessEqual(a['stock'],40 if c=='STRESS' or s else 60 if c=='UNKNOWN' else 80)
                        if v=='UNKNOWN':self.assertEqual(a['applied_valuation_adjustment'],0)
        self.assertEqual(n,288);self.assertEqual(ide.allocate('GROWTH','HIGH','LIMITED')['stock'],65);self.assertEqual(ide.allocate('MIXED','VERY_LOW','LIMITED')['stock'],60)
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
