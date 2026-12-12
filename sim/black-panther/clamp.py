from cands import *
x = list(d); x[x.index("Aladdin's Ring")] = "Skullclamp"
V2 = {"base": (d, {}), "+Skullclamp greedy": (x, {}), "+Skullclamp smart": (x, {"clamp": "smart"})}
for prof in ("bracket2", "bracket3"):
    table(run_many(V2, prof, 10000), prof + " Skullclamp pilots")
