import unittest, tempfile, pathlib, os, json, io, zipfile
from unittest.mock import patch
import publish_web as p

# No live network in CI unit tests, including existing FED tests.
class DemandStub(unittest.TestCase):
 def setUp(self):
  stub=patch.object(p.direct,'get_demand',return_value={'state':'failed','error':'fixture'})
  stub.start();self.addCleanup(stub.stop)

class WebTests(DemandStub):
 def setUp(self):
  super().setUp()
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
   out=pathlib.Path(t)/'site';h=p.build(out);self.assertEqual(h['patch'],'15.1d');self.assertEqual(h['sources']['us/GDPC1.json']['state'],'live');self.assertEqual(h['sources']['us/GDPC1.json']['observation_period']['last'],'2023-04-01');self.assertEqual(h['sources']['us/PCEC96.json']['reason_code'],'bea_flat_missing');self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved')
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

class FedTests(DemandStub):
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
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['patch'],'15.1d');self.assertEqual(h['counts']['live'],7);fred.assert_not_called()
   for key in p.direct.FED_IDS:self.assertEqual(h['sources']['us/'+key+'.json']['state'],'live')
   self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved')
 def test_fed_failure_and_cache(self):
  def fake(g):
   if g=='h41':return {'state':'failed','error':'timeout'}
   if g=='h10':return {'state':'fallback_cache','error':'timeout','fetched':'2023-01-05T00:00:00Z','source':'Fed cached','series':p.direct.parse_fed_xml(io.BytesIO(fed_fixture(g)),g)}
   return {'state':'live','source':'Fed fixture','series':p.direct.parse_fed_xml(io.BytesIO(fed_fixture(g)),g)}
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',side_effect=fake),patch.object(p.rel,'get_tw',return_value={'state':'failed'}),patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'):
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['sources']['us/WALCL.json']['reason_code'],'fed_xml_missing');self.assertEqual(h['sources']['us/DEXTAUS.json']['state'],'fallback_cache');self.assertEqual(h['sources']['us/DEXTAUS.json']['reason_code'],'fed_fallback_cache');self.assertEqual(h['counts']['live'],4)



def xlsx_fixture(sheet, rows):
    # Tiny synthetic OOXML with sparse cells and inline strings.
    from xml.sax.saxutils import escape,quoteattr
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rs='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    f=io.BytesIO()
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rs}"><sheets><sheet name={quoteattr(sheet)} r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        xml=[f'<worksheet xmlns="{ns}"><sheetData>']
        for i,row in enumerate(rows,1):
            xml.append(f'<row r="{i}">')
            for j,v in enumerate(row):
                if v is None:continue
                ref=chr(65+j)+str(i)
                xml.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
            xml.append('</row>')
        xml.append('</sheetData></worksheet>');z.writestr('xl/worksheets/sheet1.xml',''.join(xml))
    return f.getvalue()


