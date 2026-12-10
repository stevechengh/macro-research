"""Mock API tests: verify pagination, realtime dates, no latest fallback. No network."""
import unittest, json, urllib.parse
from unittest.mock import patch
import start
class Response:
    def __init__(self, data): self.data = data
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,*args): return json.dumps(self.data).encode()
class Vintage(unittest.TestCase):
    def test_pagination(self):
        seen=[]
        def mock(url,timeout):
            p=urllib.parse.parse_qs(urllib.parse.urlparse(url).query); seen.append(p)
            n=int(p['offset'][0]); return Response({'count':2,'observations':[{'date':'2000-01-01','realtime_start':'2000-02-01' if n==0 else '2000-07-01','realtime_end':'2000-06-30' if n==0 else '2000-12-31','value':str(n+1)}]})
        with patch.object(start,'API_KEY','fake_test_key'),patch('start.urllib.request.urlopen',side_effect=mock),patch('start.time.sleep'):
            rows=start.vintage_rows('GDPC1','2000-02-29','2000-12-31')
        self.assertEqual(len(rows),2);self.assertEqual(rows[1][1],'2');self.assertEqual(seen[0]['output_type'],['1']);self.assertEqual(seen[1]['offset'],['1']);self.assertEqual(seen[0]['realtime_start'],['2000-02-29'])
    def test_invalid_range(self):
        with self.assertRaises(ValueError): start.vintage_rows('GDPC1','2001-01-01','2000-01-01')
if __name__=='__main__': unittest.main()
