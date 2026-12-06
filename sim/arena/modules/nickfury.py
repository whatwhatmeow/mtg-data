"""Nick Fury, Agent of S.H.I.E.L.D. (vault: nick-fury, Andrew's 5-color Heroes deck), and Hero support anywhere.

Nick Fury costs {W}; his power-up ({W}{U}{B}{R}{G}, only {U}{B}{R}{G} the turn he enters) puts two counters on
him and digs seven for a Hero, Equipment or Vehicle to put onto the battlefield, transformed if it's a flip
hero. Each new Nick Fury object can power up again, so the deck blinks him (Ephemerate, Spaceshift, Quantum
Entanglement, S.H.I.E.L.D. Flying Car, Photon, Silver Surfer) and pays with ability-only mana (Karolina Dean,
Shang-Chi; see flip.py). Wonder Man lets each power-up fire twice; Echo copies one.

Hero support (any deck): Director Nick Fury (Hero discount, Hero dig on attack), Captain America Team Leader,
Agent Phil Coulson, Avengers Assemble! (+2/+2 to Heroes), Herald's Horn (set to the deck's most common type),
Raise the Palisade (one-sided bounce), Professor Hulk, Spider-Man Miles Morales, Avengers Quinjet's ETB.
Not modelled: Hyperion's prevention, Vision's free spell, Captain Marvel Apex's counter copying,
Jennifer Walters' no-spells-on-your-turn, Daredevil's top-card play, Captain America Super-Soldier's shield,
Vehicles crewing and attacking.
"""
from collections import Counter

from engine import HOOKS
from modules.jace import strip
from modules.equipment import eot_kw, flag, unflag
from modules.flip import pay_act, transform, TRANSFORM, act_pool
from cards import back_card
import gear as GEAR

H = HOOKS
NICK = "Nick Fury, Agent of S.H.I.E.L.D."
POWER_UP = {"W": 1, "U": 1, "B": 1, "R": 1, "G": 1, "gen": 0, "X": False}


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def is_hero(c):
    return "Hero" in c.subtypes


def powerups_left(p, y):
    cap = 2 if any(z.name == "Wonder Man, Hollywood Hero" for z in p.bf) else 1
    return cap - y.tags.get("powered", 0)


def powerup_cost(y, base):
    """The cost is reduced by his mana cost if he entered this turn."""
    if not y.sick:
        return dict(base)
    c = dict(base)
    for k in "WUBRG":
        c[k] = max(0, c.get(k, 0) - y.card.cost.get(k, 0))
    c["gen"] = max(0, c.get("gen", 0) - y.card.cost.get("gen", 0))
    return c


def dig_value(g, p, c):
    if "Equipment" in c.subtypes:
        return GEAR.card_value(c) + 2
    if "Creature" not in c.types:
        return -1
    v = c.cmc + c.power * 0.3
    b = back_card(c.name, p.ident) if c.name in TRANSFORM else None
    if b is not None:
        v = max(v, 3 + b.power * 0.6 + 2 * len(b.kw))
    return v


def nick_dig(g, p, y):
    y.counters += 2
    top = p.library[-7:]
    for c in top:
        p.library.remove(c)
    hits = [c for c in top if is_hero(c) or "Equipment" in c.subtypes]
    pick = max(hits, key=lambda c: dig_value(g, p, c)) if hits else None
    rest = [c for c in top if c is not pick]
    g.rng.shuffle(rest)
    p.library[:0] = rest
    if pick is not None:
        x = g.enter(p, pick)
        g.log(f"{p}: Nick Fury finds {pick.name}")
        if x in p.bf and pick.name in TRANSFORM:
            transform(g, p, x)


def nick_activate(g, p, y):
    if g.phase not in ("main1", "main2") or powerups_left(p, y) <= 0:
        return False
    if not pay_act(g, p, powerup_cost(y, POWER_UP), keep_reserve=False):
        return False
    y.tags["powered"] = y.tags.get("powered", 0) + 1
    g.log(f"{p} powers up Nick Fury")
    nick_dig(g, p, y)
    echo = next((z for z in p.bf if z.name == "Echo, Perceptive Prodigy" and not z.tapped
                 and (not z.sick or any(s.name == "Shang-Chi, Master of Kung Fu" for s in p.bf))), None)
    if echo is not None and pay_act(g, p, {"gen": 1, "X": False}, keep_reserve=False):
        echo.tapped = True
        g.log(f"{p}: Echo copies the power-up")
        nick_dig(g, p, y)
    return True


def nick_blink_value(g, p, y):
    """A fresh Nick can power up again, cheaply this turn."""
    if powerups_left(p, y) > 0:
        return -1
    after = powerup_cost(type("N", (), {"sick": True, "card": y.card})(), POWER_UP)
    tot = sum(v for k, v in after.items() if k in "WUBRG") + after.get("gen", 0)
    return 8 if p.mana_available() + act_pool(g, p) >= tot + 1 else 1


reg(NICK, activate=nick_activate, activate_first=nick_activate, blink_value=nick_blink_value)


def wonder_activate(g, p, y):
    cost = {"R": 2, "gen": 5, "X": False}
    if g.phase != "main2" or powerups_left(p, y) <= 0:
        return False
    if not pay_act(g, p, powerup_cost(y, cost)):
        return False
    y.tags["powered"] = y.tags.get("powered", 0) + 1
    y.counters += 2
    return True


