"""Teval, the Balanced Scale (vault: teval, the middle kid's Sultai lands-and-graveyard deck), and graveyard
cards for every deck (the engine side, Yard / Game.mill / graveyard land drops, is in engine.py).

Teval: attacking mills three and returns a land from the graveyard tapped; every time cards leave your
graveyard you get a 2/2 Zombie Druid. Teval's Judgment, Kishla Skimmer, Insidious Roots, Syr Konrad and River
Kelpie also pay off cards leaving the graveyard; Sidisi and Syr Konrad pay off milling; Hedge Shredder puts
milled lands onto the battlefield. Ramunap Excavator, Mole Man, Conduit of Worlds and Muldrotha play lands from
the graveyard (Muldrotha also casts one permanent of each type from it each turn); Meren returns a creature each
end step; Aftermath Analyst and Will of the Sultai return all lands; Life from the Loam, Eternal Witness,
Grapple with the Past, Grisly Salvage, Satyr Wayfinder, Ripples of Undeath; Living Death; Lotus Cobra;
Ob Nixilis the Fallen; Overwhelming Stampede; Wight of the Reliquary.
Commanders flagged self_mill (Teval, Muldrotha, Meren, Sidisi) point "target player mills" at themselves.
Not modelled: Conduit of Worlds' cast ability, Tortured Existence, dredge, Insidious Roots' token mana,
Deathrite Shaman's exile, River Kelpie's cast-from-graveyard draw and persist, Syr Konrad's activation.
"""
from engine import HOOKS
from modules.jace import strip
from modules.equipment import eot_kw, flag, unflag
import engine

H = HOOKS
TEVAL = "Teval, the Balanced Scale"


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


for n in (TEVAL, "Muldrotha, the Gravetide", "Meren of Clan Nel Toth", "Sidisi, Brood Tyrant"):
    reg(n, self_mill=True)


def best_land(p, cards):
    lands = [c for c in cards if c.land]
    return max(lands, key=lambda c: (c.tapped_land == 0, len(c.produces), bool(c.effects))) if lands else None


# ---------------- Teval ----------------
def teval_attack(g, p, y):
    g.mill(p, 3)
    c = best_land(p, p.gy)
    if c is not None:
        p.gy.remove(c)
        x = g.enter(p, c)
        x.tapped = True


def zombie_druid(g, p, y, cards):
    g.token(p, "Zombie Druid", 2, 2, types=("Creature",))


strip(TEVAL, "attack", "static")
reg(TEVAL, attack=teval_attack, gy_leave=zombie_druid)


def judgment(g, p, y, cards):
    used = y.tags.get("tj") if y.tags.get("tj_round") == (g.round, id(g.active)) else set()
    y.tags["tj_round"] = (g.round, id(g.active))
    for m in ("draw", "token", "treasure"):
        if m not in used:
            used.add(m)
            y.tags["tj"] = used
            if m == "draw":
                g.draw(p)
            elif m == "token":
                g.token(p, "Zombie Druid", 2, 2)
            else:
                g.enter(p, engine._treasure(), token=True)
            return


strip("Teval's Judgment", "static")
reg("Teval's Judgment", gy_leave=judgment)


def kishla(g, p, y, cards):
    if p is g.active and y.tags.get("drew") != g.round:
        y.tags["drew"] = g.round
        g.draw(p)


strip("Kishla Skimmer", "static")
reg("Kishla Skimmer", gy_leave=kishla)


def roots(g, p, y, cards):
    if any("Creature" in c.types for c in cards):
        g.token(p, "Plant", 0, 1)
        for z in p.creatures():
            if z.name == "Plant":
                z.counters += 1


strip("Insidious Roots", "static")
reg("Insidious Roots", gy_leave=roots)


def konrad_ping(g, p, n):
    for o in p.opponents():
        g.lose_life(o, n)
    g.check()


reg("Syr Konrad, the Grim",
    gy_leave=lambda g, p, y, cards: konrad_ping(g, p, sum("Creature" in c.types for c in cards)),
    milled=lambda g, q, y, who, cards: konrad_ping(g, q, sum("Creature" in c.types for c in cards)))


def kelpie(g, p, y, cards):
    if p is g.active and any(c.permanent for c in cards):
        g.draw(p)


strip("River Kelpie", "static")
reg("River Kelpie", gy_leave=kelpie)


