import unittest,tempfile,json
from pathlib import Path
import model_consolidation as c
import prediction_archive as p
from archive_integrity import verify_run,audit_targets
import verify_research_labels as labels
class ConsolidationTests(unittest.TestCase):
    def test_regression(self):
        rows=[{'y':1,'old':1,'new':0,'baseline':0},{'y':0,'old':0,'new':None,'baseline':0}]
        r=c.regression(rows);self.assertEqual(r['status'],'REGRESSION');self.assertEqual(r['new']['coverage'],.5);self.assertEqual(r['new']['balanced_accuracy_penalized'],0)
        self.assertEqual(c.regression([])['status'],'BLOCKED')
    def test_tradeoff(self):
        rows=[{'y':1,'old':0,'new':1,'baseline':0},{'y':0,'old':0,'new':1,'baseline':0}];self.assertEqual(c.regression(rows)['status'],'TRADE_OFF')
    def test_onset_not_period_state(self):
        rows=[dict(date='2020-0%d-28'%i,actual=v,risk={'3m':{'prediction':1}},baseline=0,td01=0) for i,v in enumerate([0,1,0,0,0],1)]
        r=c.onset(rows,'TW','3m');self.assertEqual(r['candidate']['tp'],1);self.assertEqual(r['ongoing'],1);self.assertEqual(r['censored'],3)
    def test_target(self):
        pred=dict(region='US',horizon='3m',origin_date='2026-12-11',target_period='2027-03-31',prediction=None,evidence_qa='PASS');l={'generated':'2026-12-11T00:00:00Z','predictions':[pred]};self.assertEqual(audit_targets(l)['status'],'PASS');pred['target_period']='2027-02-28';self.assertEqual(audit_targets(l)['status'],'FAIL')
    def test_archive_integrity(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);site=root/'site';data=site/'data';data.mkdir(parents=True);archive=root/'archive';raw=b'{}';(data/'series.json').write_bytes(raw);m={'patch':'15.3d','generated':'2026-12-11T00:00:00Z','status':'INCOMPLETE','input_payload_sha256':{'series.json':p.digest(raw)},'archive':{}};m['consolidation']=c.build(m);q={'patch':m['patch'],'generated':m['generated'],'payload_sha256':m['input_payload_sha256'],'counts':{'FAIL':0}};h={'patch':m['patch'],'generated':m['generated']}
            for n,o in [('model_validation',m),('qa',q),('health',h),('prediction_ledger',p.ledger(m)),('model_consolidation',m['consolidation'])]:(data/(n+'.json')).write_bytes(p.encoded(o))
            p.stage(site,archive,'1-1');self.assertEqual(verify_run(archive,'1-1')['verified_blobs'],6);sha=p.digest(raw);(archive/'blobs'/sha[:2]/(sha+'.json.gz')).write_bytes(b'broken');self.assertRaises(OSError,verify_run,archive,'1-1')
    def test_labels(self):
        report={'generated':'2026-12-11T00:00:00Z','TW':{'optimization':{'refinement':{'rows':[{'date':'2020-01-31','shock':'SINGLE_DOMAIN_ALERT'}]}}}};o={'region':'TW','date':'2020-01-31','kind':'shock','label':'ALERT','source':'https://example.test','published_at':'2020-02-01T00:00:00Z'};self.assertEqual(labels.evaluate(report,[o])['groups'][0]['all_sample_accuracy'],1);self.assertRaises(ValueError,labels.evaluate,report,[o,o])
