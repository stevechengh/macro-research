"""Optional source cleanup after applying V16.1h. Does not touch history, caches or Git branches."""
import argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES=('taiex_valuation.py','valuation_history.py','valuation_river.py','goodinfo_valuation.py','independent_valuation.py','test_valuation_river.py','test_goodinfo_valuation.py','test_independent_valuation.py')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    if not any(v in (ROOT/'investment_decision.py').read_text(encoding='utf-8') for v in ("PATCH='16.1h'","PATCH='16.2'")):raise SystemExit('Apply V16.1h first.')
    for name in FILES:
        p=ROOT/name
        if p.is_file():
            print(('Remove: ' if args.apply else 'Would remove: ')+name)
            if args.apply:p.unlink()
    if not args.apply:print('Dry run. Use --apply to remove retired source files.')
