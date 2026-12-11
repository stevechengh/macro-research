import unittest,tempfile,pathlib,json,gzip
import prediction_archive as p
class ArchiveTest(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(p.target('2026-12-11','US','3m'),'2027-03-31')
        self.assertEqual(p.target('2026-10-11','US','6m'),'2027-06-30')
        self.assertEqual(p.target('2026-12-11','TW','1m'),'2027-01-31')
    def test_archive(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);site=root/'site';data=site/'data';data.mkdir(parents=True);a=root/'archive';b=b'{"rows":[]}';(data/'series.json').write_bytes(b);m={'generated':'2026-12-11T00:00:00Z','patch':'15.3c','status':'INCOMPLETE','input_payload_sha256':{'series.json':p.digest(b)},'archive':{}};q={'generated':m['generated'],'patch':m['patch'],'payload_sha256':m['input_payload_sha256'],'counts':{'FAIL':0}};h={'generated':m['generated'],'patch':m['patch']}
            for n,o in [('model_validation',m),('qa',q),('health',h)]: (data/(n+'.json')).write_bytes(p.encoded(o))
            r=p.stage(site,a,'123-1');self.assertEqual(r['files']['series.json'],p.digest(b));self.assertEqual(p.stage(site,a,'123-1'),r);self.assertEqual(gzip.decompress((a/'blobs'/p.digest(b)[:2]/(p.digest(b)+'.json.gz')).read_bytes()),b)
            (data/'series.json').write_bytes(b'{}')
            with self.assertRaises(ValueError):p.stage(site,a,'123-2')
            p.receipt(site,'123-1','VERIFIED_REMOTE_COMMIT','a'*40);self.assertEqual(p.read(data/'health.json')['archive_receipt']['commit'],'a'*40)
    def test_outcome_verifier(self):
        import verify_prediction_ledger as v
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);(root/'runs').mkdir();pred={'region':'TW','horizon':'1m','origin_date':'2026-12-11','target_period':'2027-01-31','prediction':None,'baseline':0,'td01':1,'evidence_qa':'PASS'}
            l={'policy':'V15.3c-frozen-01','generated':'2026-12-11T00:00:00Z','refinement_sha256':'a','model_sha256':'b','predictions':[pred]}
            (root/'runs/1.json').write_bytes(p.encoded({'run':'1','ledger':l}));l={**l,'generated':'2026-12-11T04:00:00Z','predictions':[{**pred,'prediction':1}]};(root/'runs/2.json').write_bytes(p.encoded({'run':'2','ledger':l}));o=[{'region':'TW','target_period':'2027-01-31','y':1,'published_at':'2027-02-10T00:00:00Z','source':'https://example.test/official'}]
            early=v.evaluate(root,o,'2027-02-01T00:00:00Z');self.assertEqual(early['pending'],1);r=v.evaluate(root,o,'2027-03-01T00:00:00Z');self.assertEqual(r['groups'][0]['candidate']['coverage'],0);self.assertEqual(r['groups'][0]['td01']['recall'],1);self.assertEqual(r['promotion_gate'],'BLOCKED')
