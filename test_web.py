import unittest, tempfile, pathlib, os, json
from unittest.mock import patch
import publish_web as p

class WebTests(unittest.TestCase):
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:
   out=pathlib.Path(d)/'site'; r=p.build(out,False)
   self.assertEqual(r['version'],'15.0');self.assertEqual(r['counts']['live'],0)
   self.assertTrue((out/'sw.js').exists());self.assertFalse((out/'start.py').exists());self.assertTrue((out/'data/us/GDPC1.json').exists())
 def test_opt_in(self):
  with patch.dict(os.environ,{'FRED_APPROVED_SERIES':'GDPC1','TWSE_APPROVED_SYMBOLS':''}):
   with tempfile.TemporaryDirectory() as d, patch.object(p.rel,'get_fred',return_value={'state':'fallback_cache','rows':[['2020-01-01',1],['2020-04-01',2]],'fetched':'2020-05-01T00:00:00Z','error':'synthetic timeout','secret':'do-not-publish'}) as f, patch.object(p.rel,'get_tw',return_value={'state':'failed','error':'fixture'}), patch.object(p.direct,'get_bls',return_value={'state':'failed','error':'fixture'}):
    out=pathlib.Path(d)/'site';p.build(out);f.assert_called_once_with('GDPC1',True)
    j=json.loads((out/'data/us/GDPC1.json').read_text());self.assertEqual(j['state'],'fallback_cache');self.assertEqual(j['fetched'],'2020-05-01T00:00:00Z');self.assertNotIn('secret',j)
    self.assertEqual(json.loads((out/'data/us/SP500.json').read_text())['state'],'failed')
 def test_unapproved(self):
  with patch.dict(os.environ,{'FRED_APPROVED_SERIES':'SP500'}):
   with self.assertRaises(ValueError):p.approved('FRED_APPROVED_SERIES',p.CONFIG['fred_candidates'])
 def test_catalog(self):
  self.assertEqual(len(p.ALL),48)
  self.assertFalse(p.ALL & {'B01','D01','DATE','GOLD','TAIEX','TW','US','M','Q','D','EPS','R01','G02','H02'})
  self.assertIn('GDPC1',p.ALL);self.assertIn('DGS2',p.ALL)
 def test_bls_quarterly(self):
  import official_us as d
  fixture={'status':'REQUEST_SUCCEEDED','Results':{'series':[{'seriesID':d.BLS['OPHNFB'],'data':[{'year':'2023','period':period,'value':v} for period,v in [('Q01','100'),('Q02','101'),('M03','999'),('Q05','999')]]}]}}
  self.assertEqual(d.parse_bls(json.dumps(fixture))['OPHNFB'],[['2023-01-01',100.0],['2023-04-01',101.0]])
 def test_direct_parsers(self):
  import official_us as d
  fixture={'status':'REQUEST_SUCCEEDED','Results':{'series':[{'seriesID':'LNS14000000','data':[{'year':'2023','period':'M01','value':'3.4'},{'year':'2023','period':'M02','value':'3.6'},{'year':'2023','period':'M13','value':'4'}]}]}}
  self.assertEqual(len(d.parse_bls(json.dumps(fixture))['UNRATE']),2)
  b={'BEAAPI':{'Results':{'Data':[{'LineDescription':'Gross domestic product','CL_UNIT':'Chained 2017 Dollars','UNIT_MULT':'9','TimePeriod':'2023Q'+str(i),'DataValue':'20,000'} for i in (1,2)]}}}
  self.assertEqual(d.parse_bea(json.dumps(b),'T10106')['GDPC1'][0],['2023-01-01',20000.0])
if __name__=='__main__':unittest.main()
