import unittest,json,datetime as dt
import market_data as m
class Market(unittest.TestCase):
 def raw(self,fields,data,title='115年12月 0050 日成交資訊',stat='OK'):
  return json.dumps(dict(fields=fields,data=data,title=title,stat=stat),ensure_ascii=False).encode()
 def test_index(self):
  r=self.raw(['日期','成交金額','發行量加權股價指數'],[['115/01/05','1','20,500.12'],['115/01/06','2','20,600']]);self.assertEqual(m.parse_twse(r,'TAIEX','2026-01'),[['2026-01-05',20500.12],['2026-01-06',20600.0]])
 def test_etf(self):
  r=self.raw(['日期','收盤價'],[['115/01/05','60.25'],['115/01/06','--']]);self.assertEqual(m.parse_twse(r,'0050','2026-01'),[['2026-01-05',60.25]])
  with self.assertRaises(ValueError):m.parse_twse(r,'0052','2026-01')
  with self.assertRaises(ValueError):m.parse_twse(r,'0050','2026-02')
 def test_reject(self):
  for x in [self.raw(['日期','收盤價'],[['115/01/05','-1']]),self.raw(['日期','開盤價'],[['115/01/05','1']]),self.raw(['日期','收盤價'],[['115/01/05','10'],['115/01/05','20']]),self.raw(['日期','收盤價'],[],stat='ERROR')]:
   with self.assertRaises(ValueError):m.parse_twse(x,'0050','2026-01')
  with self.assertRaises(ValueError):m.validate('../key','2026-01')
if __name__=='__main__': unittest.main()
