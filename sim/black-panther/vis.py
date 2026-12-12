from cands import *
from bpsim import Game, POLICY
def sw(pairs):
    x = list(d)
    for o, i in pairs: x[x.index(o)] = i
    return x
nv = sw([("Divine Visitation", "BLANK")])
V = {"base (Visitation, normal priority)": (d, {}), "Visitation cast first at 5 mana": (d, {"vis_early": True}),
     "no Visitation (blank)": (nv, {})}
for prof in ("bracket2", "bracket3"):
    table(run_many(V, prof, 10000), prof + " Divine Visitation timing")
for pol in ({}, {"vis_early": True}):
    st = dict(g=0, ang=0, t=[])
    class G(Game):
        def make_token(s, *a, **k):
            if s.vis and k.get("kind", "creature") == "creature": st["ang"] += 1
            return super().make_token(*a, **k)
        def resolve(s, name, x=0, from_bf=False):
            if name == "Divine Visitation": st["g"] += 1; st["t"].append(s.turn)
            return super().resolve(name, x, from_bf)
    for k in range(10000):
        p = dict(POLICY); p.update(pol); G(d, PROFILES["bracket2"], random.Random(1_000_003 * (k + 1)), p).run()
    print(pol or "normal", "cast in", st["g"] / 100, "% of games, avg turn", round(sum(st["t"]) / len(st["t"]), 1), "angels per cast", round(st["ang"] / st["g"], 1))
