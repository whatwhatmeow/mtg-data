"""Bruce Banner Hulk (vault: bruce-banner-hulk, the oldest's deck): ramp, flip Bruce, Hulk smashes.

Bruce Banner // The Incredible Hulk: Bruce draws X for {X}{X}; {2}{R}{R}{G}{G} flips him into an 8/8
reach trampler whose enrage (dealt damage while attacking) untaps him for another combat. Caltrops
(damage to every attacker) makes that loop endless; Pyrohemia, Sandstorm and Cunning Sparkmage add
extra combats. Big-creature support (Red Hulk, Hulk Strongest There Is, Unnatural Growth, Natural Order,
fight spells) is here too, so other green decks get it.
"""
from engine import HOOKS
from modules.jace import strip

H = HOOKS
BRUCE = "Bruce Banner"  # front face; the parser names double-faced cards by it


def is_hulk(y):
    return y.name == BRUCE and bool(y.tags.get("hulk"))


# ---------------- Bruce / The Incredible Hulk ----------------
FLIP = {"R": 2, "G": 2, "gen": 2, "X": False}


def bruce_static(g, p, y):
    p.flags["tutor_pick"] = hulk_tutor
    y.tags["threat"] = 2


def flip(g, p, y):
    y.tags["hulk"] = True
    y.power, y.tough = 8, 8
    y.kw |= {"reach", "trample"}
    y.tags["threat"] = 6
    g.log(f"{p} flips Bruce Banner into The Incredible Hulk")


def bruce_activate(g, p, y):
    if is_hulk(y) or g.phase == "combat":
        return False
    if p.can_pay(FLIP):
        p.pay(FLIP)
        flip(g, p, y)
        return True
    if g.phase == "main2" and not y.tapped and not y.sick:
        x = p.max_x({"gen": 0, "X": True}) // 2
        if x >= 1 and len(p.hand) <= 5:
            p.pay({"gen": 2 * x, "X": False})
            y.tapped = True
            g.draw(p, x)
            return True
    return False


def bruce_damaged(g, p, y, n):
    if not is_hulk(y):
        return
    y.counters += 1
    if y.tags.get("atk_target") is not None and g.phase == "combat" and g.active is p:
        y.tapped = False
        g.extra_combats += 1


def bruce_attack(g, p, y):
    """Extra pings that set off enrage when Caltrops isn't out."""
    if not is_hulk(y) or any(z.name == "Caltrops" for q in g.alive() for z in q.bf):
        return
    if any(z.name == "Pyrohemia" for z in p.bf) and p.can_pay({"R": 1, "gen": 0, "X": False}) and g.extra_combats == 0:
        p.pay({"R": 1, "gen": 0, "X": False})
        for q in g.alive():
            g.lose_life(q, 1)
            for z in list(q.creatures()):
                g.damage(z, 1)
        g.log(f"{p} Pyrohemia pings everything")
        g.check()
        return
    spark = next((z for z in p.bf if z.name == "Cunning Sparkmage" and not z.tapped), None)
    if spark:
        spark.tapped = True
        g.damage(y, 1)
        return
    storm = next((c for c in p.hand if c.name == "Sandstorm"), None)
    if storm and p.can_pay(storm.cost):
        p.pay(storm.cost)
        p.hand.remove(storm)
        p.gy.append(storm)
        for z in p.creatures():
            if z.tags.get("atk_target") is not None and not z.tapped or z is y:
                g.damage(z, 1)


def bruce_end(g, p, y):
    for q in g.alive():
        for z in q.bf:
            z.tags.pop("atk_target", None)


strip(BRUCE, "act")
H[BRUCE] = dict(static=bruce_static, activate=bruce_activate, damaged=bruce_damaged, attack=bruce_attack, end=bruce_end)


def hulk_tutor(g, p):
    lib = {c.name: c for c in p.library}
    if "Caltrops" in lib and not any(z.name == "Caltrops" for z in p.bf):
        return lib["Caltrops"]
    for n in ("Natural Order", "Unnatural Growth", "Super Strength"):
        if n in lib:
            return lib[n]
    return None


def caltrops_any_attack(g, q, z, attacker):
    if attacker.creature:
        if is_hulk(attacker) and not attacker.tags.get("answered"):
            attacker.tags["answered"] = True  # the table gets one shot at Hulk before the loop runs away
            if g.instant_answer(attacker):
                return
        g.damage(attacker, 1)


H["Caltrops"] = dict(any_attack=caltrops_any_attack, static=lambda g, p, y: y.tags.__setitem__("threat", 5))


