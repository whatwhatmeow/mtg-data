from cands import *
def sw(pairs):
    x = list(d)
    for o, i in pairs: x[x.index(o)] = i
    return x
V = {"base (Serum fixed)": (d, {}), "Serum -> BLANK": (sw([("Super-Soldier Serum", "BLANK")]), {}),
     "Serum -> Baseball Bat": (sw([("Super-Soldier Serum", "Baseball Bat")]), {}),
     "Ring -> Bronze Guardian, Visitation -> Jhoira": (sw([("Aladdin's Ring", "Bronze Guardian"), ("Divine Visitation", "Jhoira's Familiar")]), {})}
for prof in ("bracket2", "bracket3"):
    table(run_many(V, prof, 10000), prof + " after the Serum fix")
