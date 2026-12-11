import unittest, tempfile, pathlib, os, json, io, zipfile
from unittest.mock import patch
import publish_web as p

# No live network in CI unit tests, including existing FED tests.
class DemandStub(unittest.TestCase):
 def setUp(self):
  stub=patch.object(p.direct,'get_demand',return_value={'state':'failed','error':'fixture'})
  stub.start();self.addCleanup(stub.stop)
  marketstub=patch.object(p.om,'get_market',return_value={'state':'failed','error':'fixture'})
  marketstub.start();self.addCleanup(marketstub.stop)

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
   out=pathlib.Path(t)/'site';h=p.build(out);self.assertEqual(h['patch'],'16.1c');self.assertEqual(h['sources']['us/GDPC1.json']['state'],'live');self.assertEqual(h['sources']['us/GDPC1.json']['observation_period']['last'],'2023-04-01');self.assertEqual(h['sources']['us/PCEC96.json']['reason_code'],'bea_flat_missing');self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved')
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
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['patch'],'16.1c');self.assertEqual(h['counts']['live'],7);fred.assert_not_called()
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
 def setUp(self):
  stub=patch.object(p.om,"get_market",return_value={"state":"failed","error":"fixture"});stub.start();self.addCleanup(stub.stop)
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
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['patch'],'16.1c');self.assertEqual(h['counts']['live'],2);self.assertEqual(h['sources']['us/ISRATIO.json']['reason_code'],'demand_fallback_cache');self.assertEqual(h['sources']['us/ICSA.json']['reason_code'],'demand_claims_missing');fred.assert_not_called()
 def test_retail_cache_protection(self):
  with patch.object(p.rel,'cached',side_effect=lambda key,loader,force:loader()):
   with self.assertRaises(ValueError):p.direct.get_demand('RETAIL',{'state':'fallback_cache','series':{'CPIAUCSL':[['2023-01-01',300]]}})


class Taiwan15eTests(DemandStub):
 def population_fixture(self, corrupt=False):
  from datetime import date
  data=['統計年月,區域別,人口數,幼年人口_0至14歲_統計,工作年齡人口_15至64歲_統計,老年人口_65歲以上_統計']
  for y in (111,112,113):
   for m in range(1,13):
    data.append(f'{y}/{m:02},全國,23000000,3000000,16000000,4000000' if not corrupt else f'{y}/{m:02},全國,22000000,3000000,16000000,4000000')
    data.append(f'{y}/{m:02},台北市,2300000,300000,1600000,400000')
  return '\n'.join(data).encode()
 def test_population(self):
  import official_tw as t
  r=t.population_csv(self.population_fixture());self.assertEqual(len(r['TW_POP_DIRECT']),36);self.assertEqual(r['TW_WORKAGE_DIRECT'][0],['2022-01-01',16000000]);self.assertAlmostEqual(r['TW_OLD_SHARE'][0][1],400/23);self.assertAlmostEqual(r['TW_DEP_RATIO'][0][1],43.75)
  with self.assertRaises(ValueError):t.population_csv(self.population_fixture(True))
  with self.assertRaises(ValueError):t.population_csv(self.population_fixture().replace('全國'.encode(),'新北市'.encode()))
 def ods_fixture(self,group):
  import official_tw as t
  from xml.sax.saxutils import escape
  no,title,key=t.TABLES[group]
  def row(cells):return '<table:table-row>'+''.join('<table:table-cell><text:p>'+escape(str(v))+'</text:p></table:table-cell>' for v in cells)+'</table:table-row>'
  rows=[row([title]),row(['年','月','製造業','電子零組件製造業'])]
  for y in (111,112,113):
   rows.append(row([str(y)+'年','','999','99'])) # annual row must be excluded
   for m in range(1,13):rows.append(row(['',str(m)+'月',100+m,250]))
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:z.writestr('content.xml','<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet><table:table>'+''.join(rows)+'</table:table></office:spreadsheet></office:body></office:document-content>')
  return b.getvalue()
 def test_payroll(self):
  import official_tw as t
  for group,key in [('productivity','TW_PROD_DIRECT'),('hours','TW_HOURS_DIRECT')]:
   r=t.payroll_rows(self.ods_fixture(group),group);self.assertEqual(len(r[key]),36);self.assertEqual(r[key][0],['2022-01-01',101]);self.assertEqual(r[key][-1],['2024-12-01',112])
  with self.assertRaises(ValueError):t.payroll_rows(self.ods_fixture('hours'),'productivity')
 def test_links(self):
  import official_tw as t
  html='<a href="/News_Content.aspx?s=100">113年9月薪資與生產力統計月報</a><a href="/News_Content.aspx?s=101">113年10月薪資與生產力統計月報</a>'
  self.assertTrue(t.latest_payroll(html.encode()).endswith('s=101'))
  self.assertEqual(t.table_link('<a href="https://ws.dgbas.gov.tw/a/表20.ods">(ODS)</a>'.encode(),t.PAYROLL_PAGE,20),'https://ws.dgbas.gov.tw/a/%E8%A1%A820.ods')
  with self.assertRaises(ValueError):t.table_link('<a href="https://example.org/a/表20.ods">(ODS)</a>'.encode(),t.PAYROLL_PAGE,20)
 def test_government(self):
  data='<Root>'+''.join(f'<row><Item>{item}</Item><TIME_PERIOD>2023Q{q}</TIME_PERIOD><TYPE>{typ}</TYPE><Item_VALUE>{v}</Item_VALUE></row>' for item,typ in [('政府消費(連鎖實質值)','年增率(%)'),('政府消費(當期價格)','年增率(%)'),('政府消費(連鎖實質值)預測','年增率(%)')] for q,v in [(1,1),(2,2)])+'</Root>'
  self.assertEqual(p.rel.dgbas(data.encode(),'exp')['TW_GOV_DIRECT'],[['2023-01-01',1],['2023-04-01',2]])
 def test_new_groups_publication_audit(self):
  import official_tw as t
  pop=t.population_csv(self.population_fixture())
  def fake(g,force):return {'state':'live','series':pop,'source':'MOI fixture'} if g=='population' else {'state':'failed','error':'fixture'}
  with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',return_value={'state':'failed'}),patch.object(p.rel,'get_tw',side_effect=fake),patch.object(p.rel,'CACHE',pathlib.Path(d)/'cache'):
   out=pathlib.Path(d)/'site';h=p.build(out);self.assertEqual(h['patch'],'16.1c');self.assertEqual(len(h['taiwan_series_audit']),27);self.assertEqual(h['taiwan_series_audit']['TW_POP_DIRECT']['count'],36);self.assertEqual(h['taiwan_series_audit']['TW_POP_DIRECT']['missing_periods'],0);self.assertEqual(h['taiwan_series_audit']['TW_PROD_DIRECT']['state'],'missing');self.assertTrue((out/'data/tw/population.json').exists());self.assertTrue((out/'data/tw/hours.json').exists())


