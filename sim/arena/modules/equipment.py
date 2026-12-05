"""Equipment and Aura payoffs (Cloud, Winter Soldier, Man-At-Arms/Bruenor, Captain America, Black Panther,
and anyone else who runs them). The Equipment and Auras themselves are generic: gear.py reads them.

Here: cards that care about gear. Cost cutters (Puresteel Paladin, Bruenor's free equip, Cid, Danitha
Capashen, Dwarven Mauler), card draw (Sram, Puresteel, The Mighty Thor, Danitha Sword of Hope, Akiri,
Wyleth, Cloud, SP//dr, Araña), free attaching (Cloud, Captain America's Catch, Brass Squire, Armored Skyhunter,
Captain America Liberator's tutor), power (Bruenor, Winter Soldier, Patriot, Dwalin's hone counters,
Reyav and War Machine's double strike), Captain America's Throw, Iron Hills Blacksmith's Axe, Barret's
Rebels and damage, Swordsman's connive, Vorpal Sword's win.
Not modelled: Fighter Class levels, Zack Fair, Yuffie, Red XIII's team keywords, Sephiroth, Ronin's
mana and sacrifice, Armory Automaton, Origin of Captain America's Sturdy Shield, Akiri's unattach.
"""
from engine import HOOKS
import gear as GEAR
from cards import Card

H = HOOKS


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def flag(p, kind, y, fn):
    p.flags.setdefault(kind, {})[id(y)] = fn


def unflag(p, kind, y):
    p.flags.get(kind, {}).pop(id(y), None)


def flagged(*kinds):
    """static/leaves pair that registers per-permanent player flags."""
    def static(g, p, y, fns=None):
        for k, fn in fns.items():
            flag(p, k, y, fn)

    def make(fns):
        return dict(static=lambda g, p, y: static(g, p, y, fns),
                    leaves=lambda g, p, y, to: [unflag(p, k, y) for k in fns])
    return make


def is_gear(c):
    return "Equipment" in c.subtypes or "Aura" in c.subtypes


def free_attach(g, p, host=None, eqs=None):
    """Attach the best unattached Equipment (to host, or its best host) at no cost."""
    eqs = [e for e in (eqs if eqs is not None else p.bf)
           if GEAR.gear_of(e) and GEAR.gear_of(e)["kind"] == "eq" and not e.creature and (e.on is None or e.on not in p.bf)]
    best = None
    for e in eqs:
        hs = [host] if host is not None else p.creatures()
        for h in hs:
            if h in p.bf and GEAR.legal(h, e):
                v = GEAR.value(g, p, e, h)
                if best is None or v > best[0]:
                    best = (v, e, h)
    if best and best[0] > 0:
        GEAR.attach(g, best[1], best[2])
        return True
    return False


def draw_on_gear_enter(g, p, y, eq):
    g.draw(p)


def eot_kw(g, y, k):
    """Give y keyword k until end of turn (undone in the end step unless it has k on its own or from gear)."""
    if k in y.kw:
        return
    y.kw.add(k)

    def undo():
        if k not in y.card.kw and k not in y.tags.get("gkw", set()):
            y.kw.discard(k)
    g.delayed.append(undo)


def modified(y):
    return bool(y.gear) or y.counters > 0


# ---------------- cost cutters ----------------
def puresteel_cost(g, p, eq, host, cost):
    if sum("Artifact" in z.card.types for z in p.bf) >= 3:
        return {"gen": 0, "X": False}
    return cost


reg("Puresteel Paladin", gear_enter=draw_on_gear_enter,
    **flagged()({"equip_cost": puresteel_cost}))


def bruenor_cost(g, p, eq, host, cost):
    return {"gen": 0, "X": False} if p.flags.get("_bruenor") != (g.round, id(p)) else cost


def bruenor_used(g, p, eq, host):
    p.flags["_bruenor"] = (g.round, id(p))


def bruenor_bonus(host):
    return 2 * sum("Equipment" in e.card.subtypes for e in host.gear), 0


reg("Bruenor Battlehammer", **flagged()({"equip_cost": bruenor_cost, "on_equip": bruenor_used, "gear_bonus": bruenor_bonus}))


def gear_discount(n, auras=False):
    def fn(g, p, c):
        return n if ("Equipment" in c.subtypes or (auras and "Aura" in c.subtypes)) else 0
    return fn