class NewDemandTests(unittest.TestCase):
 def test_m3_exact_sa_code_sparse(self):
  raw=xlsx_fixture('Orders',[['UMDMNO',2023,99999,99999],['AMTMNO',2023,99999,99999],['AMDMNO',2023,250000,None,270000]])
  self.assertEqual(p.direct.parse_m3(raw,2),[['2023-01-01',250000.0],['2023-03-01',270000.0]])
  with self.assertRaises(ValueError):p.direct.parse_m3(raw,3)
 def test_retail_skip_factors_and_same_month(self):
  raw=b'RETAIL & FOOD SERVICES\nYEAR JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC\n2023 600000 N/A 660000\nSEASONAL FACTORS\nYEAR JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC\n2023 0.9 0.8 1.1\n'
  nominal=p.direct.parse_nominal_retail(raw,2)
  self.assertEqual(nominal,[['2023-01-01',600000.0],['2023-03-01',660000.0]])
  self.assertEqual(p.direct.real_retail(nominal,[['2023-01-01',300],['2023-02-01',310],['2023-03-01',300]],2),[['2023-01-01',200000.0],['2023-03-01',220000.0]])
  with self.assertRaises(ValueError):p.direct.real_retail(nominal,[['2023-02-01',300]],1)
 def test_mtis_total_business_only(self):
  raw=xlsx_fixture('Inventories to Sales Ratios',[['Date','Total Business','Total Retail Trade'],[44927,1.35,1.15],[44958,1.36,1.16]])
  self.assertEqual(p.direct.parse_mtis(raw,2),[['2023-01-01',1.35],['2023-02-01',1.36]])
  raw=xlsx_fixture('Inventories to Sales Ratios',[['Year','Month','Total Business','Total Retail Trade'],[2023,'January',1.35,1.15],[None,'February',1.36,1.16]])
  self.assertEqual(p.direct.parse_mtis(raw,2),[['2023-01-01',1.35],['2023-02-01',1.36]])
  with self.assertRaises(ValueError):p.direct.parse_mtis(xlsx_fixture('Sales',[['Date','Total Business'],[44927,1.35],[44958,1.36]]),2)
 def test_dol_sa_header_and_week(self):
  h='<table><tr><th rowspan="2">Week Ending</th><th colspan="2">Initial Claims</th><th>Continued Claims</th></tr><tr><th>SA</th><th>NSA</th><th>SA</th></tr><tr><td>01/07/2023</td><td>200,000</td><td>500,000</td><td>1,500,000</td></tr><tr><td>01/14/2023</td><td>210,000</td><td>510,000</td><td>1,600,000</td></tr><tr><td>01/15/2023</td><td>220,000</td><td>520,000</td><td>1,600,000</td></tr></table>'
  self.assertEqual(p.direct.parse_claims_html(h,2),[['2023-01-07',200000.0],['2023-01-14',210000.0]])
  with self.assertRaises(ValueError):p.direct.parse_claims_html(h.replace('<th>SA</th>','<th>NSA</th>'),2)
 def test_dol_form(self):
  import datetime
  opts=''.join(f'<option value="{y}">{y}</option>' for y in range(1967,2027))
  h='<form action="/unemploy/query.asp" method="post"><input type="radio" name="scope" value="N">National<input type="radio" name="scope" value="S">State<select name="from">'+opts+'</select><select name="to">'+opts+'</select><input type="radio" name="out" value="H">HTML (Default)<input type="radio" name="out" value="X">XML</form>'
  url,method,fields=p.direct._claims_form(h,datetime.date(2026,12,1))
  self.assertEqual((url,method,fields),('https://oui.doleta.gov/unemploy/query.asp','post',{'scope':'N','out':'H','from':'1987','to':'2026'}))
  with self.assertRaises(ValueError):p.direct._claims_form(h.replace('/unemploy/query.asp','https://example.org/query'))
 def test_publish_keyless_and_cache(self):
  def fake(g,bls):
   if g=='CLAIMS':return {'state':'failed','error':'fixture timeout'}
   return {'state':'fallback_cache' if g=='MTIS' else 'live','source':'fixture','series':{p.direct.DEMAND_GROUPS[g]:[['2023-01-01',1],['2023-02-01',2]]}}
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',return_value={'state':'failed'}),patch.object(p.direct,'get_demand',side_effect=fake),patch.object(p.rel,'get_tw',return_value={'state':'failed'}),patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'),patch.object(p.rel,'get_fred') as fred:
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['patch'],'15.1d');self.assertEqual(h['counts']['live'],2);self.assertEqual(h['sources']['us/ISRATIO.json']['reason_code'],'demand_fallback_cache');self.assertEqual(h['sources']['us/ICSA.json']['reason_code'],'demand_claims_missing');fred.assert_not_called()
 def test_retail_cache_protection(self):
  with patch.object(p.rel,'cached',side_effect=lambda key,loader,force:loader()):
   with self.assertRaises(ValueError):p.direct.get_demand('RETAIL',{'state':'fallback_cache','series':{'CPIAUCSL':[['2023-01-01',300]]}})

if __name__=='__main__':unittest.main()
