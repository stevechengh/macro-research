import unittest, tempfile, pathlib, os, json, io, zipfile
from unittest.mock import patch
import publish_web as p

class WebTests(unittest.TestCase):
 def setUp(self):
  stub=patch.object(p.direct,'get_fed',return_value={'state':'failed','error':'fixture'})
  stub.start();self.addCleanup(stub.stop)
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:
   out=pathlib.Path(d)/'site'; r=p.build(out,False)
   self.assertEqual(r['version'],'15.0');self.assertEqual(r['counts']['live'],0)
   self.assertTrue((out/'sw.js').exists());self.assertFalse((out/'start.py').exists());self.assertTrue((out/'data/us/GDPC1.json').exists())
 def test_opt_in(self):
  with patch.dict(os.environ,{'FRED_APPROVED_SERIES':'GDPC1','TWSE_APPROVED_SYMBOLS':''}):
   with tempfile.TemporaryDirectory() as d, patch.object(p.direct,'get_bea_flat',return_value={'state':'failed','error':'fixture'}), patch.object(p.rel,'get_fred',return_value={'state':'fallback_cache','rows':[['2020-01-01',1],['2020-04-01',2]],'fetched':'2020-05-01T00:00:00Z','error':'synthetic timeout','secret':'do-not-publish'}) as f, patch.object(p.rel,'get_tw',return_value={'state':'failed','error':'fixture'}), patch.object(p.direct,'get_bls',return_value={'state':'failed','error':'fixture'}):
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
 def test_bea_flat_q(self):
  import official_us as d
  raw=b'%SeriesCode,Period,Value\nA191RC,2023Q1,26000000\nA191RC,2023Q2,27000000\nA191RX,2023Q1,22000000\nA191RX,2023Q2,22100000\nDPCERX,2023Q1,15000000\nDPCERX,2023Q2,15100000\nA191RX,2023M03,999\n'
  self.assertEqual(d.parse_bea_flat(raw,'Q')['GDPC1'],[['2023-01-01',22000.0],['2023-04-01',22100.0]])
  with self.assertRaises(ValueError):d.parse_bea_flat(raw.replace(b'26000000',b'26000').replace(b'27000000',b'27000'),'Q')
 def test_bea_flat_m(self):
  import official_us as d
  raw=b'%SeriesCode,Period,Value\nDPCERX,2023M01,15000000\nDPCERX,2023M02,15100000\nDPCCRG,2023M01,120.5\nDPCCRG,2023M02,121.0\nA072RC,2023M01,4.1\nA072RC,2023M02,4.2\n'
  r=d.parse_bea_flat(raw,'M');self.assertEqual(r['PCEPILFE'][1],['2023-02-01',121.0]);self.assertEqual(r['PSAVERT'][0][1],4.1)
 def test_flat_publish_no_key(self):
  rows=[['2023-01-01',22000],['2023-04-01',22100]]
  with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}), patch.object(p.direct,'get_bls',return_value={'state':'failed'}), patch.object(p.direct,'get_bea_flat',side_effect=[{'state':'live','series':{'GDPC1':rows},'source':'BEA test'},{'state':'failed','error':'timeout'}]), patch.object(p.rel,'get_tw',return_value={'state':'failed'}), patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'):
   out=pathlib.Path(t)/'site';h=p.build(out);self.assertEqual(h['patch'],'15.1c');self.assertEqual(h['sources']['us/GDPC1.json']['state'],'live');self.assertEqual(h['sources']['us/GDPC1.json']['observation_period']['last'],'2023-04-01');self.assertEqual(h['sources']['us/PCEC96.json']['reason_code'],'bea_flat_missing');self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved')