class OfficialMarketTests(DemandStub):
 def test_oil_negative_and_year_boundary(self):
  raw='<h1>Cushing, OK WTI Spot Price FOB (Dollars per Barrel)</h1><table><tr><th>Week Of</th><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th></tr><tr><td>2023 Dec-25 to Dec-29</td><td></td><td>74.1</td><td>73</td><td>72</td><td>71</td></tr><tr><td>2024 Jan- 1 to Jan- 5</td><td></td><td>-5</td><td>73</td><td>72</td><td>71</td></tr></table>'
  r=p.om.parse_oil(raw,4)['DCOILWTICO'];self.assertIn(['2024-01-02',-5.0],r);self.assertEqual(len(r),8)
  with self.assertRaises(ValueError):p.om.parse_oil(raw.replace('Dollars per Barrel','Dollars per Gallon'),4)
  with self.assertRaises(ValueError):p.om.parse_oil(raw.replace('Jan- 5','Jan- 6'),4)
 def test_credit_columns(self):
  raw='<h3>Delinquency Rates</h3><h4>All Banks, SA</h4><table><tr><th>Real estate loans</th><th>Consumer loans</th><th>Credit cards</th><th>C&amp;I loans</th><th>Agricultural loans</th><th>Total loans and leases</th></tr>'+''.join('<tr><td>'+q+'</td>'+''.join(f'<td>{i/10}</td>' for i in range(1,12))+'</tr>' for q in ('2023:1','2023:2'))+'</table>'
  r=p.om.parse_credit(raw,2);self.assertEqual(r['DRBLACBS'][0],['2023-01-01',.9]);self.assertEqual(r['DRCLACBS'][0],['2023-01-01',.5]);
  with self.assertRaises(ValueError):p.om.parse_credit(raw.replace('All Banks, SA','All Banks, NSA'),2)
 def test_market_publish_no_key(self):
  def fake(g):return {'state':'live','source':'fixture','series':{k:[['2023-01-01',1],['2023-04-01',2]] for k in p.om.GROUPS[g]}}
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',return_value={'state':'failed'}),patch.object(p.rel,'get_tw',return_value={'state':'failed'}),patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'),patch.object(p.om,'get_market',side_effect=fake),patch.object(p.rel,'get_fred') as fred:
   h=p.build(pathlib.Path(t)/'site');self.assertEqual(h['counts']['live'],3);fred.assert_not_called();self.assertEqual(h['sources']['us/SP500.json']['reason_code'],'not_approved');self.assertEqual(h['patch'],'16.1c')