def sidisi_milled(g, q, y, who, cards):
    if who is q and any("Creature" in c.types for c in cards):
        g.token(q, "Zombie", 2, 2)


strip("Sidisi, Brood Tyrant", "static")
reg("Sidisi, Brood Tyrant", milled=sidisi_milled)


def shredder_milled(g, q, y, who, cards):
    if who is q:
        for c in [c for c in cards if c.land]:
            list.remove(q.gy, c)
            x = g.enter(q, c)
            x.tapped = True
        if any(c.land for c in cards):
            g.gy_left(q, [c for c in cards if c.land])


reg("Hedge Shredder", milled=shredder_milled)


# ---------------- lands from the graveyard ----------------
def gy_lands_on(g, p, y):
    p.flags["gy_lands"] = p.flags.get("gy_lands", 0) + 1


def gy_lands_off(g, p, y, to):
    p.flags["gy_lands"] = p.flags.get("gy_lands", 1) - 1
    if p.flags["gy_lands"] <= 0:
        p.flags.pop("gy_lands")


for n in ("Ramunap Excavator", "Mole Man, Moloid Master", "Conduit of Worlds", "Crucible of Worlds"):
    reg(n, static=gy_lands_on, leaves=gy_lands_off)


def muldrotha_activate(g, p, y):
    if g.phase not in ("main1", "main2"):
        return False
    used = (y.tags.get("mul") or set()) if y.tags.get("mul_round") == g.round else set()
    y.tags["mul_round"] = g.round
    y.tags["mul"] = used
    for t in ("Creature", "Artifact", "Enchantment", "Planeswalker"):
        if t in used:
            continue
        cands = [c for c in p.gy if t in c.types and not c.land and p.can_pay(p.total_cost(c))
                 and p.mana_available() - c.cmc >= g.reserve(p)]
        if not cands:
            continue
        c = max(cands, key=lambda c: (c.cmc, g.want(p, c)))
        if g.want(p, c) <= 0:
            continue
        used.add(t)
        y.tags["mul"] = used
        p.gy.remove(c)
        g.log(f"{p} casts {c.name} from the graveyard (Muldrotha)")
        g.cast(p, c, from_zone="gy")
        return True
    return False


reg("Muldrotha, the Gravetide", static=gy_lands_on, leaves=gy_lands_off, activate=muldrotha_activate)


def meren_dies(g, p, y, x):
    if x is not y:
        p.flags["experience"] = p.flags.get("experience", 0) + 1


def meren_end(g, p, y):
    cr = [c for c in p.gy if "Creature" in c.types]
    if not cr:
        return
    exp = p.flags.get("experience", 0)
    fits = [c for c in cr if c.cmc <= exp]
    if fits:
        c = max(fits, key=lambda c: c.cmc)
        p.gy.remove(c)
        g.enter(p, c)
    else:
        c = max(cr, key=lambda c: c.cmc)
        p.gy.remove(c)
        p.hand.append(c)


reg("Meren of Clan Nel Toth", dies=meren_dies, end=meren_end)


# ---------------- returning lands and cards ----------------
def all_lands_back(g, p):
    lands = [c for c in p.gy if c.land]
    for c in p.gy.take(lands):
        x = g.enter(p, c)
        x.tapped = True
    return len(lands)


def analyst_activate(g, p, y):
    cost = {"gen": 3, "G": 1, "X": False}
    if sum(c.land for c in p.gy) < 3 or not p.can_pay(cost) or p.mana_available() - 4 < g.reserve(p):
        return False
    p.pay(cost)
    g.leave(y, "gy")
    g.log(f"{p}: Aftermath Analyst returns {all_lands_back(g, p)} lands")
    return True


reg("Aftermath Analyst", activate=analyst_activate)


def will_of_sultai(g, p, c, x):
    both = any(z.is_commander for z in p.bf)
    g.mill(p, 3)
    all_lands_back(g, p)
    if both and p.creatures():
        t = max(p.creatures(), key=lambda z: (z.is_commander, "flying" in z.kw, z.P))
        t.counters += len(p.lands())
        eot_kw(g, t, "trample")


strip("Will of the Sultai", "cast")
reg("Will of the Sultai", cast=will_of_sultai, want=lambda g, p, c: 7 if sum(k.land for k in p.gy) >= 2 or p.creatures() else 3)


def loam(g, p, c, x):
    lands = sorted([k for k in p.gy if k.land], key=lambda k: -len(k.produces))[:3]
    for k in p.gy.take(lands):
        p.hand.append(k)