def fed_fixture(group, *, missing=None, bad_unit=None, duplicate=False):
    from xml.sax.saxutils import quoteattr
    d=p.direct; out=['<frb:Root xmlns:frb="urn:fed" xmlns:kf="urn:series">']
    for key,(code,mult,lo,hi) in d.FED_MAP[group].items():
        if key==missing:continue
        unit='Currency' if group=='h41' else ('Percent:_Per_Year' if group=='h15' else 'Number')
        attrs={'SERIES_NAME':code,'UNIT_MULT':str(1000 if key==bad_unit else mult),'UNIT':unit,'CURRENCY':'USD'}
        dates=['2023-01-04','2023-01-11'] if group=='h41' else ['2023-01-03','2023-01-04','2023-01-05']
        values={'DFF':[4,4,4],'DGS2':[4,4.5,4.6],'DGS10':[3.5,4,5],'DEXTAUS':[30,31,32],'DTWEXBGS':[120,121,122],'WALCL':[8000000,7900000]}[key]
        series=['<kf:Series '+' '.join(k+'='+quoteattr(v) for k,v in attrs.items())+'>']
        for date,val in zip(dates,values):
            if key=='DGS2' and date=='2023-01-04':continue
            series.append(f'<frb:Obs TIME_PERIOD="{date}" OBS_VALUE="{val}" OBS_STATUS="A"/>')
        series.append('<frb:Obs TIME_PERIOD="2023-01-06" OBS_VALUE="0" OBS_STATUS="ND"/>')
        series.append('</kf:Series>');out.extend(series)
        if duplicate and key=='DGS2':out.extend(series)
    out.append('</frb:Root>');return ''.join(out).encode()

class FedTests(unittest.TestCase):
 def test_h15_spread_common_dates(self):
  r=p.direct.parse_fed_xml(io.BytesIO(fed_fixture('h15')),'h15')
  self.assertEqual(r['T10Y2Y'],[['2023-01-03',-.5],['2023-01-05',.4]])
  self.assertEqual(len(r['DFF']),3);self.assertEqual(len(r['DGS2']),2)
 def test_h10_direction_and_h41_units(self):
  d=p.direct;h=d.parse_fed_xml(io.BytesIO(fed_fixture('h10')),'h10')
  self.assertEqual(h['DEXTAUS'][0],['2023-01-03',30.0]);self.assertEqual(h['DTWEXBGS'][0][1],120)
  w=d.parse_fed_xml(io.BytesIO(fed_fixture('h41')),'h41');self.assertEqual(w['WALCL'][0][1],8000000)
 def test_fail_closed(self):
  for raw in [fed_fixture('h15',missing='DGS2'),fed_fixture('h15',bad_unit='DGS10'),fed_fixture('h15',duplicate=True),b'<!DOCTYPE root [<!ENTITY x "bad">]><root>&x;</root>']:
   with self.assertRaises(ValueError):p.direct.parse_fed_xml(io.BytesIO(raw),'h15')
 def test_zip_member(self):
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w') as z:z.writestr('H15_data.xml',fed_fixture('h15'));z.writestr('H15_structure.xml','not observations')
  f.seek(0);self.assertIn('T10Y2Y',p.direct.parse_fed_zip(f,'h15'))
  bad=io.BytesIO()
  with zipfile.ZipFile(bad,'w') as z:z.writestr('H15_structure.xml','x')
  bad.seek(0)
  with self.assertRaises(ValueError):p.direct.parse_fed_zip(bad,'h15')
 def test_publish_fed_no_key(self):
  def fake(g):return {'state':'live','source':'Fed fixture','series':p.direct.parse_fed_xml(io.BytesIO(fed_fixture(g)),g)}
  with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',side_effect=fake),patch.object(p.rel,'get_tw',return_value={'state':'failed'}),patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'),patch.object(p.rel,'get_fred') as fred:
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['patch'],'15.1c');self.assertEqual(h['counts']['live'],7);fred.assert_not_called()
   for key in p.direct.FED_IDS:self.assertEqual(h['sources']['us/'+key+'.json']['state'],'live')
   self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved')
 def test_fed_failure_and_cache(self):
  def fake(g):
   if g=='h41':return {'state':'failed','error':'timeout'}
   if g=='h10':return {'state':'fallback_cache','error':'timeout','fetched':'2023-01-05T00:00:00Z','source':'Fed cached','series':p.direct.parse_fed_xml(io.BytesIO(fed_fixture(g)),g)}
   return {'state':'live','source':'Fed fixture','series':p.direct.parse_fed_xml(io.BytesIO(fed_fixture(g)),g)}
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',side_effect=fake),patch.object(p.rel,'get_tw',return_value={'state':'failed'}),patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'):
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['sources']['us/WALCL.json']['reason_code'],'fed_xml_missing');self.assertEqual(h['sources']['us/DEXTAUS.json']['state'],'fallback_cache');self.assertEqual(h['sources']['us/DEXTAUS.json']['reason_code'],'fed_fallback_cache');self.assertEqual(h['counts']['live'],4)
if __name__=='__main__':unittest.main()