class Repair15gTests(unittest.TestCase):
 def test_credit_na_not_zero(self):
  raw='<h3>Delinquency Rates</h3><h4>All Banks, SA</h4><table><tr><th>Real estate loans</th><th>Consumer loans</th><th>Credit cards</th><th>C&amp;I loans</th><th>Agricultural loans</th><th>Total loans and leases</th></tr>'
  for q,a,b in [('2023:1','n.a.','2.6'),('2023:2','1.27','N.A.'),('2023:3','1.28','2.62'),('2023:4','1.29','2.63')]:
   vals=['1']*11;vals[4]=b;vals[8]=a;raw+='<tr><td>'+q+'</td>'+''.join('<td>'+v+'</td>' for v in vals)+'</tr>'
  raw+='</table>';r=p.om.parse_credit(raw,3)
  self.assertEqual(r['DRBLACBS'][0],['2023-04-01',1.27]);self.assertEqual(r['DRCLACBS'][0],['2023-01-01',2.6]);self.assertEqual(len(r['DRCLACBS']),3)
  with self.assertRaises(ValueError):p.om.parse_credit(raw.replace('n.a.','unknown'),3)
 def test_bls_merge_current_priority_no_fill(self):
  r=p.direct.merge_bls({'state':'live','series':{'UNRATE':[['2020-01-01',4],['2020-03-01',5]]}},[{'series':{'UNRATE':[['2008-01-01',7],['2020-01-01',99]],'PAYEMS':[['2008-01-01',10]]}}])
  self.assertEqual(r['series'],{'UNRATE':[['2008-01-01',7],['2020-01-01',4],['2020-03-01',5]]});self.assertEqual(r['state'],'live')
 def test_dol_linked_labels(self):
  import datetime
  opts=''.join(f'<option value="{y}">{y}</option>' for y in range(1967,2027))
  h='<form action="/unemploy/query.asp"><label for="n">National</label><label for="s">State</label><input id="n" type="radio" name="scope" value="N"><input id="s" type="radio" name="scope" value="S"><select name="from">'+opts+'</select><select name="to">'+opts+'</select><label for="h">HTML</label><input id="h" type="radio" name="out" value="H"><input type="radio" name="out" value="X" aria-label="XML"></form>'
  self.assertEqual(p.direct._claims_form(h,datetime.date(2026,12,1))[2]['scope'],'N')
 def test_population_windows(self):
  import official_tw as t,datetime
  from urllib.parse import urlsplit,parse_qs
  windows=list(t.population_windows(datetime.date(2026,12,10))); self.assertEqual(len(windows),3)
  a,b=windows[0];self.assertEqual((a,b),(datetime.date(2025,11,1),datetime.date(2026,10,1)))
  q=parse_qs(urlsplit(t.population_url(a,b)).query);self.assertEqual(q['ym'],['11411']);self.assertEqual(q['ymt'],['11510'])
 def test_payroll_explicit_aggregate_preferred(self):
  import official_tw as t
  no,title,key=t.TABLES['productivity'];rows=[[title],['年','月','製造業','總計','電子零組件製造業']]
  for y in (111,112):
   rows.append([str(y)+'年','','999','999','999']);rows.extend([['',str(m)+'月','101','250','300'] for m in range(1,13)])
  with patch.object(t,'ods_tables',return_value=[rows]):r=t.payroll_rows(b'', 'productivity')
  self.assertEqual(len(r[key]),24);self.assertEqual(r[key][0][1],101)