reg("Life from the Loam", cast=loam, want=lambda g, p, c: 5 if sum(k.land for k in p.gy) >= 2 else -1)


def witness(g, p, y):
    if p.gy:
        c = max(p.gy, key=lambda c: (not c.land, c.cmc if c.cmc <= p.mana_available() + 3 else 0))
        p.gy.remove(c)
        p.hand.append(c)


reg("Eternal Witness", etb=witness)


def grapple(g, p, c, x):
    g.mill(p, 3)
    cr = [k for k in p.gy if "Creature" in k.types or k.land]
    if cr:
        k = max(cr, key=lambda k: ("Creature" in k.types and not any(z.land for z in p.hand), k.cmc))
        p.gy.remove(k)
        p.hand.append(k)


strip("Grapple with the Past", "cast")
reg("Grapple with the Past", cast=grapple)


def look_and_bin(g, p, n, keep):
    """Top n: the best card that `keep` allows goes to hand, the rest to the graveyard (milled)."""
    top = p.library[-n:]
    del p.library[-n:]
    ok = [c for c in top if keep(c)]
    pick = max(ok, key=lambda c: (c.land and not any(k.land for k in p.hand), c.cmc)) if ok else None
    if pick is not None:
        p.hand.append(pick)
    rest = [c for c in top if c is not pick]
    p.library += rest  # put back on top for one moment, then mill them so mill payoffs see them
    g.mill(p, len(rest))


reg("Satyr Wayfinder", etb=lambda g, p, y: look_and_bin(g, p, 4, lambda c: c.land))
reg("Grisly Salvage", cast=lambda g, p, c, x: look_and_bin(g, p, 5, lambda c: c.land or "Creature" in c.types),
    want=lambda g, p, c: 4)


def ripples(g, p, y):
    got = g.mill(p, 3)
    if got and p.life > 15 and p.can_pay({"gen": 1, "X": False}):
        c = max(got, key=lambda c: (not c.land, c.cmc))
        if c in p.gy:
            p.pay({"gen": 1, "X": False})
            g.lose_life(p, 3)
            p.gy.remove(c)
            p.hand.append(c)


strip("Ripples of Undeath", "static")
reg("Ripples of Undeath", upkeep=ripples)


def living_death(g, p, c, x):
    back = {}
    for q in g.alive():
        back[q] = q.gy.take([k for k in q.gy if "Creature" in k.types])
    for q in g.alive():
        for z in list(q.creatures()):
            g.leave(z, "gy")
    for q, cards in back.items():
        for k in cards:
            g.enter(q, k)


def living_death_want(g, p, c):
    def val(q):
        return sum(k.cmc for k in q.gy if "Creature" in k.types) - sum(z.card.cmc + z.counters for z in q.creatures() if not z.token)
    mine = val(p)
    best_opp = max((val(o) for o in p.opponents()), default=0)
    return 8 if mine >= 10 and mine >= best_opp + 6 else -1


reg("Living Death", cast=living_death, want=living_death_want)


# ---------------- landfall and pump ----------------
def cobra(g, p, y, land):
    if p is g.active:
        p.mana_bonus += 1


reg("Lotus Cobra", landfall=cobra)


def ob_fallen(g, p, y, land):
    o = g.leader(p)
    if o is not None:
        g.lose_life(o, 3)
        y.counters += 3
        g.check()


reg("Ob Nixilis, the Fallen", landfall=ob_fallen)


def stampede(g, p, c, x):
    cs = p.creatures()
    if not cs:
        return
    n = max(z.P for z in cs)
    for z in cs:
        z.eot_pump = (z.eot_pump[0] + n, z.eot_pump[1] + n)
        eot_kw(g, z, "trample")


def stampede_want(g, p, c):
    if g.phase != "main1":
        return -1
    ready = [z for z in p.creatures() if not z.sick or "haste" in z.kw]
    return 8 if len(ready) >= 4 else -1


reg("Overwhelming Stampede", cast=stampede, want=stampede_want)


def wight_bonus_for(y):
    def fn(host):
        if host is y:
            n = sum("Creature" in c.types for c in y.ctrl.gy)
            return n, n
        return 0, 0
    return fn


reg("Wight of the Reliquary", static=lambda g, p, y: flag(p, "gear_bonus", y, wight_bonus_for(y)),
    leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y))
