import copy,json,tempfile,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
import model_identity as mi, release_acceptance as ra, prediction_archive as pa, verification_bundle as vb
import market_verification as mkv, official_tw as tw, independent_cycle_labels as labels
import publish_web as pw

class ReleaseTests(unittest.TestCase):
    def test_ui_identity_and_engine_change(self):
        text=Path(pw.ROOT/'index.html').read_text();a=mi.identity(text)
        self.assertEqual(a,mi.identity(text.replace('版本驗收中心 · V16.0 RC1','UI TEST')))
        self.assertNotEqual(a,mi.identity(text.replace('const TheoryEngine=','const TheoryEngine=/*changed*/',1)))
        self.assertTrue(mi.valid(a));a['components']['catalog:defs']='0'*64;self.assertFalse(mi.valid(a))
    def test_release_pending_and_finalized(self):
        with tempfile.TemporaryDirectory() as t:
            site=Path(t)/'site';pw.build(site,False);d=site/'data';r=pa.read(d/'release_acceptance.json');self.assertEqual(r['archive_status'],'PENDING_WORKFLOW');self.assertFalse(r['workflow_finalized']);self.assertEqual(r['release_gate'],'BLOCKED');self.assertEqual(vb.verify(site/vb.BUNDLE)['errors'],[])
            w={'ref':'owner/repo/.github/workflows/publish.yml@refs/heads/main','sha':'a'*40,'run_id':'10','run_attempt':'1'}
            pa.receipt(site,'10-1','NOT_ENABLED',workflow=w);r=ra.publish(site);self.assertTrue(r['workflow_finalized']);self.assertEqual(r['release_gate'],'BLOCKED');vb.build(site);self.assertEqual(vb.verify(site/vb.BUNDLE)['errors'],[])
            w['ref']='owner/repo/.github/workflows/old.yml@refs/heads/main';pa.receipt(site,'10-1','NOT_ENABLED',workflow=w);self.assertFalse(ra.publish(site)['workflow_finalized'])
    def test_market_reference_and_hash(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/'data/us/DGS10.json';p.parent.mkdir(parents=True);p.write_text(json.dumps({'rows':[['2026-01-01',3],['2026-02-01',4]]}));q={'series':{'DGS10':{'current_data_eligible':True}},'payload_sha256':{'us/DGS10.json':hashlib.sha256(p.read_bytes()).hexdigest()}}
            r=mkv.audit(root,q);self.assertEqual(r['status'],'PASS');self.assertEqual(r['numeric'],1);self.assertEqual(r['cases'][0]['actual'],1);p.write_text('{}');self.assertEqual(mkv.audit(root,q)['status'],'FAIL')
    def test_bulletin_shared_only_success_and_reset(self):
        tw.reset_payroll_list();calls=[]
        def dl(u):calls.append(u);return b'ok'
        with patch.object(tw,'payroll_links',return_value=[(1389,'url')]):
            tw._payroll_list(dl,True);tw._payroll_list(dl,True);self.assertEqual(len(calls),1);tw.reset_payroll_list();tw._payroll_list(dl,True);self.assertEqual(len(calls),2)
        tw.reset_payroll_list()
        with patch.object(tw,'payroll_links',side_effect=ValueError('bad')):
            with self.assertRaises(ValueError):tw._payroll_list(dl,True)
        self.assertIsNone(tw._PAYROLL_LIST)
    def test_label_contract(self):
        doc={'source':labels.SOURCE,'operator_verified_complete':True,'authorized_local_use':True,'first_month':'2020-01','confirmed_through':'2020-06','reviewed_on':'2021-01-01','cycles':[{'peak':'2020-02','trough':'2020-04'}]};r=labels.expand(doc);self.assertEqual([x['label'] for x in r['rows']],[0,0,1,1,0,0]);doc['operator_verified_complete']=False
        with self.assertRaises(ValueError):labels.expand(doc)
