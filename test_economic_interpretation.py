import copy,csv,io,json,tempfile,unittest
from pathlib import Path
import test_research_report as fixtures
import research_report as rr
import economic_interpretation as ei
import report_exports as ex
import compare_research_reports as cr
import prediction_archive as pa
from archive_integrity import verify_run
import publish_web as pw

class InterpretationTest(unittest.TestCase):
    def fixture(self,root):return fixtures.ResearchReportTest().fixture(root)
    def complete(self):
        # Small structural fixture; not independently sourced economics.
        def item(region,role,id,value,delta,signal,mode='月增率',date='2026-10-01',frequency='M'):
            return dict(key=f'{region}:{role}:{id}',id=id,name=id,value=value,delta=delta,previous=value-delta,signal=signal,classification=rr.classify(role,{'signal':signal}),date=date,mode=mode,unit='%',delta_unit='百分點',frequency=frequency,rule='direction',comparison_periods=1,source={'current_eligible':True})
        us=[item('US','regime','GDPC1',1,.2,1,'季增率（未年化）','2026-07-01','Q'),item('US','regime','PCECC96',1,.1,1),item('US','regime','RRSFS',-.1,-.2,-1),item('US','regime','PAYEMS',-.1,-.2,-1)]
        tw=[item('TW','regime','TW_GDP',5,1,1,'官方年增率','2026-07-01','Q'),item('TW','regime','TW_CONS',5,-1,1),item('TW','regime','TW_EXPORT',5,1,1),item('TW','regime','TW_IP',5,1,1)]
        tm=[item('TW','momentum','TW_CONS',5,-1,-1),item('TW','momentum','TW_EXPORT',5,1,1),item('TW','momentum','TW_IP',5,1,1)]
        usrisk=[item('US','risk:3m','PRFIC1',-1,-2,1)]
        twrisk=[item('TW','risk:3m','TW_PMI',58,-4,0,'指數水準')]
        def group(role,items,state='EXPANSION',model='V15.3c'):return {'role':role,'items':items,'model':model,'state':state}
        r={'generated':'2026-12-11T00:00:00+00:00','patch':'15.4b','model_hashes':{'model_sha256':'a'},'regions':{'US':{'groups':[group('regime',us),group('risk:3m',usrisk,'MIXED'),group('risk:6m',[],'LOW','V15.3b')]},'TW':{'groups':[group('regime',tw),group('momentum',tm),group('risk:3m',twrisk,'LOW')]}}}
        r['interpretation']=ei.build(r);return r
    def test_nonexclusive_scenarios_and_causality(self):
        r=self.complete();us=r['interpretation']['regions']['US'];self.assertEqual([a['status'] for a in us['scenarios']],['CONDITIONS_MET','NOT_MET','CONDITIONS_MET']);self.assertTrue(all(h['causal_status']=='NOT_TESTED' for h in us['hypotheses']));self.assertEqual(ei.audit(r)['errors'],[])
    def test_missing_and_not_triggered(self):
        r=self.complete();e=r['regions']['US']['groups'][0]['items'][0];e['source']['current_eligible']=False;r['interpretation']=ei.build(r);self.assertEqual(r['interpretation']['regions']['US']['hypotheses'][0]['status'],'INSUFFICIENT_EVIDENCE');self.assertEqual(r['interpretation']['linkage'][0]['status'],'INSUFFICIENT_EVIDENCE');self.assertEqual(r['interpretation']['regions']['US']['scenarios'][0]['conditions'][0]['value'],None)
    def test_direction_and_momentum_distinct(self):
        r=self.complete();self.assertEqual(r['interpretation']['regions']['TW']['divergences'][0]['kind'],'DIRECTION_MOMENTUM');self.assertEqual(r['interpretation']['regions']['US']['divergences'][0]['kind'],'HORIZON_DIVERGENCE');self.assertEqual(ei.audit(r)['errors'],[])
    def test_linkage_different_periods(self):
        r=self.complete();a,b,c=r['interpretation']['linkage'];self.assertEqual(a['period_alignment'],'SAME_REFERENCE_PERIOD');self.assertEqual(b['period_alignment'],'SAME_REFERENCE_PERIOD');r['regions']['TW']['groups'][0]['items'][2]['date']='2026-09-01';r['interpretation']=ei.build(r);self.assertEqual(r['interpretation']['linkage'][1]['period_alignment'],'DIFFERENT_PERIOD_OR_FREQUENCY');self.assertEqual(r['interpretation']['linkage'][1]['causal_status'],'NOT_TESTED')
    def test_tamper_and_contradiction(self):
        r=self.complete();r['interpretation']['regions']['US']['hypotheses'][0]['conditions'][0]['value']=999;self.assertTrue(ei.audit(r)['errors']);r=self.complete();r['regions']['TW']['groups'][1]['items'][0]['value']=999;r['interpretation']=ei.build(r);self.assertTrue(any('same-measure value contradiction' in e for e in ei.audit(r)['errors']))
    def test_full_audit_render_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            h,q,m=self.fixture(Path(t));r=rr.build(h,q,m);html=rr.render(r,'WARN');self.assertIn('美台經濟關聯',html);self.assertIn('情境分析',html);self.assertEqual(rr.audit(r,h,q,m,Path(t),html)['errors'],[]);self.assertEqual(rr.audit(r,h,q,m,Path(t),html.replace('因果假設均未獨立驗證','因果假設均已證明'))['status'],'FAIL');self.assertIn('證據 US:regime:1',html);self.assertIn('id="ev-US:regime:1"',html)
    def test_exports(self):
        with tempfile.TemporaryDirectory() as t:
            h,q,m=self.fixture(Path(t));r=rr.build(h,q,m);html=rr.render(r,'WARN');d=ex.exports(r,'WARN',html);md=d['research_report.md'].decode();self.assertIn('經濟解釋',md);self.assertIn('不是預測',md);self.assertIn('BLOCKED',md);rows=list(csv.DictReader(io.StringIO(d['research_evidence.csv'].decode('utf-8-sig'))));self.assertEqual(len(rows),1);self.assertEqual(rows[0]['evidence_ref'],'US:regime:1');self.assertEqual(float(rows[0]['value']),r['regions']['US']['groups'][0]['items'][0]['value']);self.assertEqual(ex.safe_cell('=cmd'),"'=cmd");self.assertEqual(ex.safe_cell(-1),-1)
            d=ex.exports(r,'FAIL',rr.render(r,'FAIL'));self.assertNotIn('GDP',d['research_report.md'].decode());self.assertEqual(len(list(csv.DictReader(io.StringIO(d['research_evidence.csv'].decode('utf-8-sig'))))),0)
    def test_history_comparison(self):
        a=self.complete();b=copy.deepcopy(a);b['generated']='2026-12-12T00:00:00+00:00';b['regions']['US']['groups'][0]['items'][0]['value']=2;d=cr.compare(a,b);self.assertEqual(next(x for x in d['evidence_changes'] if x['indicator']=='GDPC1')['status'],'SAME_PERIOD_REVISION_OR_CHANGED_INPUT');b['model_hashes']={'model_sha256':'b'};d=cr.compare(a,b);self.assertFalse(d['same_model_hashes']);self.assertTrue(all(x['change'] is None for x in d['evidence_changes']));self.assertRaises(ValueError,cr.compare,b,a)
    def test_archive_artifacts(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);site=root/'site';pw.build(site,False);archive=root/'archive';r=pa.stage(site,archive,'1-1');self.assertIn('report_artifacts/research_report.html',r['files']);self.assertIn('report_artifacts/research_evidence.csv',r['files']);self.assertEqual(verify_run(archive,'1-1')['status'],'PASS');self.assertRaises(ValueError,cr.load,archive,'1-1') # BLOCKED report not comparable
            (site/'research_report.md').write_text('modified');self.assertRaises(ValueError,pa.stage,site,archive,'1-2')
            sha=r['files']['report_artifacts/research_evidence.csv'];(archive/'blobs'/sha[:2]/(sha+'.json.gz')).write_bytes(b'bad gzip');self.assertRaises(OSError,verify_run,archive,'1-1')
    def test_release_bundle(self):
        import verification_bundle as vb,zipfile
        with tempfile.TemporaryDirectory() as t:
            site=Path(t)/'site';pw.build(site,False);path=site/vb.BUNDLE;self.assertTrue(path.exists());self.assertEqual(vb.verify(path)['status'],'BLOCKED')
            pa.receipt(site,'1-1','NOT_ENABLED');__import__('release_acceptance').publish(site);vb.build(site);result=vb.verify(path);self.assertEqual(result['status'],'BLOCKED');self.assertEqual(result['archive_receipt']['status'],'NOT_ENABLED');self.assertEqual(result['errors'],[])
            with zipfile.ZipFile(path) as z:raw={k:z.read(k) for k in z.namelist()}
            raw['research_report.md']=b'changed'
            with zipfile.ZipFile(path,'w') as z:
                for k,v in raw.items():z.writestr(k,v)
            self.assertEqual(vb.verify(path)['status'],'FAIL')