reg("Cid, Freeflier Pilot", **flagged()({"discount": gear_discount(1)}))
reg("Danitha Capashen, Paragon", **flagged()({"discount": gear_discount(1, auras=True)}))


def mauler_cost(g, p, eq, host, cost):
    if host.name == "Dwarven Mauler":
        return dict(cost, gen=max(0, cost["gen"] - 2))
    return cost


reg("Dwarven Mauler", **flagged()({"equip_cost": mauler_cost}))


# ---------------- card draw ----------------
def sram_cast(g, p, y, c):
    if is_gear(c) or "Vehicle" in c.subtypes:
        g.draw(p)


reg("Sram, Senior Edificer", spellcast=sram_cast)
reg("The Mighty Thor, Jane Foster", gear_enter=draw_on_gear_enter)


def danitha_cast(g, p, y, c):
    if "Equipment" in c.subtypes and y.tags.get("drew") != g.round:
        y.tags["drew"] = g.round
        g.draw(p)


reg("Danitha, Sword of Hope", spellcast=danitha_cast)


def akiri_attack(g, p, y):
    if y.gear and p.flags.get("_akiri") != g.round:
        p.flags["_akiri"] = g.round
        g.draw(p)


reg("Akiri, Fearless Voyager", **flagged()({"on_attack": akiri_attack}))
reg("Wyleth, Soul of Steel", attack=lambda g, p, y: g.draw(p, len(y.gear)))


def modified_hit_draw(g, p, y, o, n):
    if modified(y):
        g.draw(p)


reg("SP//dr, Piloted by Peni", **flagged()({"on_hit": modified_hit_draw}))
reg("Araña, Heart of the Spider", **flagged()({"on_hit": modified_hit_draw}))


# ---------------- Cloud ----------------
def cloud_etb(g, p, y):
    free_attach(g, p, host=y)


def cloud_attack(g, p, y):
    n = sum(1 for z in g.attackers if z in p.bf and z.gear)
    if n:
        g.draw(p, n)
    if y.P >= 7:
        for _ in range(2):
            g.enter(p, __import__("engine")._treasure(), token=True)


reg("Cloud, Ex-SOLDIER", etb=cloud_etb, attack=cloud_attack)


# ---------------- Captain America ----------------
def cap_catch(g, p, y):
    free_attach(g, p, host=y)


def cap_throw(g, p, y):
    """{3}, unattach an Equipment from Cap: damage equal to its mana value (end step, after combat;
    the Catch puts it back on him next combat)."""
    if not y.gear:
        return False
    if p.mana_available() - 3 < g.reserve(p) or not p.can_pay({"gen": 3, "X": False}):
        return False
    eq = max(y.gear, key=lambda e: e.card.cmc)
    n = eq.card.cmc
    if n < 2:
        return False
    cands = [z for o in p.opponents() for z in o.creatures()
             if z.T - z.dmg <= n and not z.indestructible and "hexproof" not in z.kw and "shroud" not in z.kw]
    p.pay({"gen": 3, "X": False})
    GEAR.detach(g, eq)
    if cands:
        z = max(cands, key=g.threat)
        g.damage(z, n)
        g.log(f"{p}: Captain America throws {eq.name} at {z}")
    else:
        o = g.leader(p)
        if o:
            g.lose_life(o, n)
            g.log(f"{p}: Captain America throws {eq.name} at {o} for {n}")
    g.check()
    return True


reg("Captain America, First Avenger", combat_start=cap_catch, end=cap_throw)


def liberator_etb(g, p, y):
    eqs = [c for c in p.library if "Equipment" in c.subtypes and c.cmc <= 3]
    if eqs:
        c = max(eqs, key=GEAR.card_value)
        p.library.remove(c)
        g.rng.shuffle(p.library)
        g.enter(p, c)


def liberator_attack(g, p, y):
    n = sum("Equipment" in e.card.subtypes for e in y.gear)
    if n:
        g.token(p, "Soldier", 1, 1, (), n)


reg("Captain America, Liberator", etb=liberator_etb, attack=liberator_attack)


def skyhunter_attack(g, p, y):
    top = p.library[-6:]
    hit = [c for c in top if is_gear(c) and not ("Aura" in c.subtypes and not c.gear)]
    for c in top:
        p.library.remove(c)
    pick = max(hit, key=GEAR.card_value) if hit else None
    rest = [c for c in top if c is not pick]
    g.rng.shuffle(rest)
    p.library[:0] = rest
    if pick:
        x = g.enter(p, pick)
        if x in p.bf and GEAR.gear_of(x) and GEAR.gear_of(x)["kind"] == "eq" and x.on is None:
            free_attach(g, p, eqs=[x])