class Repair15hTests(DemandStub):
 def test_bea_population_thousands(self):
  raw=b'%SeriesCode,Period,Value\nDPCERX,2023M01,15000000\nDPCERX,2023M02,15100000\nB230RC,2023M01,334000\nB230RC,2023M02,334100\n'
  self.assertEqual(p.direct.parse_bea_flat(raw,'M')['POPTHM'],[['2023-01-01',334000],['2023-02-01',334100]])
  self.assertNotIn('POPTHM',p.direct.parse_bea_flat(raw.replace(b'334000',b'334000000').replace(b'334100',b'334100000'),'M'))
 def test_dol_sparse_year_options(self):
  import datetime
  h='<form action="/unemploy/query.asp" method="post"><input type="radio" name="scope" value="N" aria-label="National"><input type="radio" name="out" value="H" aria-label="HTML"><select name="beginyear"><option value="1987">Year 1987<option value="2024"> 2024</select><select name="endyear"><option value="2025">Year 2025<option value="2026">2026</select><select name="states"><option value="CA">California</select></form>'
  url,method,fields=p.direct._claims_form(h,datetime.date(2026,12,10))
  self.assertEqual((method,fields['beginyear'],fields['endyear']),('post','1987','2026'))
  self.assertNotIn('states',fields)
  import source_diagnostics as sd
  with self.assertRaises(sd.StructureError) as e:p.direct._claims_form(h.replace('beginyear','').replace('endyear',''))
  self.assertEqual(e.exception.detail['stage'],'form')
  self.assertEqual(e.exception.detail['forms'][0]['selects'][0]['year_count'],2)
 def test_population_duplicate_dimension_names(self):
  import official_tw as t
  raw=Taiwan15eTests().population_fixture().decode().replace('統計年月,區域別,人口數,','人口數,人口數,人口數_統計,').replace('/01,','年1月底,').encode()
  r=t.population_csv(raw);self.assertEqual(len(r['TW_POP_DIRECT']),36);self.assertEqual(r['TW_POP_DIRECT'][0][1],23000000)
  with self.assertRaises(ValueError):t.population_csv(raw.replace(b'23000000',b'22000000'))
 def test_payroll_bilingual_months_no_annual(self):
  import official_tw as t
  title=t.TABLES['productivity'][1]; rows=[[title],['基期：民國110年＝100'],['年月別 Year and month','製造業 Manufacturing','電子零組件製造業']]
  for y in (113,114):
   rows.append([str(y)+'年平均 Ave.,'+str(y+1911),'999','120'])
   for m,en in enumerate(['Jan.','Feb.','Mar.','Apr.','May','June','July','Aug.','Sept.','Oct.','Nov.','Dec.'],1):rows.append([f'{m} 月 {en}',101+m,250])
  rows.append(['115年1至4月 Ave.,2026',999,250]); rows.append(['1月 Jan.',111,250]);rows.append(['2月 Feb.',112,250]); rows.append(['本月與上月比較（％）',222,250]);meta={}
  with patch.object(t,'ods_tables',return_value=[rows]):r=t.payroll_rows(b'','productivity',minimum=12,meta=meta,release='2026-02-01')
  self.assertEqual(meta['base_year'],2021);self.assertEqual(len(r['TW_PROD_DIRECT']),26);self.assertEqual(r['TW_PROD_DIRECT'][-1],['2026-02-01',112])
  self.assertNotIn(999,[x[1] for x in r['TW_PROD_DIRECT']])
 def test_payroll_partial_reports_merge_and_base_guard(self):
  import official_tw as t
  links=[(115*12+10,'latest'),(114*12+12,'prior'),(113*12+12,'different')]
  def parser(raw,group,minimum,meta,release):
   key=t.TABLES[group][2];meta['base_year']=2021 if raw!=b'different' else 2016
   year=int(release[:4]);end=int(release[5:7]);return {key:[[f'{year}-{m:02}-01',100+m] for m in range(1,end+1)]}
  with patch.object(t,'payroll_links',return_value=links),patch.object(t,'table_link',side_effect=lambda raw,base,no:base),patch.object(t,'payroll_rows',side_effect=parser):
   r=t.payroll_history('productivity',lambda url:url.encode())
  self.assertEqual(len(r['series']['TW_PROD_DIRECT']),22);self.assertIn('different or unknown',r['history_warning']);self.assertIn('short history',r['history_warning'])
 def test_audit_missing_months_and_intersection(self):
  import source_diagnostics as s,datetime as dt
  rows=[['2024-01-01',1],['2024-03-01',2]];r=s.period_audit(rows,'M',dt.date(2024,5,1))
  self.assertEqual(r['missing_examples'],['2024-02-01']);self.assertEqual(r['missing_periods'],1)
  self.assertIsNone(s.period_audit(rows,'D')['missing_periods'])
  r=s.common_coverage({'A':rows,'B':[['2024-02-01',1],['2024-03-01',2]]},['A','B'],'M')
  self.assertEqual((r['common_count'],r['first']), (1,'2024-03-01'))
  self.assertEqual(s.common_coverage({'A':rows},['A','B'],'M')['state'],'incomplete')
 def test_diagnostics_propagation_to_health(self):
  import source_diagnostics as sd
  detail={'format':'HTML','stage':'form','forms':[{'selects':[]}]}
  with tempfile.TemporaryDirectory() as t,patch.object(p.rel,'CACHE',pathlib.Path(t)/'cache'),patch.object(p.rel.time,'sleep'),patch.dict(os.environ,{'BEA_API_KEY':'','FRED_APPROVED_SERIES':'','TWSE_APPROVED_SYMBOLS':''}),patch.object(p.direct,'get_bls',return_value={'state':'failed'}),patch.object(p.direct,'get_bea_flat',return_value={'state':'failed'}),patch.object(p.direct,'get_fed',return_value={'state':'failed'}),patch.object(p.rel,'get_tw',return_value={'state':'failed'}):
   def bad():raise sd.StructureError('fixture',detail)
   r=p.rel.cached('diagnostic',bad,True)
   self.assertEqual(r['source_diagnostics'][-1],detail)
   with patch.object(p.direct,'get_demand',side_effect=lambda g,b:r if g=='CLAIMS' else {'state':'failed'}):
    h=p.build(pathlib.Path(t)/'site')
   self.assertEqual(h['source_diagnostics']['us/ICSA.json'][-1],detail);self.assertEqual(len(h['us_series_audit']),48);self.assertEqual(h['research_coverage']['US_monthly_core']['state'],'incomplete')

