import sys, os, random, time, functools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PROFILES, compare, show
import bpsim
HERE = os.path.dirname(os.path.abspath(__file__))
def deck():
    return [l.strip() for l in open(os.path.join(HERE, "photo_dec12.txt")) if l.strip() and l.strip() != bpsim.CMDR]
def play_with(pol, deck, profile, rng):
    return bpsim.play(deck, profile, rng, pol)

import math
from multiprocessing import Pool
from common import MAX_TURN

def _job(a):
    label, d, pol, prof, n, seed = a
    return label, [bpsim.play(d, PROFILES[prof], random.Random(seed * (k + 1)), pol) or 99 for k in range(n)]

def run_many(variants, prof, n=10000, seed=1_000_003):
    """variants = {label: (deck, policy-overrides)}; first is the baseline. Same seeds for every variant."""
    names = list(variants)
    with Pool() as p:
        res = dict(p.map(_job, [(v, variants[v][0], variants[v][1], prof, n, seed) for v in names], chunksize=1))
    cap = lambda t: min(t, MAX_TURN + 1)
    base, rows = res[names[0]], []
    for v in names:
        r = res[v]; d = [cap(b) - cap(x) for x, b in zip(r, base)]
        m = sum(d) / n; se = math.sqrt(sum((y - m) ** 2 for y in d) / max(1, n - 1) / n)
        rows.append(dict(name=v, faster=m, se=se, avg=sum(cap(x) for x in r) / n,
                         **{f"by{t}": sum(x <= t for x in r) / n for t in (8, 10, 12, 16)}))
    return rows

def table(rows, title):
    print("==", title)
    for r in rows:
        print(f"  {r['name']:34s} avg {r['avg']:5.2f}  by10 {100*r['by10']:5.1f}%  by12 {100*r['by12']:5.1f}%  "
              f"by16 {100*r['by16']:5.1f}%  vs base {r['faster']:+.3f}±{r['se']:.3f}")
