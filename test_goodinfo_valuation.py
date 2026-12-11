import copy,datetime as dt,os,unittest
from unittest.mock import patch
import goodinfo_valuation as gi,taiex_valuation as tv,valuation_river as vr
from test_investment_decision import fixture

TODAY=dt.date(2025,1,15)
def row(date,p=20000,pe=20):return {'date':date,'price':p,'pe':pe}
def html(freq,dates):
    h=['交易月份' if freq=='MONTH' else '交易日期','收盤價','漲跌價','漲跌幅','最高價','最低價','最高PER','最低PER','目前PER(倍)','本益比換算價格'];b=[str(x)+'x' for x in gi.MULT]
    tr=lambda a:'<tr>'+''.join('<td>'+str(x)+'</td>' for x in a)+'</tr>'
    return ('<html><head><title>上市加權指數 - 本益比(PER)河流圖</title></head><body><table>'+tr(h)+tr(b)+''.join(tr([d,20000,0,0,20000,20000,20,20,20]+[1000*x for x in gi.MULT]) for d in dates)+'</table></body></html>').encode()

def good_doc():
    d=fixture();d['daily']={**tv.DAILY,'state':'live','rows':[{'date':'2025-01-15','close':20000}]};m=[row(tv.end(r['month']).isoformat(),r['value'],20+(i%10)) for i,r in enumerate(d['sources']['index']['rows'])];d['goodinfo']={'source':gi.SOURCE,'authorization_attested':True,'schema_version':1,'state':'LIVE','monthly_state':'LIVE','daily_state':'LIVE','retrieved_on':TODAY.isoformat(),'monthly':m,'daily':[row('2025-01-15')]};return d
class GoodinfoTests(unittest.TestCase):
    def test_disabled_never_network_or_cache(self):
        with patch.dict(os.environ,{gi.FLAG:'false'}),patch.object(gi.rel,'download',side_effect=AssertionError),patch.object(gi.rel,'readcache',side_effect=AssertionError):self.assertEqual(gi.collect({},True)['state'],'DISABLED')
    def test_month_html_excludes_partial(self):
        r=gi.parse_html(html('MONTH',['25M01','24M12','24M11']),'MONTH',TODAY);self.assertEqual([x['date'] for x in r],['2024-11-30','2024-12-31']);self.assertEqual(r[-1]['bands'][-1],30000)
    def test_daily_html_anchor_and_year(self):
        r=gi.parse_html(html('DATE',['01/15','01/14','12/31']),'DATE',TODAY,TODAY);self.assertEqual(r[0]['date'],'2024-12-31')
        with self.assertRaises(ValueError):gi.parse_html(html('DATE',['01/14']),'DATE',TODAY,TODAY)
    def test_malformed_or_inconsistent_bands(self):
        with self.assertRaises(ValueError):gi.parse_html(b'<title>403</title>','MONTH',TODAY)
        raw=html('MONTH',['24M12']).replace(b'<td>30000</td>',b'<td>10000</td>')
        with self.assertRaises(ValueError):gi.parse_html(raw,'MONTH',TODAY)
    def test_csv(self):
        self.assertEqual(gi.parse_csv(b'date,close,pe\n2024-12-31,20000,20\n','MONTH',TODAY),[row('2024-12-31')]);
        for raw in (b'date,close,pe\n2024-12-30,20000,20',b'date,close,pe\n2024-12-31,20000,0',b'date,close,pe\n2024-12-31,20000,20\n2024-12-31,20000,21'):
            with self.assertRaises(ValueError):gi.parse_csv(raw,'MONTH',TODAY)
    def test_authorized_source_valid_and_not_mixed(self):
        d=good_doc();v=tv.evaluate(d,TODAY.isoformat());self.assertEqual(v['active_source'],'GOODINFO');self.assertEqual(v['status'],'VALID');self.assertEqual(v['latest']['providers']['pe'],'GOODINFO');self.assertEqual(v['latest']['pe'],29);self.assertEqual(v['latest']['prior_count'],120);self.assertEqual(vr.build(v,TODAY.isoformat())['current_estimate']['pe'],20);self.assertEqual(vr.audit(v,TODAY.isoformat())['errors'],[])
    def test_conflict_and_missing_and_unauthorized(self):
        d=good_doc();d['goodinfo']['daily'][0]['price']=1;v=tv.evaluate(d,TODAY.isoformat());self.assertEqual(v['valuation'],'UNKNOWN');self.assertIsNone(vr.build(v,TODAY.isoformat())['current_estimate']);d['goodinfo']['authorization_attested']=False
        with self.assertRaises(ValueError):tv.evaluate(d,TODAY.isoformat())
        d=good_doc();d['goodinfo']['monthly']=[];v=tv.evaluate(d,TODAY.isoformat());self.assertEqual(v['valuation'],'UNKNOWN');self.assertEqual(v['points'],[])
    def test_history_conflict(self):
        old=[row('2024-09-30'),row('2024-10-31'),row('2024-11-30')];new=[row('2024-10-31'),row('2024-11-30'),row('2024-12-31')];self.assertEqual(len(gi.merge(old,new,'MONTH',TODAY)),4)
        new[0]['pe']=21
        with self.assertRaises(ValueError):gi.merge(old,new,'MONTH',TODAY)
    def test_default_official_same_results(self):
        d=fixture();a=tv.evaluate(d,TODAY.isoformat());d['goodinfo']={'state':'DISABLED','authorization_attested':False,'monthly':[],'daily':[]};b=tv.evaluate(d,TODAY.isoformat());self.assertEqual(a['latest'],b['latest']);self.assertEqual(a['valuation'],b['valuation'])