reg("Armored Skyhunter", attack=skyhunter_attack)


def squire_activate(g, p, y):
    if y.sick or y.tapped:
        return False
    if g.phase != "main1":
        return False
    loose = [e for e in p.bf if GEAR.gear_of(e) and GEAR.gear_of(e)["kind"] == "eq" and e.on is None and not e.creature]
    if not loose:
        return False
    if free_attach(g, p, eqs=loose):
        y.tapped = True
        return True
    return False


reg("Brass Squire", activate=squire_activate)


# ---------------- power ----------------
def ws_bonus(host):
    if host.name == "Winter Soldier, Icy Assassin":
        return 2 * sum("Equipment" in e.card.subtypes for e in host.gear), 0
    return 0, 0


reg("Winter Soldier, Icy Assassin", **flagged()({"gear_bonus": ws_bonus}))


def patriot_bonus_for(y):
    def fn(host):
        if host is not y and y in y.ctrl.bf and y.gear:
            return 1, 0
        return 0, 0
    return fn


def patriot_static(g, p, y):
    flag(p, "gear_bonus", y, patriot_bonus_for(y))


reg("Patriot, Young Avenger", static=patriot_static, leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y))


def dwalin(g, p, y):
    for e in p.bf:
        if "Equipment" in e.card.subtypes:
            e.counters += 1


reg("Dwalin, Weaponmaster", etb=dwalin, attack=dwalin)


def reyav_attack(g, p, y):
    if y.gear:
        eot_kw(g, y, "double strike")


reg("Reyav, Master Smith", **flagged()({"on_attack": reyav_attack}))


def war_machine(g, p, y):
    for z in g.attackers:
        if z in p.bf and modified(z):
            eot_kw(g, z, "double strike")


reg("War Machine, Avenging Arsenal", attack=war_machine)


def swordsman_attack(g, p, y):
    if y.gear:
        g.draw(p)
        d = g.choose_discard(p, 1)
        if d and not d[0].land:
            y.counters += 1
        g.discard(p, d)


reg("Swordsman, Sharp Scoundrel", **flagged()({"on_attack": swordsman_attack}))


# ---------------- tokens and damage ----------------
AXE = Card(name="Axe", cost={"gen": 0, "X": False}, cmc=0, types={"Artifact"}, subtypes={"Equipment"},
           gear={"kind": "eq", "pt": [1, 0], "scale": [], "kw": set(), "kw_leg": set(), "lose_kw": set(),
                 "equip": [({"gen": 2, "X": False}, None, 0)], "hit": [], "atk": [], "flags": set()})
reg("Iron Hills Blacksmith", etb=lambda g, p, y: g.enter(p, AXE, token=True))
reg("Barret, Avalanche Leader", gear_enter=lambda g, p, y, eq: g.token(p, "Rebel", 2, 2))


def barret_wallace(g, p, y):
    n = sum(1 for z in p.creatures() if z.gear)
    t = y.tags.get("atk_target")
    o = t if t is not None and not hasattr(t, "card") else None
    if n and o is not None:
        g.lose_life(o, n)


reg("Barret Wallace", attack=barret_wallace)


# ---------------- Vorpal Sword ----------------
def vorpal_activate(g, p, y):
    """{5}{B}{B}{B} before combat when the equipped creature is likely to connect."""
    h = y.on
    if g.phase != "main1" or h is None or h not in p.bf or y.tags.get("vorpal_on") == g.round:
        return False
    if h.sick and "haste" not in h.kw:
        return False
    cost = {"gen": 5, "B": 3, "X": False}
    if not p.can_pay(cost):
        return False
    evasive = "unblockable" in h.kw or ("flying" in h.kw and not any(
        {"flying", "reach"} & b.kw for o in p.opponents() for b in o.creatures() if not b.tapped))
    open_ = any(not any(not b.tapped for b in o.creatures()) for o in p.opponents())
    if not (evasive or open_):
        return False
    p.pay(cost)
    y.tags["vorpal_on"] = g.round
    h.tags["threat"] = h.tags.get("threat", 0) + 20
    g.log(f"{p}: Vorpal Sword is live on {h}")
    return True


reg("Vorpal Sword", activate=vorpal_activate)
