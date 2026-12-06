"""The Scarab God (vault: scarab-god, Andrew's "Lock & Loot" discard + mill deck), and discard / mill / theft cards
for every deck. Graveyard plumbing (mill, cards leaving graveyards) is in engine.py; landfall mill (Hedron/Ruin
Crab), Glimpse, Millstone and Maddening Cacophony are read by the parser.

The Scarab God: each upkeep every opponent loses 1 per Zombie you control; {2}{U}{B} exiles a creature card from
any graveyard and makes a 4/4 Zombie token copy of it (with its ETB); when he dies he comes back to hand at the
next end step. Mill aims at the opponent with the smallest library (mill_focus).
Discard locks: Necrogen Mists, Bottomless Pit, Black Vise, The Rack, Skullcage, Cursed Rack, Liliana's Caress,
Raiders' Wake, Painful Quandary, Burglar Rat, Hymn to Tourach, Mind Twist, Shredder's Revenge, Kitesail
Freebooter and Brain Maggot (hold a card until they leave), both Tinybones. Mill: Traumatize, Tasha's Hideous
Laughter, Fraying Sanity, Phenax (creatures tap to mill by toughness), Szadek, Geth, Captain N'ghathrod's end
step, Breach the Multiverse. Theft and reanimation: Grave Betrayal, Rise of the Dread Marn, Grim Discovery.
Also Massacre Girl, Sheoldred's Edict, Gul Dukat.
Not modelled: scry, Horror menace and mill on damage, Shadow of the Grave, Merfolk Secretkeeper's adventure,
transmute, Splinter's Technique's sneak, Phenax becoming a creature at devotion 7.
"""
import dataclasses

from engine import HOOKS
from modules.jace import strip
from modules.equipment import flag, unflag

H = HOOKS
SCARAB = "The Scarab God"


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def zombies(p):
    return sum(1 for y in p.creatures() if "Zombie" in y.card.subtypes or "Zombie" in y.name)


def rand_discard(g, q, n):
    hand = list(q.hand)
    g.rng.shuffle(hand)
    g.discard(q, hand[:n])


def best_creature_card(g, cards):
    cr = [c for c in cards if "Creature" in c.types]
    return max(cr, key=lambda c: c.power + c.cmc * 0.5 + 2 * any(e.trigger == "etb" for e in c.effects)) if cr else None


# ---------------- The Scarab God ----------------
_copies = {}


def zombie_copy(c):
    k = _copies.get(id(c))
    if k is None:
        k = dataclasses.replace(c, power=4, toughness=4, subtypes=set(c.subtypes) | {"Zombie"})
        _copies[id(c)] = k
    return k


def enter_token_copy(g, p, c):
    x = g.enter(p, c, token=True)
    for e in c.effects:
        if e.trigger == "etb":
            g.effect(p, e, x)
    f = g.hook(c.name, "etb")
    if f and x in p.bf:
        f(g, p, x)
    return x


def scarab_upkeep(g, p, y):
    n = zombies(p)
    if n:
        for o in p.opponents():
            g.lose_life(o, n)
        g.check()


def scarab_activate(g, p, y):
    if g.phase not in ("main1", "main2"):
        return False
    cost = {"gen": 2, "U": 1, "B": 1, "X": False}
    if not p.can_pay(cost) or p.mana_available() - 4 < g.reserve(p):
        return False
    pool = [(q, c) for q in g.players for c in q.gy if "Creature" in c.types]
    if not pool:
        return False
    q, c = max(pool, key=lambda qc: qc[1].power + qc[1].cmc * 0.5 + 2 * any(e.trigger == "etb" for e in qc[1].effects))
    if c.cmc < 3 and c.power < 3:
        return False
    p.pay(cost)
    q.gy.remove(c)
    q.exile.append(c)
    g.log(f"{p}: The Scarab God makes a Zombie {c.name}")
    enter_token_copy(g, p, zombie_copy(c))
    return True


def scarab_leaves(g, p, y, to):
    if to != "gy":
        return
    o = y.owner
    card = y.tags.get("front", y.card)

    def back():
        for zone in (o.cmd_zone, o.gy):
            if card in zone:
                list.remove(zone, card)
                o.hand.append(card)
                g.log(f"{o}: The Scarab God returns to hand")
                return
    g.delayed.append(back)


