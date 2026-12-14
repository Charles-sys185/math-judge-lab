"""Compute paired item changes without model dependencies. See docs/methods.md."""
import argparse
import json
import math
from pathlib import Path
from collections import Counter, defaultdict

from verify import load_run, parse_json

ROOT = Path(__file__).resolve().parent
RUN = ROOT / 'runs' / 'isolated-20261214-133724'


def paired(left, right):
    """Compare two predictions on identical labels and report paired stem counts."""
    def index(rows):
        out = {}
        for r in rows:
            if r['id'] in out or r['pred'] not in ('A','B') or r['gold'] not in ('A','B'):
                raise ValueError("invalid or duplicate record")
            out[r['id']] = r
        return out
    a,b = index(left),index(right)
    if not a or a.keys() != b.keys():
        raise ValueError("non-paired task sets")
    groups = defaultdict(list)
    for key in sorted(a):
        x,y=a[key],b[key]
        if any(x[k]!=y[k] for k in ('gold','stem','topic')):
            raise ValueError("different references")
        groups[x['stem']].append((x['topic'],x['gold'],x['pred']==x['gold'],y['pred']==y['gold']))
    table=[]
    for stem, g in sorted(groups.items()):
        if len(g)!=2 or {t[1] for t in g}!={'A','B'} or len({t[0] for t in g})!=1:
            raise ValueError('expected one label flip per stem')
        before,after=all(t[2] for t in g), all(t[3] for t in g)
        status={ (0,0):'missed', (1,0):'regressed', (0,1):'fixed', (1,1):'retained'}[before,after]
        table.append(dict(stem=stem, topic=g[0][0], before=before, after=after, change=status))
    counts=Counter(t['change'] for t in table)
    m,n=counts['fixed'],counts['regressed']
    # Exact two-sided conditional sign test, descriptive for a convenience sample.
    p=min(1., 2*sum(math.comb(m+n,k) for k in range(min(m,n)+1))/(2**(m+n)))
    return dict(stems=len(table), counts=dict(counts), delta=(m-n)/len(table),
                exploratory_sign_test=p, by_stem=table)


def run(folder=RUN):
    tests = load_run(folder, isolated=True)['test']
    return paired(tests['isolated']['records'],tests['selected']['records'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--json',type=Path,help="save a separate copy of the stem ledger")
    args=parser.parse_args()
    try:
        result = run()
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.check and result!=parse_json((ROOT/'docs/paired.json').read_text('utf8')):
        raise SystemExit("ledger changed")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
    for t in result['by_stem']:
        print(t['stem'], t['topic'], t['change'])
    print(result['counts'], 'net delta',round(result['delta'],4), 'exploratory p',result['exploratory_sign_test'])
