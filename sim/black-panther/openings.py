from run_bp import *
from bpsim import Game, POLICY, CARDS, CMDR
import collections
d = deck()
class G(Game):
    def __init__(s, *a):
        super().__init__(*a); s.f = {}
    def cast(s, name, x=0):
        d_ = CARDS[name]
        if d_["art"] and d_["mv"] >= 4 and s.cmdr(): s.f.setdefault("big_art_on_tchalla", s.turn)
        s.f.setdefault("cast:" + name, s.turn)
        super().cast(name, x)
    def end_step(s):
        if s.turn == 5: s.f["monarch_T5"] = s.monarch == "me"
        if s.turn == 4: s.f["mana_T4"] = len(s.lands) + sum(len(CARDS[p.name]["make"]) for p in s.bf if p.kind == "rock")
        cm = s.cmdr()
        if cm and s.turn == 6:
            s.f["tchalla_power_T6"] = s.power(cm)[0]
            s.f["tchalla_evasive_T6"] = bool({"unblockable", "flying"} & s.kw(cm))
        super().end_step()
    def resolve(s, name, x=0, from_bf=False):
        if name == CMDR: s.f.setdefault("tchalla_turn", s.turn)
        super().resolve(name, x, from_bf)
rows = []
for k in range(10000):
    g = G(d, PROFILES["bracket2"], random.Random(1_000_003 * (k + 1)), dict(POLICY))
    t = g.run() or 17
    g.f["win"] = t; g.f["cmdr_kills"] = sum(1 for i in range(3) if g.cdmg[i] >= 21)
    g.f["hand7"] = None
    rows.append(g.f)
def show(label, pred):
    a = [r["win"] for r in rows if pred(r)]; b = [r["win"] for r in rows if not pred(r)]
    if not a or not b: return
    print(f"  {label:48s} yes {len(a)/100:5.1f}% of games avg win {sum(a)/len(a):5.2f} | no avg {sum(b)/len(b):5.2f}")
print("bracket2, 10,000 games, average win turn (17 = no win by turn 16)")
show("T'Challa resolves by turn 3", lambda r: r.get("tchalla_turn", 99) <= 3)
show("4+ MV artifact cast with T'Challa out by T5", lambda r: r.get("big_art_on_tchalla", 99) <= 5)
show("mana sources >= 5 at end of turn 4", lambda r: r.get("mana_T4", 0) >= 5)
show("monarch at end of turn 5", lambda r: r.get("monarch_T5"))
show("T'Challa power >= 8 on turn 6", lambda r: r.get("tchalla_power_T6", 0) >= 8)
show("T'Challa evasive (flying/unblockable) turn 6", lambda r: r.get("tchalla_evasive_T6"))
for c in ["Sol Ring", "Puresteel Paladin", "Divine Visitation", "Helm of the Host", "Whispersilk Cloak",
          "Swiftfoot Boots", "Court of Bounty", "Adaptive Omnitool", "Vibranium Strike Gauntlets", "Zuri, Warrior of Wakanda",
          "W'Kabi, Shield of the Nation", "Shuri, the Black Panther", "Nettlecyst", "Thran Dynamo", "Storm, Queen of Wakanda",
          "Black Panther, Wakandan King", "Okoye, Mighty and Adored", "Steel Seraph", "Captain America's Shield", "Panther Habit"]:
    show(f"{c} cast by turn 5", lambda r, c=c: r.get("cast:" + c, 99) <= 5)
ck = [r["cmdr_kills"] for r in rows if r["win"] <= 16]
print("  games won:", len(ck), " opponents killed by T'Challa commander damage per win:", round(sum(ck) / len(ck), 2))