reg(SCARAB, upkeep=scarab_upkeep, activate=scarab_activate, leaves=scarab_leaves, mill_focus=True)


# ---------------- discard locks ----------------
reg("Necrogen Mists", each_upkeep=lambda g, q, y: g.discard(g.active, g.choose_discard(g.active, 1)))
reg("Bottomless Pit", each_upkeep=lambda g, q, y: rand_discard(g, g.active, 1))


def choose_opp(g, p, y, how):
    opps = p.opponents()
    if not opps:
        return None
    if how == "most":
        o = max(opps, key=lambda o: len(o.hand))
    elif how == "fewest":
        o = min(opps, key=lambda o: len(o.hand))
    elif how == "library":
        o = min(opps, key=lambda o: len(o.library))
    else:
        o = g.leader(p)
    y.tags["chosen"] = o
    return o


def vise_like(fn, how):
    def static(g, p, y):
        choose_opp(g, p, y, how)

    def each_upkeep(g, q, y):
        o = y.tags.get("chosen")
        if o is None or o.lost:
            o = choose_opp(g, q, y, how)
        if o is g.active:
            n = fn(len(o.hand))
            if n > 0:
                g.lose_life(o, n)
                g.check()
    return dict(static=static, each_upkeep=each_upkeep)


reg("Black Vise", **vise_like(lambda h: h - 4, "most"))
reg("The Rack", **vise_like(lambda h: 3 - h, "fewest"))


def skullcage(g, q, y):
    o = g.active
    if o is not q and o in q.opponents() and len(o.hand) not in (3, 4):
        g.lose_life(o, 2)
        g.check()


reg("Skullcage", each_upkeep=skullcage)


def cursed_rack_static(g, p, y):
    o = choose_opp(g, p, y, "leader")
    if o is not None:
        o.flags["max_hand"] = min(o.flags.get("max_hand", 7), 4)


def cursed_rack_leaves(g, p, y, to):
    o = y.tags.get("chosen")
    if o is not None:
        o.flags.pop("max_hand", None)


reg("Cursed Rack", static=cursed_rack_static, leaves=cursed_rack_leaves)


def lose_on_discard(n):
    def fn(g, q, y, who, cards):
        if who in q.opponents():
            g.lose_life(who, n * len(cards))
            g.check()
    return fn


reg("Liliana's Caress", discard=lose_on_discard(2))


def raiders_end(g, p, y):
    if p.flags.get("attacked_round") == g.round:
        o = g.leader(p)
        if o is not None:
            g.discard(o, g.choose_discard(o, 1))


reg("Raiders' Wake", discard=lose_on_discard(2), end=raiders_end)


def quandary(g, o, y, caster, c):
    if len(caster.hand) >= 2:
        g.discard(caster, g.choose_discard(caster, 1))
    else:
        g.lose_life(caster, 5)
        g.check()


reg("Painful Quandary", opp_cast=quandary)
reg("Burglar Rat", etb=lambda g, p, y: [g.discard(o, g.choose_discard(o, 1)) for o in p.opponents()])
reg("Hymn to Tourach", cast=lambda g, p, c, x: g.leader(p) and rand_discard(g, g.leader(p), 2),
    want=lambda g, p, c: 6 if g.leader(p) and g.leader(p).hand else -1)
reg("Mind Twist", cast=lambda g, p, c, x: g.leader(p) and rand_discard(g, g.leader(p), x),
    want=lambda g, p, c: 2 + p.max_x(c.cost) if p.max_x(c.cost) >= 3 and g.leader(p) and g.leader(p).hand else -1)


def shredders_revenge(g, p, c, x):
    o = g.leader(p)
    if o is not None and len(o.hand) >= 2:
        g.discard(o, g.choose_discard(o, 2))
    else:
        g.draw(p, 2)
        g.lose_life(p, 2)


reg("Shredder's Revenge", cast=shredders_revenge)


def take_card(noncreature):
    def etb(g, p, y):
        opps = [o for o in p.opponents() if any(not c.land and not (noncreature and "Creature" in c.types) for c in o.hand)]
        if not opps:
            return
        o = g.leader(p) if g.leader(p) in opps else opps[0]
        cs = [c for c in o.hand if not c.land and not (noncreature and "Creature" in c.types)]
        c = max(cs, key=lambda c: c.cmc)
        o.hand.remove(c)
        y.tags["held"] = (o, c)
        g.log(f"{p} takes {c.name} from {o}")

    def leaves(g, p, y, to):
        h = y.tags.pop("held", None)
        if h and not h[0].lost:
            h[0].hand.append(h[1])
    return dict(etb=etb, leaves=leaves)


