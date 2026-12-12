from cands import *
from bpsim import ALIAS
def sw(pairs):
    x = list(d)
    for o, i in pairs: x[x.index(o)] = i
    return x
pk = [("Aladdin's Ring", "Bronze Guardian"), ("Divine Visitation", "Jhoira's Familiar"), ("Super-Soldier Serum", "Baseball Bat")]
V3 = {"base": (d, {}),
      "Ring -> Bronze Guardian": (sw(pk[:1]), {}),
      "Visitation -> Jhoira's Familiar": (sw(pk[1:2]), {}),
      "Serum -> Baseball Bat": (sw(pk[2:3]), {}),
      "3-card package": (sw(pk), {}),
      "package + Okoye(DML) -> Elena": (sw(pk + [("Okoye, Dora Milaje Leader", "Elena, Turk Recruit")]), {}),
      "package + Okoye(DML) -> SOLDIER Program": (sw(pk + [("Okoye, Dora Milaje Leader", "SOLDIER Military Program")]), {}),
      "package + Okoye(DML) -> Explorer's Scope": (sw(pk + [("Okoye, Dora Milaje Leader", "Explorer's Scope")]), {}),
      "package + Wayfarer's Bauble -> Explorer's Scope": (sw(pk + [("Wayfarer's Bauble", "Explorer's Scope")]), {}),
}
for prof in ("bracket2", "bracket3"):
    table(run_many(V3, prof, 10000), prof + " direct swaps, 10,000 games each")
