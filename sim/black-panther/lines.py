from run_bp import *
d = deck()
V = {"baseline (current policy)": (d, {}),
     "cmdr: wait for protection": (d, {"cmd": "protected"}),
     "cmdr: not before T4": (d, {"cmd": "t4"}),
     "no artifact-first priority": (d, {"art_first": False}),
     "ignore monarch when attacking": (d, {"monarch_target": False}),
     "attack with everything": (d, {"attack": "all"}),
     "don't hold Heroic mana": (d, {"hold_heroic": False}),
     "Stampede early (3+ attackers)": (d, {"stampede": "early"}),
     "never Coup for X>=5": (d, {"coup_wipe": False}),
     "gear on best body, not T'Challa": (d, {"equip_on": "best"}),
     "cast Don't Move": (d, {"dont_move": True}),
     "strict mulligans": (d, {"mull": "strict"}),
     "Aladdin's Ring early": (d, {"ring_first": True}),
}
if __name__ == "__main__":
    for prof in ("bracket2", "bracket3"):
        table(run_many(V, prof, 10000), prof + " — 10,000 games per line, same shuffles")