reg("Kitesail Freebooter", **take_card(True))
reg("Brain Maggot", **take_card(False))


# ---------------- Tinybones ----------------
def cast_stolen(g, p, c, owner):
    """Cast a card p doesn't own, paying generic mana of any type."""
    cost = {"gen": c.cmc, "X": False}
    if not p.can_pay(cost) or p.mana_available() - c.cmc < g.reserve(p):
        return False
    p.pay(cost)
    g.log(f"{p} casts {owner}'s {c.name}")
    if c.permanent:
        g.enter(p, c, owner=owner)
    else:
        for e in c.effects:
            if e.trigger == "cast":
                g.effect(p, e)
        owner.gy.append(c)
    return True


def pickpocket_hit(g, p, y, o):
    cands = [c for c in o.gy if c.permanent and not c.land and c.cmc <= p.mana_available()]
    if cands:
        c = max(cands, key=lambda c: c.cmc)
        o.gy.remove(c)
        if not cast_stolen(g, p, c, o):
            o.gy.append(c)


reg("Tinybones, the Pickpocket", hit=pickpocket_hit)


def burglar_discard(g, q, y, who, cards):
    if who in q.opponents():
        got = who.gy.take(cards)
        y.tags.setdefault("stash", []).extend((who, c) for c in got)


def burglar_activate(g, p, y):
    if g.phase not in ("main1", "main2"):
        return False
    stash = y.tags.get("stash", [])
    for o, c in sorted(stash, key=lambda oc: -oc[1].cmc):
        if not c.land and c.cmc <= p.mana_available() - g.reserve(p) and cast_stolen(g, p, c, o):
            stash.remove((o, c))
            return True
    cost = {"gen": 3, "B": 1, "X": False}
    if g.phase == "main2" and not y.tapped and not y.sick and p.can_pay(cost) and p.mana_available() - 4 >= g.reserve(p):
        p.pay(cost)
        y.tapped = True
        for o in p.opponents():
            g.discard(o, g.choose_discard(o, 1))
        return True
    return False


reg("Tinybones, Bauble Burglar", discard=burglar_discard, activate=burglar_activate)


# ---------------- mill ----------------
def focus(g, p):
    return g.mill_target(p)