class Repair15iTests(unittest.TestCase):
 def test_dol_dynamic_year_selects(self):
  import datetime as dt
  h='<form action="/unemploy/query.asp" method="post"><input type="radio" name="scope" value="N" aria-label="National"><input type="radio" name="out" value="H" aria-label="HTML">'+''.join('<select name="'+x+'"><option value="">Select year</option><option value="0">---</option></select>' for x in ('strtdate','enddate','states[]'))+'</form>'
  _,method,fields=p.direct._claims_form(h,dt.date(2026,12,10))
  self.assertEqual((method,fields['strtdate'],fields['enddate']),('post','1987','2026'))
  self.assertNotIn('states[]',fields)
  with self.assertRaises(ValueError):p.direct._claims_form(h.replace('strtdate','unknown'),dt.date(2026,12,10))
 def test_ris_bilingual_reports(self):
  import official_tw as t
  en=b'<h2>Household registration statistics data analysis in Sep 2026</h2><p>By the end of Sep 2026, the total population was 23,000,000.</p><p>The population aged 0 to 14 was 3,000,000. The population aged 15 to 64 was 16,000,000. The population aged over 65 was 4,000,000.</p>'
  zh='<h2>民國115年9月戶口統計資料分析</h2><p>民國115年9月底人口數為23,000,000人</p><p>0至14歲人口數為3,000,000人，15至64歲人口數為16,000,000人，65歲以上人口數為4,000,000人。</p>'.encode()
  for h in (en,zh):
   total,work,old,dep=t.parse_ris_news(h,'2026-09-01');self.assertEqual((total,work),(23000000,16000000));self.assertAlmostEqual(old,400/23);self.assertAlmostEqual(dep,43.75)
   with self.assertRaises(ValueError):t.parse_ris_news(h,'2026-08-01')
   with self.assertRaises(ValueError):t.parse_ris_news(h.replace(b'4,000,000',b'4,100,000'),'2026-09-01')
 def test_ris_news_links(self):
  import official_tw as t
  h='<a href="/info-liferay/app/channel/newsEnglishDetail/26278262?p=1">Household registration statistics data analysis in Sep 2026</a><a onclick="show(26337285)">民國115年11月戶口統計資料分析</a>'
  self.assertEqual(t.ris_news_links(h.encode()),{'2026-09-01':t.RIS_DETAIL+'26278262','2026-11-01':t.RIS_ZH_DETAIL+'26337285'})
 def test_combined_moi_annual_rejected(self):
  import official_tw as t
  h='人口數,人口數,幼年人口_0至14歲_統計,工作年齡人口_15至64歲_統計,老年人口_65歲以上_統計\n'
  h+='106年/ 區域別總計 / 計,23000000,3000000,16000000,4000000\n'
  with self.assertRaises(ValueError):t.population_csv(h.encode(),minimum=1)
  h+='115年9月/ 區域別總計 / 計,23000000,3000000,16000000,4000000\n'
  r=t.population_csv(h.encode(),minimum=1);self.assertEqual(r['TW_POP_DIRECT'],[['2026-09-01',23000000]])
 def test_mtis_release_adjusted_and_crosscheck(self):
  rows=[['Table 1. Estimated Monthly Sales and Inventories'],['','Sales','','','Inventories','','','Inventories/Sales Ratios'],['','Sep. 2026','Aug. 2026','Sep. 2025','Sep. 2026','Aug. 2026','Sep. 2025','Sep. 2026','Aug. 2026','Sep. 2025'],['Adjusted1'],['Total business',1000,1000,1000,1400,1350,1420,1.4,1.35,1.42],['Not Adjusted'],['Total business',1000,1000,1000,1500,1500,1500,1.5,1.5,1.5]]
  with patch.object(p.direct,'_xlsx_rows',return_value=[('Table 1',rows)]):self.assertEqual(p.direct.parse_mtis_release(b''),[['2025-09-01',1.42],['2026-08-01',1.35],['2026-09-01',1.4]])
  rows[4][-1]=9
  with patch.object(p.direct,'_xlsx_rows',return_value=[('Table 1',rows)]):
   with self.assertRaises(ValueError):p.direct.parse_mtis_release(b'')
 def test_mtis_supplement_never_overwrites(self):
  d=p.direct; old=[['2025-09-01',1.2],['2025-11-01',1.3]]
  with patch.object(d,'parse_mtis',return_value=old),patch.object(d,'parse_mtis_release',return_value=[['2025-09-01',1.4],['2025-10-01',1.5],['2026-09-01',1.6]]):
   r=d.get_mtis_history(lambda url:b'')
  self.assertEqual(dict(r['series']['ISRATIO'])['2025-09-01'],1.2);self.assertEqual(dict(r['series']['ISRATIO'])['2025-10-01'],1.5);self.assertIn('mixed vintages',r['source'])
 def test_quality_known_and_unknown_gaps(self):
  import source_diagnostics as sd
  a={'count':100,'first':'2000-01-01','last':'2026-10-01','recent_observation':True,'frequency':'M','missing_periods':2,'missing_examples':['2025-10-01','2024-01-01']}
  r=sd.quality('CPIAUCSL',{'state':'live'},a);self.assertIn('SOURCE_MISSING',r['flags']);self.assertIn('UNEXPLAINED_GAPS',r['flags']);self.assertEqual(r['unexplained_missing_periods'],1)
  r=sd.quality('TW_PROD_DIRECT',{'state':'live','history_warning':'different base'},dict(a,count=35,missing_periods=0));self.assertIn('INSUFFICIENT_HISTORY',r['flags']);self.assertIn('HISTORY_WARNING',r['flags'])
  self.assertEqual(sd.quality('SP500',{'state':'failed','reason_code':'not_approved'},{'count':0})['status'],'NOT_APPROVED')
  self.assertEqual(sd.quality('ICSA',{'state':'failed','error':'StructureError: parse failed'},{'count':0})['status'],'PARSE_FAILED')
  self.assertEqual(sd.quality('TW_POP_DIRECT',{'state':'failed','error':'HTTP 502'},{'count':0})['status'],'FETCH_FAILED')