reg("Wonder Man, Hollywood Hero", activate=wonder_activate)


# ---------------- ability-only mana ----------------
def karolina_upkeep(g, p, y):
    p.flags["act_pool"] = ((g.round, id(g.active)), 5)


reg("Karolina Dean, Runaway", upkeep=karolina_upkeep)


# ---------------- blink cards that need a payment or a delay ----------------
def qe_blink(g, p, y):
    if g.blink_targets(p) and p.can_pay({"W": 1, "gen": 1, "X": False}) and p.mana_available() - 2 >= g.reserve(p):
        p.pay({"W": 1, "gen": 1, "X": False})
        g.blink_best(p, 1)


strip("Quantum Entanglement", "etb")
reg("Quantum Entanglement", etb=qe_blink, end=qe_blink)


# ---------------- Hero support ----------------
def hero_discount(g, p, c):
    return 1 if is_hero(c) and "Creature" in c.types else 0


def director_attack(g, p, y):
    if p.flags.get("_director") == (g.round, id(y)):
        return
    p.flags["_director"] = (g.round, id(y))
    top = p.library[-4:]
    hero = max((c for c in top if is_hero(c)), key=lambda c: c.cmc, default=None)
    for c in top:
        p.library.remove(c)
    if hero is not None:
        p.hand.append(hero)
    rest = [c for c in top if c is not hero]
    g.rng.shuffle(rest)
    p.library[:0] = rest


reg("Director Nick Fury",
    static=lambda g, p, y: (flag(p, "discount", y, hero_discount), flag(p, "on_attack", y, lambda g_, p_, a: director_attack(g_, p_, y))),
    leaves=lambda g, p, y, to: (unflag(p, "discount", y), unflag(p, "on_attack", y)))


def team_leader(g, p, y, x):
    if is_hero(x.card):
        eot_kw(g, x, "vigilance")
        eot_kw(g, x, "haste")
        x.sick = False
        x.counters += 1
        y.counters += 1


reg("Captain America, Team Leader", ally_enters=team_leader)


def coulson(g, p, y):
    if y.sick or g.phase != "main1":
        return False
    others = [z for z in p.creatures() if z is not y and is_hero(z.card)]
    if len(others) < 2:
        return False
    for z in others:
        z.counters += 1
    y.tapped = True
    return True


reg("Agent Phil Coulson", activate=coulson)


def hero_anthem(host):
    return (2, 2) if is_hero(host.card) else (0, 0)


reg("Avengers Assemble!", static=lambda g, p, y: flag(p, "gear_bonus", y, hero_anthem),
    leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y))


def horn_type(p):
    cnt = Counter(t for c in p.library + p.hand for t in c.subtypes if "Creature" in c.types)
    return cnt.most_common(1)[0][0] if cnt else None


def horn_static(g, p, y):
    t = horn_type(p)
    y.tags["horn"] = t
    flag(p, "discount", y, lambda g_, p_, c: 1 if "Creature" in c.types and t in c.subtypes else 0)


def horn_upkeep(g, p, y):
    t = y.tags.get("horn")
    if p.library and "Creature" in p.library[-1].types and t in p.library[-1].subtypes:
        p.hand.append(p.library.pop())


reg("Herald's Horn", static=horn_static, upkeep=horn_upkeep, leaves=lambda g, p, y, to: unflag(p, "discount", y))


def palisade_type(p):
    cnt = Counter(t for z in p.creatures() for t in z.card.subtypes)
    return cnt.most_common(1)[0][0] if cnt else None


def palisade(g, p, c, x):
    t = palisade_type(p)
    for q in g.alive():
        for z in list(q.creatures()):
            if t not in z.card.subtypes:
                g.leave(z, "hand")
    g.log(f"{p} Raises the Palisade ({t})")


def palisade_want(g, p, c):
    t = palisade_type(p)
    theirs = sum(g.threat(z) for o in p.opponents() for z in o.creatures() if t not in z.card.subtypes)
    mine = sum(g.threat(z) for z in p.creatures() if t not in z.card.subtypes)
    return 7 if theirs >= 14 and theirs >= mine * 2 + 6 else -1


reg("Raise the Palisade", cast=palisade, want=palisade_want)
reg("Professor Hulk", hit=lambda g, p, y, o: g.draw(p, max(1, y.P)))


def miles_spidey(g, p, y):
    for z in p.creatures():
        if z is not y:
            z.counters += 1
            eot_kw(g, z, "trample")


reg("Spider-Man, Miles Morales", etb=miles_spidey, attack=miles_spidey)


def quinjet_etb(g, p, y):
    heroes = [c for c in p.hand if is_hero(c) and "Creature" in c.types]
    if heroes:
        c = max(heroes, key=lambda c: c.cmc)
        p.hand.remove(c)
        g.enter(p, c)
    else:
        dead = [c for c in p.gy if is_hero(c) and "Creature" in c.types]
        if dead:
            c = max(dead, key=lambda c: c.cmc)
            p.gy.remove(c)
            p.hand.append(c)


reg("Avengers Quinjet", etb=quinjet_etb)
