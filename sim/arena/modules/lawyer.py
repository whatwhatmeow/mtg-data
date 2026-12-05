"""Lawyer deck (vault: lawyer-kynaios-tiro, Kynaios and Tiro of Meletis): pillow fort + alt wins.

The plan: make attacking her expensive (Ghostly Prison, Propaganda, Sphere of Safety, Windborn Muse,
Baird), slow the table (Rule of Law, Grand Arbiter, Narset), gain life and win with Approach of the
Second Sun, Felidar Sovereign, Azor's Elocutors, or steal everyone's creatures with Insurrection.
Shared pillow-fort and stax pieces live here so any deck that runs them gets them.
"""
import engine
from engine import HOOKS
from modules.jace import strip

H = HOOKS


def _flag_add(p, flag, key, val):
    p.flags.setdefault(flag, {})[key] = val


def _flag_del(p, flag, key):
    p.flags.get(flag, {}).pop(key, None)


def steal(g, p, y, until_eot=False):
    """Gain control of permanent y (untapped, can attack this turn if until_eot)."""
    o = y.ctrl
    if y not in o.bf or o is p:
        return
    o.bf.remove(y)
    y.ctrl = p
    p.bf.append(y)
    if until_eot:
        y.tapped, y.sick = False, False

        def back(y=y, o=o):
            if y in p.bf and not o.lost:
                p.bf.remove(y)
                y.ctrl = o
                o.bf.append(y)
        g.delayed.append(back)


# ---------------- pillow fort: attack taxes ----------------
def tax_piece(amount):
    def static(g, p, y):
        _flag_add(p, "atk_tax", id(y), (lambda g, d: amount) if not callable(amount) else amount)

    def leaves(g, p, y, to):
        _flag_del(p, "atk_tax", id(y))
    return dict(static=static, leaves=leaves)


for n in ("Ghostly Prison", "Propaganda", "Windborn Muse", "Archangel of Tithes", "Norn's Annex"):
    H[n] = tax_piece(2)
H["Baird, Steward of Argive"] = tax_piece(1)
H["Sphere of Safety"] = tax_piece(lambda g, d: sum("Enchantment" in y.card.types for y in d.bf))


# ---------------- stax ----------------
def rule_static(g, p, y):
    p.flags["spell_cap_all"] = 1
    y.tags["threat"] = 3


def rule_leaves(g, p, y, to):
    if not any(z.name in ("Rule of Law", "Eidolon of Rhetoric", "Archon of Emeria") for z in p.bf if z is not y):
        p.flags.pop("spell_cap_all", None)


for n in ("Rule of Law", "Eidolon of Rhetoric", "Archon of Emeria"):
    H[n] = dict(static=rule_static, leaves=rule_leaves)


def arbiter_static(g, p, y):
    _flag_add(p, "opp_tax", id(y), lambda g, q, c: 1)
    _flag_add(p, "discount", id(y), lambda g, q, c: (1 if c.cost.get("W") else 0) + (1 if c.cost.get("U") else 0))
    y.tags["threat"] = 3


def arbiter_leaves(g, p, y, to):
    _flag_del(p, "opp_tax", id(y))
    _flag_del(p, "discount", id(y))


H["Grand Arbiter Augustin IV"] = dict(static=arbiter_static, leaves=arbiter_leaves)


def narset_static(g, p, y):
    p.flags["draw_cap_opp"] = 1


def narset_leaves(g, p, y, to):
    if not any(z.name == y.name for z in p.bf if z is not y):
        p.flags.pop("draw_cap_opp", None)


def narset_pw(g, p, y):
    if y.loyalty < 3:
        return
    y.loyalty -= 2
    top = p.library[-4:]
    pick = next((c for c in reversed(top) if not c.land and "Creature" not in c.types), None)
    for c in top:
        p.library.remove(c)
    if pick:
        top.remove(pick)
        p.hand.append(pick)
    p.library[:0] = top
    g.log(f"{p} Narset -2: {pick.name if pick else 'nothing'}")


strip("Narset, Parter of Veils", "pw")
H["Narset, Parter of Veils"] = dict(static=narset_static, leaves=narset_leaves, pw=narset_pw)


# ---------------- alternate wins ----------------
def approach(g, p, c, x):
    if p.flags.get("approach"):
        g.win(p, "Approach of the Second Sun")
        return
    g.gain(p, 7)
    p.flags["approach"] = 1
    p.library.insert(max(0, len(p.library) - 6), c)  # seventh from the top
    g.log(f"{p} Approach #1: 7th from top")
    return "nogy"


def approach_want(g, p, c):
    c.imp = 8  # opponents spend counters on it
    return 30 if p.flags.get("approach") else 7


H["Approach of the Second Sun"] = dict(cast=approach, want=approach_want)
strip("Approach of the Second Sun", "cast")


def felidar_upkeep(g, p, y):
    if p.life >= 40:
        g.win(p, "Felidar Sovereign")


def felidar_static(g, p, y):
    y.tags["threat"] = 5


H["Felidar Sovereign"] = dict(upkeep=felidar_upkeep, static=felidar_static)


def elocutors_upkeep(g, p, y):
    last = y.tags.get("life", p.life)
    if p.life < last:  # took damage since last upkeep (life loss counted too)
        y.tags["filibuster"] = max(0, y.tags.get("filibuster", 0) - 1)
    y.tags["filibuster"] = y.tags.get("filibuster", 0) + 1
    y.tags["life"] = p.life
    y.tags["threat"] = 3 + 2 * y.tags["filibuster"]
    if y.tags["filibuster"] >= 5:
        g.win(p, "Azor's Elocutors")