class SourceFinal15jTests(unittest.TestCase):
 def claims_fixture(self):
  # Real header layout from V15.1i health.json; numeric fixture rows, not live data.
  h='<table><tr><th></th><th colspan="4">Initial Claims</th><th colspan="4">Continued Claims</th><th colspan="2">I.U.R</th><th>Covered Employment</th></tr><tr><th></th><th>N.S.A</th><th>S.F.</th><th>S.A.</th><th>S.A. 4-Week</th><th>N.S.A</th><th>S.F.</th><th>S.A.</th><th>S.A. 4-Week</th><th>N.S.A</th><th>S.A.</th><th>Covered Employment</th></tr>'
  for date,sa in [('01/03/1987','323,000'),('01/10/1987','310,000')]:
   h+='<tr>'+''.join('<td>'+x+'</td>' for x in [date,'483,977','149.8',sa,'348,250','3,442,272','132.9','2,590,000','2,560,250','3.6','2.7','95,039,435'])+'</tr>'
  return h+'</table>'
 def test_dol_actual_double_header(self):
  self.assertEqual(p.direct.parse_claims_html(self.claims_fixture(),2),[['1987-01-03',323000.0],['1987-01-10',310000.0]])
 def test_dol_missing_sa_not_substituted(self):
  with self.assertRaises(ValueError):p.direct.parse_claims_html(self.claims_fixture().replace('<th>S.A.</th>','<th>N.S.A.</th>',1),2)
 def test_dol_blank_date_requires_paired_headers(self):
  with self.assertRaises(ValueError):p.direct.parse_claims_html(self.claims_fixture().replace('S.A. 4-Week','Other'),2)
 def test_dol_blank_date_requires_saturdays(self):
  with self.assertRaises(ValueError):p.direct.parse_claims_html(self.claims_fixture().replace('01/03/1987','01/04/1987'),2)
 def test_population_provenance_reject_untracked_period(self):
  import official_tw as t
  part={k:[['2025-01-01',1]] for k in t.POP_IDS}
  with patch.object(t,'population_news_history',return_value=(part,[{'accepted_periods':{}}])):
   with self.assertRaisesRegex(ValueError,'provenance mismatch'):t.population_history()
 def test_population_only_monthly_news_with_provenance(self):
  import official_tw as t
  dates=[f'2025-{m:02}-01' for m in range(1,13)]
  vals=t._population_values(23000000,3000000,16000000,4000000)
  part={k:[[d,v] for d in dates] for k,v in zip(t.POP_IDS,vals)}
  urls={d:t.RIS_DETAIL+str(i+12345678) for i,d in enumerate(dates)}
  with patch.object(t,'population_news_history',return_value=(part,[{'accepted_periods':urls}])),patch.object(t,'population_csv',side_effect=AssertionError('annual fallback called')):
   r=t.population_history();self.assertEqual(r['observation_sources'],urls);self.assertEqual(len(r['series']['TW_POP_DIRECT']),12);self.assertIn('target 60',r['history_warning'])
  self.assertEqual(p.safe_record(r)['observation_sources'],urls)
 def test_population_new_cache_namespace(self):
  import official_tw as t
  with patch.object(t.rel,'cached',return_value={}) as c:t.get('population',True)
  self.assertEqual(c.call_args.args[0],'TW_15j_population')
 def test_mtis_official_release_deadline(self):
  import source_diagnostics as sd,datetime as dt
  last=dt.date(2026,9,1)
  self.assertTrue(sd.freshness('ISRATIO',last,'M',dt.date(2026,12,11))['recent_observation'])
  self.assertTrue(sd.freshness('ISRATIO',last,'M',dt.date(2026,12,16))['recent_observation'])
  r=sd.freshness('ISRATIO',last,'M',dt.date(2026,12,17));self.assertFalse(r['recent_observation']);self.assertEqual(r['expected_latest_period'],'2026-10-01')
  self.assertEqual(sd.freshness('TW_COST',last,'M',dt.date(2026,12,11))['policy'],'age_threshold_heuristic')
 def test_research_coverage_contiguous_gate(self):
  import source_diagnostics as sd
  dates=[[f'{y}-{m:02}-01',1] for y in range(2018,2025) for m in range(1,13)]
  a=sd.common_coverage({'X':dates,'Y':dates},['X','Y'],'M');self.assertTrue(a['research_eligible']);self.assertEqual(a['latest_contiguous_periods'],84)
  cut=dates[:40]+dates[41:];a=sd.common_coverage({'X':dates,'Y':cut},['X','Y'],'M');self.assertFalse(a['research_eligible']);self.assertEqual(a['common_count'],83);self.assertEqual(a['longest_contiguous_periods'],43)

