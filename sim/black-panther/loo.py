from run_bp import *
import sys
d = deck()
prof = sys.argv[1] if len(sys.argv) > 1 else "bracket2"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
V = {"base": (d, {})}
for c in sorted(set(d)):
    if c in bpsim.LANDS: continue
    x = list(d); x[x.index(c)] = "BLANK"; V["-" + c] = (x, {})
rows = run_many(V, prof, n)
rows = [rows[0]] + sorted(rows[1:], key=lambda r: r["faster"])
table(rows, f"{prof} leave-one-out, {n} games each (negative = deck slower without the card)")
