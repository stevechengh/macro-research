import unittest, tempfile, pathlib, io, zipfile
from unittest.mock import patch
import reliability as r
class Reliability(unittest.TestCase):
    def test_fred(self):
        self.assertEqual(r.fred_rows(b'observation_date,GDPC1\n2020-01-01,12\n2020-04-01,13\n2020-07-01,.\n','GDPC1'),[['2020-01-01',12.],['2020-04-01',13.]])
        with self.assertRaises(ValueError):r.fred_rows(b'bad,wrong\n2020-01-01,5','GDPC1')
    def test_cache(self):
        with tempfile.TemporaryDirectory() as td,patch.object(r,'CACHE',pathlib.Path(td)),patch.object(r.time,'sleep'):
            a=r.cached('US_X',lambda:{'rows':[['2020-01-01',1],['2020-02-01',2]],'source':'test'});self.assertEqual(a['state'],'live')
            def fail():raise TimeoutError()
            self.assertEqual(r.cached('US_X',fail)['state'],'recent_cache')
            b=r.cached('US_X',fail,True);self.assertEqual(b['state'],'fallback_cache');self.assertEqual(b['rows'],a['rows']);self.assertEqual(b['fetched'],a['fetched']);self.assertIn('timeout',b['error'])
            self.assertEqual(r.cached('TW_X',fail,True)['state'],'failed')
    def test_ndc(self):
        raw='Date,景氣對策信號綜合分數,領先指標不含趨勢指數,同時指標不含趨勢指數,海關出口值(十億元)\n2024M01,20,99,98,100\n2024M02,21,100,99,105\n'.encode('utf-8-sig')
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('test.csv',raw)
        rows=r.ndc_zip(b.getvalue());self.assertEqual(rows['TW_SCORE'][-1],['2024-02-01',21.]);self.assertEqual(rows['TW_EXPORT'][-1][1],105)
    def test_xml(self):
        data='<Root>'+''.join(f'<row><Item>總指數(指數基期：民國110年=100)</Item><TIME_PERIOD>2024M{m:02}</TIME_PERIOD><TYPE>年增率(%)</TYPE><Item_VALUE>{v}</Item_VALUE></row>' for m,v in [(1,1.2),(2,2.3)])+'</Root>'
        self.assertEqual(r.dgbas(data.encode(),'cpi')['TW_CPI'][-1],['2024-02-01',2.3])
        with self.assertRaises(ValueError):r.dgbas(data.encode(),'gdp')
    def test_duplicates(self):
        with self.assertRaises(ValueError):r.valid_rows([('2024-01-01',1),('2024-01-01',2)])
if __name__=='__main__':unittest.main()
