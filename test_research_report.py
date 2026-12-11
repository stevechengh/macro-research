import unittest,tempfile,json,copy
from pathlib import Path
import research_report as rr
import publish_web as pw
import prediction_archive as pa
from archive_integrity import verify_run

class ResearchReportTest(unittest.TestCase):
    def fixture(self,root):
        rows=[['2025-10-01',100],['2026-01-01',101],['2026-04-01',102]]
        raw=json.dumps({'rows':rows}).encode();p='us/GDPC1.json';(root/'us').mkdir();(root/p).write_bytes(raw)
        sha=rr.sha(raw);g='2026-12-11T04:16:36+00:00';h={'patch':'15.4b','generated':g,'sources':{p:{'source':'BEA fixture','url':'https://example.test','fetched':g}}};q={'patch':h['patch'],'generated':g,'payload_sha256':{p:sha},'series':{'GDPC1':{'current_data_eligible':True,'last':'2026-04-01','collection_state':'live'}}}
        a=(102/101-1)*100;b=(101/100-1)*100
        e={'id':'GDPC1','mode':'qoq','comparison_periods':1,'frequency':'Q','date':'2026-04-01','value':a,'previous':b,'delta':a-b,'rule':'direction','signal':1}
        contract={'role':'regime','model':'V15.3c','state':'EXPANSION','score':1,'as_of':'2026-12-11','evidence':[e]}
        m={'patch':h['patch'],'generated':g,'input_payload_sha256':{p:sha},'consolidation':{'production_model':'K2','promotion_gate':'BLOCKED','regions':{'US':{'evidence_contract':[contract]},'TW':{}}}}
        return h,q,m
    def test_numeric_and_render(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);h,q,m=self.fixture(root);r=rr.build(h,q,m);html=rr.render(r,'WARN');qa=rr.audit(r,h,q,m,root,html);self.assertEqual(qa['status'],'WARN');self.assertEqual(qa['source_numeric_checks'],1);self.assertEqual(qa['errors'],[])
            self.assertEqual(rr.audit(r,h,q,m,root,html.replace('0.9901','9.9901'))['status'],'FAIL')
            self.assertEqual(rr.audit(r,h,q,m,root,html.replace('LOW 不代表零風險','LOW 表示零風險'))['status'],'FAIL')
            r['regions']['US']['groups'][0]['items'][0]['value']=9;self.assertEqual(rr.audit(r,h,q,m,root)['status'],'FAIL')
    def test_gate_and_hash(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);h,q,m=self.fixture(root);q['series']['GDPC1']['current_data_eligible']=False;r=rr.build(h,q,m);self.assertIn('unapproved live evidence US:regime:1',rr.audit(r,h,q,m,root)['errors']);q['series']['GDPC1']['current_data_eligible']=True;r=rr.build(h,q,m);(root/'us/GDPC1.json').write_text('{}');self.assertEqual(rr.audit(r,h,q,m,root)['status'],'FAIL')
    def test_predicate_and_raw(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);h,q,m=self.fixture(root);e=m['consolidation']['regions']['US']['evidence_contract'][0]['evidence'][0];e['signal']=-1;r=rr.build(h,q,m);self.assertIn('predicate mismatch US:regime:1',rr.audit(r,h,q,m,root)['errors']);e['signal']=1;e['value']+=1;e['delta']+=1;r=rr.build(h,q,m);self.assertIn('source numeric mismatch US:regime:1',rr.audit(r,h,q,m,root)['errors'])
    def test_missing_semantics(self):
        self.assertEqual(rr.classify('risk:3m',{'signal':0}),'NOT_TRIGGERED');self.assertEqual(rr.classify('risk:3m',{'signal':None}),'UNKNOWN');self.assertEqual(rr.classify('momentum',{'signal':0}),'NEUTRAL');self.assertEqual(rr.classify('momentum',{'signal':-1}),'NEGATIVE')
    def test_full_empty_build_and_archive(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);site=root/'site';h=pw.build(site,False);r=pa.read(site/'data/research_report_qa.json');self.assertEqual(r['status'],'BLOCKED');self.assertEqual(r['errors'],[]);self.assertTrue((site/'research_report.html').exists());self.assertEqual(h['research_report_summary']['status'],'BLOCKED');self.assertEqual(rr.sha((site/'data/research_report.json').read_bytes()),r['report_sha256']);self.assertEqual(rr.sha((site/'research_report.html').read_bytes()),r['html_sha256']);pa.stage(site,root/'archive','1-1');self.assertEqual(verify_run(root/'archive','1-1')['status'],'PASS')
    def test_full_candidate_source_replay(self):
        import subprocess,datetime as dt,math,model_consolidation as mc
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);raw={};g='2026-12-11T04:16:36+00:00';h={'patch':'15.4b','generated':g,'sources':{}};q={'patch':h['patch'],'generated':g,'payload_sha256':{},'series':{}}
            freq={**dict.fromkeys(['GDPC1','PCECC96','GPDIC1','PRFIC1','TW_GDP','TW_CONS','TW_INV'],'Q'),**dict.fromkeys(['PAYEMS','RRSFS','UNRATE','DGORDER','TW_COIN','TW_LEAD','TW_IP','TW_EXPORT','TW_PMI','TW_UNEMP','TW_SCORE'],'M'),'ICSA':'W','T10Y2Y':'D'}
            for id,f in freq.items():
                if f in ('Q','M'):
                    dates=[dt.date(2024+i//12,1+i%12,1) for i in range(35) if f=='M' or i%3==0]
                else:dates=[dt.date(2026,12,5)-dt.timedelta(days=i*(7 if f=='W' else 1)) for i in reversed(range(45))]
                raw[id]=[[d.isoformat(),100+i+math.sin(i/4)] for i,d in enumerate(dates)]
                if id in ('TW_GDP','TW_CONS','TW_INV','UNRATE','TW_UNEMP'):raw[id]=[[d.isoformat(),3+math.sin(i/4)] for i,d in enumerate(dates)]
                if id=='TW_PMI':raw[id]=[[d.isoformat(),50+math.sin(i/4)] for i,d in enumerate(dates)]
                p=('tw/' if id.startswith('TW_') else 'us/')+id+'.json';(root/p).parent.mkdir(exist_ok=True)
                b=json.dumps({'series':{id:raw[id]}} if id.startswith('TW_') else {'rows':raw[id]}).encode();(root/p).write_bytes(b);h['sources'][p]={'source':'fixture','url':'https://example.test','fetched':g,'series_ids':[id]};q['payload_sha256'][p]=rr.sha(b);q['series'][id]={'current_data_eligible':True,'last':raw[id][-1][0],'collection_state':'live'}
            m=json.loads(subprocess.run(['node','model_validation.js','index.html'],input=json.dumps({'rows':raw,'live_rows':raw,'today':'2026-12-11'}),text=True,capture_output=True,check=True).stdout);m.update(patch=h['patch'],generated=g,input_payload_sha256=q['payload_sha256']);m['consolidation']=mc.build(m)
            r=rr.build(h,q,m);qa=rr.audit(r,h,q,m,root,rr.render(r,'PASS'));self.assertEqual(qa['errors'],[]);self.assertEqual(qa['status'],'PASS');self.assertEqual(qa['source_numeric_checks'],qa['valid_evidence']);self.assertGreater(qa['valid_evidence'],40)
            # Round trip all public output files with a populated source snapshot.
            import verification_bundle as vb
            site=root/'site';data=site/'data';data.mkdir(parents=True)
            import shutil
            for folder in ('us','tw'):shutil.copytree(root/folder,data/folder)
            m.update(status='INCOMPLETE',archive={});q['counts']={'FAIL':0};rr.publish(site,h,q,m)
            for name,obj in [('health',h),('qa',q),('model_validation',m),('prediction_ledger',pa.ledger(m)),('model_consolidation',m['consolidation'])]: (data/(name+'.json')).write_bytes(pa.encoded(obj))
            bundle=vb.build(site);result=vb.verify(bundle);self.assertEqual(result['status'],'PASS',result);self.assertGreater(result['report_replay']['source_numeric_checks'],40)
            record=pa.stage(site,root/'archive','1-1');self.assertEqual(verify_run(root/'archive','1-1')['status'],'PASS');self.assertIn('report_artifacts/research_report.html',record['files'])
            from compare_research_reports import load
            self.assertEqual(load(root/'archive','1-1')[0]['generated'],g)

    def test_escape(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);h,q,m=self.fixture(root);h['sources']['us/GDPC1.json']['source']='<script>alert(1)</script>';h['sources']['us/GDPC1.json']['url']='javascript:alert(1)';r=rr.build(h,q,m);html=rr.render(r,'WARN');self.assertNotIn('<script>',html);self.assertNotIn('href="javascript:',html)
