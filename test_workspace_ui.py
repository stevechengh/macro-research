"""Build/verification checks for unified UI, no network or browser required."""
import json,re,tempfile,unittest
from pathlib import Path
import publish_web as pw,verification_bundle as vb,decision_dashboard as dd,model_identity as mi,workspace_ui as wu

class WorkspaceTests(unittest.TestCase):
    def test_compose_and_verify(self):
        with tempfile.TemporaryDirectory() as t:
            site=Path(t)/'site';pw.build(site,False)
            raw=(site/'index.html').read_text();research=(site/'research.html').read_text();decision=json.loads((site/'data/investment_decision.json').read_text())
            self.assertEqual(raw,dd.render(decision,research));self.assertNotIn('<iframe',raw)
            self.assertIn('shadowrootmode="open"',raw);self.assertIn('id="mr-research-engine"',raw)
            self.assertIn('data-mr-route="report"',raw);self.assertIn('data-mr-route="qa"',raw)
            self.assertIn('16.1h',raw);self.assertIn('offline',raw)
            self.assertEqual(mi.identity(research),mi.identity((pw.ROOT/'index.html').read_text()))
            self.assertEqual(vb.verify(site/vb.BUNDLE)['errors'],[])
            self.assertNotIn('id="river-widget"',raw);self.assertNotIn('台灣加權指數本益比河流圖',raw)
            self.assertFalse((site/'data/taiex_valuation_inputs.json').exists());self.assertTrue((site/'data/taiex_daily_inputs.json').exists())
            self.assertNotIn('valuation',decision);self.assertNotIn('data-mr-route="valuation"',raw)
            self.assertIn('color-scheme:dark',(site/'research_report.html').read_text());self.assertIn('color-scheme:dark',(site/'release_acceptance.html').read_text())
            # Tampered homepage with refreshed bundle manifest still rejected by deterministic replay.
            (site/'index.html').write_text(raw.replace('COMMAND CENTER · V16.1h','TAMPERED',1));vb.build(site);self.assertEqual(vb.verify(site/vb.BUNDLE)['status'],'FAIL')
    def test_cycle_display_only(self):
        r={'usable':True,'state':'EXPANSION','momentum':'IMPROVING','score':.25,'risk_3m':'MIXED','negative':2}
        self.assertEqual(dd.cycle_stage(r,'MIXED'),'GROWTH')
        html=dd.cycle_card('美國',r,'MIXED')
        for text in ('成長期候選','原模型：擴張','風險尚未確認偏低','2項負向證據','四週期定義與來源','復甦期','榮景期','衰退期','class="live" hidden'):
            self.assertIn(text,html)
        self.assertEqual(dd.cycle_stage(dict(r,score=.8),'OVERHEAT'),'OVERHEAT')
        self.assertEqual(dd.cycle_stage(dict(r,state='RECOVERY',score=-.4),'MIXED'),'RECOVERY')
        self.assertEqual(dd.cycle_stage(dict(r,state='CONTRACTION',score=-.6,momentum='DETERIORATING'),'CONTRACTION'),'CONTRACTION')
        self.assertIsNone(dd.cycle_stage(dict(r,state='SLOWDOWN',momentum='DETERIORATING'),'MIXED'))
        self.assertIsNone(dd.cycle_stage(dict(r,usable=False),'MIXED'))
        self.assertIsNone(dd.cycle_stage(r,'UNKNOWN'))
        self.assertIn('週期待確認',dd.cycle_card('台灣',r,'UNKNOWN'))

    def test_theme_only_preserves_content(self):
        a='<style>body{color:black}</style><main><h1>Report</h1><p>2026-01-01</p></main>'
        self.assertEqual(wu.theme_static(a).split('</style>')[1],a.split('</style>')[1])
        self.assertIn('color-scheme:dark',wu.theme_static(a))
