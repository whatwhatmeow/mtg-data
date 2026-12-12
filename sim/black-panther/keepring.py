from cands import *
def sw(pairs):
    x = list(d)
    for o, i in pairs: x[x.index(o)] = i
    return x
V = {"base": (d, {}),
     "Bauble -> Cultivate": (sw([("Wayfarer's Bauble", "Cultivate")]), {}),
     "Bauble -> Bronze Guardian": (sw([("Wayfarer's Bauble", "Bronze Guardian")]), {}),
     "Bauble -> Bronze Guardian, Visitation -> Jhoira": (sw([("Wayfarer's Bauble", "Bronze Guardian"), ("Divine Visitation", "Jhoira's Familiar")]), {}),
     "Bauble -> Cultivate, Visitation -> Bronze Guardian": (sw([("Wayfarer's Bauble", "Cultivate"), ("Divine Visitation", "Bronze Guardian")]), {})}
for prof in ("bracket2", "bracket3"):
    table(run_many(V, prof, 10000), prof + " keeping Aladdin's Ring")