# ---------------- other Hulks and big-creature support ----------------
def red_hulk_damaged(g, p, y, n):
    y.counters += 1
    n = y.counters
    kill = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= n and not z.indestructible
            and "hexproof" not in z.kw and g.threat(z) >= 5]
    if kill:
        t = max(kill, key=g.threat)
        g.damage(t, n)
    else:
        o = g.leader(p)
        if o:
            g.lose_life(o, n)


H["Red Hulk"] = dict(damaged=red_hulk_damaged)


def strongest_etb(g, p, y):
    y.counters += 1


def strongest_upkeep(g, p, y):
    for z in p.creatures():
        if "Gamma" in z.card.subtypes or is_hulk(z):
            z.counters *= 2 if z.counters > 0 else 1


H["Hulk, Strongest There Is"] = dict(etb=strongest_etb, upkeep=strongest_upkeep)


def unnatural_combat(g, p, y):
    for z in p.creatures():
        z.eot_pump = (z.eot_pump[0] + z.P, z.eot_pump[1] + z.T)


H["Unnatural Growth"] = dict(combat_start=unnatural_combat)


def best_own(g, p):
    cs = p.creatures()
    return max(cs, key=lambda z: (is_hulk(z), z.P)) if cs else None


def super_strength(g, p, c, x):
    t = best_own(g, p)
    if t:
        t.counters += 4
        t.kw.add("trample")
    p.gy.append(c)
    return False


# Dec 5 2026: Super Strength is a real Aura now (gear.py attaches it and it dies with the creature);
# super_strength() above is the old counters stand-in, kept for reference.
H["Super Strength"] = dict(want=lambda g, p, c: 6 if p.creatures() else -1)


def natural_order(g, p, c, x):
    fod = [z for z in p.creatures() if not z.token and z.card.cost.get("G") and not z.is_commander]
    if not fod:
        return
    g.leave(min(fod, key=g.threat), "gy")
    greens = [k for k in p.library if "Creature" in k.types and k.cost.get("G")]
    if greens:
        k = max(greens, key=lambda k: k.power + k.toughness)
        p.library.remove(k)
        g.enter(p, k)
        g.rng.shuffle(p.library)


def natural_order_want(g, p, c):
    fod = [z for z in p.creatures() if not z.token and z.card.cost.get("G") and not z.is_commander]
    return 9 if fod and any(g.threat(z) < 6 for z in fod) else -1


H["Natural Order"] = dict(cast=natural_order, want=natural_order_want)


def fight_spell(mult=1, double=False):
    def cast(g, p, c, x):
        me = best_own(g, p)
        if not me:
            return
        if double:
            me.eot_pump = (me.eot_pump[0] + me.P, me.eot_pump[1] + me.T)
        n = me.P * mult
        ts = [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw and not z.indestructible]
        if not ts:
            return
        t = max(ts, key=lambda z: g.threat(z) if z.T - z.dmg <= n else 0)
        g.damage(t, n)
        if "trample" in me.kw and c.name == "Ram Through":
            over = n - max(0, t.T - (t.dmg - n))
            if over > 0:
                g.lose_life(t.ctrl, over)
        g.check()

    def want(g, p, c):
        me = best_own(g, p)
        if not me:
            return -1
        n = me.P * mult * (2 if double else 1)
        ts = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= n and "hexproof" not in z.kw
              and not z.indestructible]
        return 3 + 0.5 * max(map(g.threat, ts)) if ts else -1
    return dict(cast=cast, want=want)


H["Ram Through"] = fight_spell()
H["Thing Swing"] = fight_spell(mult=2)
H["HULK SMASH!"] = fight_spell()
H["Epic Fight"] = fight_spell(double=True)


def strength_of_will(g, p, c, x):
    t = best_own(g, p)
    if t:
        t.indestructible_eot = True


H["Strength of Will"] = dict(cast=strength_of_will, want=lambda g, p, c: -1)


def heroic_respond(g, o, event, info, c):
    if event != "wipe" or info["by"] is o or not o.can_pay(o.total_cost(c)):
        return False
    if sum(g.threat(y) for y in o.creatures()) < 8:
        return False
    o.pay(o.total_cost(c))
    o.hand.remove(c)
    o.gy.append(c)
    for y in o.bf:
        y.indestructible_eot = True
    g.log(f"{o} responds with {c.name}")
    g.spellcast(o, c)
    return True


H["Heroic Intervention"] = dict(respond=heroic_respond, want=lambda g, p, c: -1)
H["Sandstorm"] = dict(want=lambda g, p, c: -1)