class QA152Tests(unittest.TestCase):
 def make_claims(self,start='2025-01-04',n=100):
  import datetime as dt
  d=dt.date.fromisoformat(start)
  return [[(d+dt.timedelta(weeks=i)).isoformat(),200000+i] for i in range(n)]
 def test_claims_stale_history_accepted(self):
  import datetime as dt
  rows=self.make_claims(n=98);today=dt.date(2026,12,11)
  audit=p.direct.validate_claims_history(rows,today)
  self.assertFalse(audit['recent_observation']);self.assertEqual(audit['missing_periods'],0)
  self.assertEqual(p.sd.quality('ICSA',{'state':'live'},audit,rows)['status'],'STALE')
 def test_claims_short_query_extension(self):
  import datetime as dt
  r=self.make_claims(n=100);today=dt.date(2026,12,11)
  self.assertEqual(p.direct.extend_claims(r[:98],r[20:],today),r)
  with self.assertRaises(ValueError):p.direct.extend_claims(r[:98],[[d,v+1] for d,v in r[20:]],today)
  with self.assertRaises(ValueError):p.direct.extend_claims(r[:98],r[20:98]+r[99:],today)
 def test_claims_bad_weekday_rejected(self):
  import datetime as dt
  with self.assertRaises(ValueError):p.direct.validate_claims_history(self.make_claims('2025-01-05'),dt.date(2027,1,1))
 def test_dol_reference_floor(self):
  import datetime as dt
  a=p.sd.freshness('ICSA',dt.date(2026,11,28),'W',dt.date(2026,12,11));self.assertFalse(a['recent_observation'])
  self.assertTrue(p.sd.freshness('ICSA',dt.date(2026,12,5),'W',dt.date(2026,12,11))['recent_observation'])
  self.assertFalse(p.sd.freshness('ICSA',dt.date(2026,12,5),'W',dt.date(2027,1,1))['recent_observation'])
 def test_qa_rows(self):
  import qa_engine as q,datetime as dt
  today=dt.date(2026,12,11)
  self.assertEqual(q.validate_rows([['2026-01-01',1]],'M',today,'X'),[])
  for rows in ([['2026-01-01',1],['2026-01-01',2]],[['2026-02-30',1]],[['2027-01-01',1]],[['2026-02-01',True]],[['2026-02-01',float('nan')]]):self.assertTrue(q.validate_rows(rows,'M',today,'X'))
 def test_qa_reference_growth_gap(self):
  import qa_engine as q
  self.assertEqual(q.reference_growth([['2025-01-01',100],['2025-03-01',120]],'M','mom'),[])
  self.assertAlmostEqual(q.reference_growth([['2025-01-01',100],['2025-04-01',102]],'Q','saar')[0][1],8.243216)
 def test_qa_real_artifact_relationships_and_stale(self):
  import qa_engine as q,datetime as dt
  today=dt.date(2026,12,11);d='2026-07-01'
  with tempfile.TemporaryDirectory() as tmp:
   out=pathlib.Path(tmp);sources={};qual={}
   def put(id,rows,f):
    path='us/'+id+'.json';r={'rows':rows,'state':'live','source':'fixture','url':'https://example.gov/data'};p.save(out/'data'/path,r)
    audit=p.sd.period_audit(rows,f,today,id=id);sources[path]={'state':'live','series_audit':audit};qual[id]=p.sd.quality(id,r,audit,rows)
   put('DGS10',[[d,4.5]],'D');put('DGS2',[[d,3.25]],'D');put('T10Y2Y',[[d,1.25]],'D');put('DRBLACBS',[[d,1.27]],'Q');put('ICSA',self.make_claims(n=98),'W')
   health={'patch':'15.4b','generated':'2026-12-11T01:00:00+00:00','sources':sources,'data_quality':{'series':qual}}
   r=q.build_report(out,health,False,today);checks={x['id']:x for x in r['checks']}
   self.assertEqual(checks['QA-02.1']['status'],'PASS');self.assertEqual(checks['REF:DRBLACBS']['status'],'PASS');self.assertTrue(r['series']['ICSA']['historical_data_eligible']);self.assertFalse(r['series']['ICSA']['current_data_eligible']);self.assertEqual(checks['QA-04.1']['status'],'BLOCKED')
   put('T10Y2Y',[[d,9]],'D');r=q.build_report(out,health,False,today);self.assertEqual(next(x['status'] for x in r['checks'] if x['id']=='QA-02.1'),'FAIL');self.assertFalse(r['series']['T10Y2Y']['historical_data_eligible'])
 def test_qa_embedded_growth_with_published_fixture(self):
  import qa_engine as q,datetime as dt,shutil
  today=dt.date(2026,12,11);rows=[[f'2025-{m:02}-01',100+m] for m in range(1,13)]+[[f'2026-{m:02}-01',110+m] for m in range(1,12)]
  with tempfile.TemporaryDirectory() as tmp:
   out=pathlib.Path(tmp);shutil.copy2(p.ROOT/'index.html',out/'index.html');path='us/CPIAUCSL.json';record={'state':'live','rows':rows,'source':'synthetic fixture','url':'https://example.gov/data'};p.save(out/'data'/path,record)
   audit=p.sd.period_audit(rows,'M',today,id='CPIAUCSL');health={'patch':'15.4b','generated':'2026-12-11T01:00:00+00:00','sources':{path:{'state':'live','series_audit':audit}},'data_quality':{'series':{'CPIAUCSL':p.sd.quality('CPIAUCSL',record,audit,rows)}}}
   result=q.build_report(out,health,True,today);c=next(x for x in result['checks'] if x['id']=='QA-02.3');self.assertEqual(c['status'],'PASS',c);self.assertGreater(c['evidence']['compared'],0);self.assertFalse(c['evidence']['mismatches']);self.assertEqual(result['overall'],'FAIL') # required static files deliberately absent
   broken=(out/'index.html').read_text().replace('Math.pow(v/b,power)-1','Math.pow(v/b,power)-2');(out/'index.html').write_text(broken)
   result=q.build_report(out,health,True,today);self.assertEqual(next(x['status'] for x in result['checks'] if x['id']=='QA-02.3'),'FAIL')
 def test_qa_empty_build_not_certified(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=pathlib.Path(tmp)/'site';h=p.build(out,False);r=json.loads((out/'data/qa.json').read_text())
   self.assertEqual(h['patch'],'16.1c');self.assertEqual(r['generated'],h['generated']);self.assertEqual(h['qa_summary']['counts'],r['counts']);self.assertNotEqual(r['overall'],'PASS');self.assertEqual(r['series']['ICSA']['current_data_eligible'],False)

class Model153Tests(unittest.TestCase):
 def test_claims_pdf_table(self):
  import claims_release as cr,datetime as dt
  text="""(Eastern) Thursday, December 10, 2026
In the week ending December 5, the advance figure for seasonally adjusted initial claims was 193,000.
UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS
WEEK ENDING December 5 November 28 Change November 21 Prior Year1
Initial Claims (SA) 193,000 181,000 +12,000 191,000 235,000
Initial Claims (NSA) 264,267 182,092 +82,175 214,399 314,915"""
  release,rows=cr.parse(text,dt.date(2026,12,11));self.assertEqual(release,'2026-12-10');self.assertEqual(rows,[['2026-12-05',193000],['2026-11-28',181000],['2026-11-21',191000]])
  for x in (text.replace('+12,000','+11,000'),text.replace('Initial Claims (SA)','Initial Claims (NSA)'),text.replace('was 193,000','was 190,000')):
   with self.assertRaises(ValueError):cr.parse(x,dt.date(2026,12,11))
 def test_claims_pdf_tail_overlap_and_revision(self):
  import claims_release as cr,datetime as dt
  from unittest.mock import patch
  history=[['2026-11-07',202000],['2026-11-14',202000]]
  bridge=('2026-11-25',[['2026-11-21',189000],['2026-11-14',202000],['2026-11-07',202000]])
  latest=('2026-12-10',[['2026-12-05',193000],['2026-11-28',181000],['2026-11-21',191000]])
  with patch.object(cr,'pdf_text',side_effect=lambda b:b),patch.object(cr,'parse',side_effect=[bridge,latest]):
   r,s,d=cr.extend(history,lambda u:u,dt.date(2026,12,11));self.assertEqual(len(r),5);self.assertEqual(dict(r)['2026-11-21'],191000);self.assertEqual(len(s),3)
  with patch.object(cr,'pdf_text',side_effect=lambda b:b),patch.object(cr,'parse',side_effect=[('2026-11-25',[['2026-11-21',189000],['2026-11-14',203000],['2026-11-07',202000]]),latest]):
   r,s,d=cr.extend(history,lambda u:u,dt.date(2026,12,11));self.assertEqual(r,history);self.assertFalse(s)
 def test_claims_explicit_revision(self):
  import claims_release as cr,datetime as dt
  from unittest.mock import patch
  history=[['2026-11-07',202000],['2026-11-14',203000]]
  text="""(Eastern) Wednesday, November 25, 2026
In the week ending November 21, the advance figure for seasonally adjusted initial claims was 189,000, a decrease of 13,000 from the previous week's revised level. The previous week's level was revised down by 1,000 from 203,000 to 202,000. The 4-week moving average was 196,000.
UNEMPLOYMENT INSURANCE DATA FOR REGULAR STATE PROGRAMS
WEEK ENDING November 21 November 14 Change November 7 Prior Year1
Initial Claims (SA) 189,000 202,000 -13,000 202,000 218,000"""
  with patch.object(cr,'pdf_text',side_effect=lambda b:b):
   r,s,d=cr.extend(history,lambda u:text,dt.date(2026,12,11));self.assertEqual(dict(r)['2026-11-14'],202000);self.assertEqual(s['2026-11-14']['previous_html_value'],203000)
  with patch.object(cr,'pdf_text',side_effect=lambda b:b):
   r,s,d=cr.extend(history,lambda u:text.replace('from 203,000','from 204,000'),dt.date(2026,12,11));self.assertEqual(r,history)
 def test_model_empty_build(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=pathlib.Path(tmp)/'site';h=p.build(out,False);r=json.loads((out/'data/model_validation.json').read_text());self.assertEqual(r['generated'],h['generated']);self.assertEqual(r['patch'],'16.1c');self.assertEqual(r['US']['status'],'BLOCKED');self.assertEqual(r['TW']['status'],'BLOCKED');self.assertFalse(h['archive_configured']);self.assertEqual(h['model_validation_summary']['status'],'INCOMPLETE');self.assertEqual(r['schema_version'],5);self.assertEqual(len(r['optimization_sha256']),64);self.assertFalse(h['model_validation_summary']['regions']['US']['optimization']['promotion_gate']['eligible']);q=json.loads((out/'data/qa.json').read_text());self.assertEqual(next(x for x in q['checks'] if x['id']=='optimization:US')['status'],'BLOCKED')

if __name__=='__main__':unittest.main()

# No external calls in legacy fixture tests.
def setUpModule():
 import taiex_valuation as tv
 global _valuation_stub
 _valuation_stub=patch.object(tv,'collect',return_value=tv.collect(False));_valuation_stub.start()
def tearDownModule():
 _valuation_stub.stop()