reg("Traumatize", cast=lambda g, p, c, x: g.mill(focus(g, p), len(focus(g, p).library) // 2), want=lambda g, p, c: 6)


def tasha(g, p, c, x):
    for o in p.opponents():
        tot = 0
        while o.library and tot < 20:
            k = o.library.pop()
            o.exile.append(k)
            tot += k.cmc


reg("Tasha's Hideous Laughter", cast=tasha, want=lambda g, p, c: 6)


def fraying_static(g, p, y):
    choose_opp(g, p, y, "library")


def fraying_end(g, q, y):
    o = y.tags.get("chosen")
    if o is None or o.lost:
        o = choose_opp(g, q, y, "library")
    if o is not None and getattr(o, "gy_in_turn", 0):
        g.mill(o, o.gy_in_turn)


strip("Fraying Sanity", "end")
reg("Fraying Sanity", static=fraying_static, each_end=fraying_end)


def phenax_static(g, p, y):
    y.tags["not_creature"] = True


def phenax_activate(g, p, y):
    if g.phase != "main2":
        return False
    o = focus(g, p)
    used = False
    for z in p.creatures():
        if not z.tapped and not z.sick and z.T > 0:
            z.tapped = True
            g.mill(o, z.T)
            used = True
    return used


strip("Phenax, God of Deception", "static")
reg("Phenax, God of Deception", static=phenax_static, activate=phenax_activate)


def szadek_hit(g, p, y, o):
    n = y.P
    o.life += n  # the damage was a replacement: counters and mill instead
    o.life_lost_turn = max(0, o.life_lost_turn - n)
    y.counters += n
    g.mill(o, n)


reg("Szadek, Lord of Secrets", hit=szadek_hit)


def geth_activate(g, p, y):
    if g.phase != "main2":
        return False
    budget = p.mana_available() - 1 - g.reserve(p)
    cands = [(o, c) for o in p.opponents() for c in o.gy
             if ({"Creature", "Artifact"} & c.types) and c.cmc <= budget and c.cmc >= 2]
    if not cands or not p.can_pay({"B": 1, "gen": 0, "X": False}):
        return False
    o, c = max(cands, key=lambda oc: oc[1].cmc)
    if not p.pay({"B": 1, "gen": c.cmc, "X": False}):
        return False
    o.gy.remove(c)
    x = g.enter(p, c, owner=o)
    x.tapped = True
    g.mill(o, c.cmc)
    return True


strip("Geth, Lord of the Vault", "act")
reg("Geth, Lord of the Vault", activate=geth_activate)


def nghathrod_end(g, p, y):
    pool = [(o, c) for o in p.opponents() for c in o.gy if {"Creature", "Artifact"} & c.types]
    if pool:
        o, c = max(pool, key=lambda oc: oc[1].cmc)
        o.gy.remove(c)
        g.enter(p, c, owner=o)


reg("Captain N'ghathrod", end=nghathrod_end)


def breach(g, p, c, x):
    for q in g.alive():
        g.mill(q, 10)
    for q in g.alive():
        k = max((k for k in q.gy if {"Creature", "Planeswalker"} & k.types), key=lambda k: k.cmc, default=None)
        if k is not None:
            q.gy.remove(k)
            g.enter(p, k, owner=q)


strip("Breach the Multiverse", "cast")
reg("Breach the Multiverse", cast=breach)


# ---------------- theft, reanimation, removal ----------------
def betrayal(g, q, y, x):
    if x.ctrl is q or x.token:
        return
    o, card = x.owner, x.tags.get("front", x.card)

    def back():
        if card in o.gy and y in q.bf:
            o.gy.remove(card)
            z = g.enter(q, card, owner=o)
            z.counters += 1
            g.log(f"{q}: Grave Betrayal takes {card.name}")
    g.delayed.append(back)


reg("Grave Betrayal", any_dies=betrayal)


def dread_marn(g, p, c, x):
    n = getattr(g, "died_turn", 0)
    if n:
        g.token(p, "Zombie Berserker", 2, 2, n=n)


strip("Rise of the Dread Marn", "cast")
reg("Rise of the Dread Marn", cast=dread_marn, want=lambda g, p, c: 4 + getattr(g, "died_turn", 0) if getattr(g, "died_turn", 0) >= 2 else -1)


def grim_discovery(g, p, c, x):
    cr = best_creature_card(g, p.gy)
    if cr is not None:
        p.gy.remove(cr)
        p.hand.append(cr)
    land = next((k for k in p.gy if k.land), None)
    if land is not None:
        p.gy.remove(land)
        p.hand.append(land)


reg("Grim Discovery", cast=grim_discovery, want=lambda g, p, c: 4 if any("Creature" in k.types for k in p.gy) else -1)


def massacre(g, p, y):
    k = 1
    while True:
        dead = [z for q in g.alive() for z in q.creatures() if z is not y and not z.indestructible and z.T - z.dmg <= k]
        if not dead:
            break
        for z in dead:
            if z in z.ctrl.bf:
                g.leave(z, "gy")
        k += len(dead)
    g.log(f"{p}: Massacre Girl shrinks everything by {k}")
    for q in g.alive():
        for z in q.creatures():
            if z is not y:
                z.eot_pump = (z.eot_pump[0] - k, z.eot_pump[1] - k)
    g.check()


def massacre_want(g, p, c):
    theirs = sum(1 for o in p.opponents() for z in o.creatures() if z.T <= 2)
    mine = sum(1 for z in p.creatures() if z.T <= 3)
    return 7 if theirs >= 5 and theirs >= mine * 2 else -1


reg("Massacre Girl", etb=massacre, want=massacre_want)


def edict(g, p, c, x):
    for o in p.opponents():
        cs = [z for z in o.creatures() if not z.token]
        if cs:
            g.leave(min(cs, key=g.threat), "gy")


reg("Sheoldred's Edict", cast=edict, want=lambda g, p, c: 5 if sum(1 for o in p.opponents() if o.creatures()) >= 2 else -1)


def dukat(g, q, y):
    for o in q.opponents():
        n = o.life_lost_turn
        if n > 0:
            g.lose_life(o, n)
            g.gain(q, n)
    g.check()


reg("Gul Dukat, Colonial Prefect", each_end=dukat)