def elocutors_static(g, p, y):
    y.tags["life"] = p.life
    y.tags["cant_attack"] = True  # it stays home: damage to her costs counters
    y.tags["threat"] = 4


H["Azor's Elocutors"] = dict(upkeep=elocutors_upkeep, static=elocutors_static)


# ---------------- Insurrection / Expropriate ----------------
def _insurrection_power(g, p):
    return sum(y.P for q in g.alive() for y in q.creatures() if "defender" not in y.kw)


def insurrection(g, p, c, x):
    lead = min(p.opponents(), key=lambda o: o.life - o.attack_tax() * 3, default=None)
    for o in p.opponents():
        for y in list(o.creatures()):
            steal(g, p, y, until_eot=True)
    for y in p.creatures():
        y.tapped, y.sick = False, False
    p.flags["focus"] = lead
    g.delayed.append(lambda: p.flags.pop("focus", None))
    g.log(f"{p} INSURRECTION: {len(p.creatures())} creatures, focus {lead}")


def insurrection_want(g, p, c):
    if g.active is not p:
        return -1
    pw = _insurrection_power(g, p)
    low = min((o.life for o in p.opponents()), default=99)
    if pw >= low:
        return 25
    return 6 if pw >= 25 else -1


H["Insurrection"] = dict(cast=insurrection, want=insurrection_want)


def expropriate(g, p, c, x):
    g.extra_turns.append(p)  # her own vote: time
    for o in p.opponents():  # opponents vote money: she takes their best permanent
        perms = [y for y in o.bf if not y.card.land]
        if perms:
            steal(g, p, max(perms, key=g.threat))
    p.exile.append(c)
    return "nogy"


H["Expropriate"] = dict(cast=expropriate)


# ---------------- other cards ----------------
def kt_end(g, p, y):
    g.draw(p)
    land = next((c for c in p.hand if c.land), None)
    if land:
        p.hand.remove(land)
        g.enter(p, land)
    for o in p.opponents():
        ol = next((c for c in o.hand if c.land), None)
        if ol:
            o.hand.remove(ol)
            g.enter(o, ol)
        else:
            g.draw(o)


strip("Kynaios and Tiro of Meletis", "end")
H["Kynaios and Tiro of Meletis"] = dict(end=kt_end)


def ivory_upkeep(g, p, y):
    g.gain(p, max(0, len(p.hand) - 4))


strip("Ivory Tower", "upkeep")
H["Ivory Tower"] = dict(upkeep=ivory_upkeep)


def rift(g, p, c, x):
    if p.can_pay({"gen": 5, "X": False}):
        p.pay({"gen": 5, "X": False})
        n = 0
        for o in p.opponents():
            for y in [y for y in o.bf if not y.card.land]:
                g.leave(y, "hand")
                n += 1
        g.log(f"{p} overloads Cyclonic Rift: {n} permanents")
    else:
        g.do_removal(p, dict(mode="bounce", what="nonland permanent"))


def rift_want(g, p, c):
    if p.can_pay(dict(c.cost, gen=c.cost["gen"] + 5)):
        opp = sum(g.threat(y) for o in p.opponents() for y in o.bf if not y.card.land)
        return 9 if opp >= 25 else -1
    return -1


strip("Cyclonic Rift", "cast")
H["Cyclonic Rift"] = dict(cast=rift, want=rift_want)


def austere(g, p, c, x):
    def val(test):
        return sum(g.threat(y) * (1 if y.ctrl is not p else -1.2) for q in g.alive() for y in q.bf if not y.card.land and test(y))
    modes = {
        "artifacts": lambda y: "Artifact" in y.card.types,
        "enchantments": lambda y: "Enchantment" in y.card.types,
        "small": lambda y: y.creature and y.card.cmc <= 3,
        "big": lambda y: y.creature and y.card.cmc >= 4,
    }
    pick = sorted(modes, key=lambda m: val(modes[m]), reverse=True)[:2]
    for o in g.alive():
        g.respond(o, "wipe", dict(by=p, q={}))
    for q in g.alive():
        for y in list(q.bf):
            if not y.card.land and any(modes[m](y) for m in pick):
                g.destroy(y)
    g.log(f"{p} Austere Command: {pick}")


strip("Austere Command", "cast")
H["Austere Command"] = dict(cast=austere)


def stock_up(g, p, c, x):
    g.draw(p, 2)


H["Stock Up"] = dict(cast=stock_up)


def gwafa_activate(g, p, y):
    if y.tapped or y.sick or not p.can_pay({"W": 1, "U": 1, "gen": 0, "X": False}):
        return False
    cands = [z for o in p.opponents() for z in o.creatures() if not z.tags.get("cant_attack") and "hexproof" not in z.kw]
    if not cands:
        return False
    t = max(cands, key=g.threat)
    if g.threat(t) < 5:
        return False
    p.pay({"W": 1, "U": 1, "gen": 0, "X": False})
    y.tapped = True
    t.tags["cant_attack"] = t.tags["cant_block"] = True
    g.draw(t.ctrl)
    g.log(f"{p} bribes {t}")
    return True


strip("Gwafa Hazid, Profiteer", "act")
H["Gwafa Hazid, Profiteer"] = dict(activate=gwafa_activate)


def luke_upkeep(g, p, y):  # treasure at beginning of combat; upkeep is close enough
    g.enter(p, engine._treasure(), token=True)


strip("Luke Cage, Hero for Hire", "static")
H["Luke Cage, Hero for Hire"] = dict(upkeep=luke_upkeep)
strip("Mangara, the Diplomat", "static", "attack")  # the parser read its draw triggers as always-on
