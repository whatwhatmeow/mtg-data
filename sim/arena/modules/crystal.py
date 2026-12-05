"""Crystal, Inhuman Princess (vault: fantastic-four, the wife's F4 spellslinger deck).

Crystal: every noncreature spell deals X damage to each opponent, X = the spell's colors (charms are 2-3).
The deck's Fantastic Four members reward "if you've cast a noncreature spell this turn" at the beginning of
combat (Human Torch flies with double strike and haste, The Thing gets four counters, Invisible Woman makes
a Wall, Mister Fantastic draws, Alicia makes a Treasure). Annie Joins Up makes every legendary creature's
trigger happen twice (Crystal's damage too). Hawkeye and Thor, Asgard's Avenger add to every bit of
noncombat damage to an opponent; Thor, Guardian of Midgard turns it into cards; Thor, God of Thunder pings
for each spell's mana value.

Also here (any deck): Valeria's discount, Human Torch Johnny Storm's draw pings, The Fantastic Four's modes,
Mister Fantastic Reed Richards' token draw, Cosmic Crucible (4 mana and a copy each turn), Boros/Jeskai Charm
modes, Electrolyze, First Family, Expressive Iteration, Flame On!, Snakeskin Veil, Invisible Force Field and
rebound (cast again free next upkeep: Invisible Force Field, Flame On!, Fantastic Elasticity), Storm Windrider
(opposing fliers can't attack Crystal's player or block her creatures).
With Crystal out, leftover protection instants are cast in her end step for the damage (one is kept).
Not modelled: H.E.R.B.I.E.'s surveil, Mister Fantastic's copy ability, The Thing's and Human Torch's
{R}{G}{W}{U} attack payments, Invisible Woman's attack payment, Namor's attack trigger, Utopia Sprawl.
"""
from engine import HOOKS
from modules.jace import strip
from modules.equipment import eot_kw, flag, unflag
from modules.gandalf import copy_spell, worth_copying, instsorc
import engine

H = HOOKS
CRYSTAL = "Crystal, Inhuman Princess"
LEGEND_ECHO = "Annie Joins Up"


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def colors(c):
    return sum(1 for k in "WUBRG" if c.cost.get(k))


def echo(p, y):
    """How many times a legendary creature's trigger happens (Annie Joins Up doubles it)."""
    if y is not None and y.card.legendary and any(z.name == LEGEND_ECHO for z in p.bf):
        return 2
    return 1


def opp_damage(g, p, src, o, n):
    """Noncombat damage from a source p controls to opponent o, with Hawkeye / Thor bonuses."""
    if n <= 0 or o.lost:
        return
    for z in p.bf:
        if z.name == "Hawkeye, Young Avenger":
            n += z.P
        elif z.name == "Thor, Asgard's Avenger" and z is not src:
            n += 1
    g.lose_life(o, n)
    for z in p.bf:
        if z.name == "Thor, Guardian of Midgard":
            used = p.flags.get("_tgm", (None, 0))
            k = used[1] if used[0] == g.round else 0
            take = min(2, n // 2, 3 - k)
            if take > 0:
                p.flags["_tgm"] = (g.round, k + take)
                g.draw(p, take)
    g.check()


def ready(g, p):
    return p.flags.get("ncs_round") == g.round and p is g.active


# ---------------- Crystal ----------------
def crystal_spell(g, p, y, c):
    x = colors(c)
    if not x:
        return
    for _ in range(echo(p, y)):
        for o in p.opponents():
            opp_damage(g, p, y, o, x)
        if g.winner or p.lost:
            return


PROTECT = ("Snakeskin Veil", "Tyvar's Stand", "Tamiyo's Safekeeping", "Invisible Force Field", "Boros Charm",
           "Flawless Maneuver", "Heroic Intervention", "Clever Concealment", "Teferi's Protection")


def crystal_end(g, p, y):
    """Dump spare protection instants for Crystal damage, keeping the best one for a wipe."""
    held = [c for c in p.hand if c.name in PROTECT]
    if len(held) <= 1:
        return
    held.sort(key=lambda c: (c.name in ("Flawless Maneuver", "Heroic Intervention", "Clever Concealment",
                                         "Teferi's Protection", "Boros Charm"), -c.cmc), reverse=True)
    for c in held[1:]:
        if c in p.hand and p.can_pay(p.total_cost(c)) and colors(c):
            g.cast(p, c)
            if g.winner or p.lost:
                return


reg(CRYSTAL, spellcast=crystal_spell, end=crystal_end)


# ---------------- beginning of combat, if you've cast a noncreature spell ----------------
def combat_if(fn):
    def hook(g, p, y):
        if ready(g, p):
            for _ in range(echo(p, y)):
                fn(g, p, y)
    return hook


reg("Human Torch", combat_start=combat_if(lambda g, p, y: [eot_kw(g, y, k) for k in ("flying", "double strike", "haste")]
                                        and setattr(y, "sick", False)))
reg("The Thing", combat_start=combat_if(lambda g, p, y: setattr(y, "counters", y.counters + 4)))
reg("Invisible Woman", combat_start=combat_if(lambda g, p, y: g.token(p, "Wall", 0, 3, {"defender", "reach"})))
reg("Mister Fantastic", combat_start=combat_if(lambda g, p, y: g.draw(p)))
reg("Alicia Masters, Skilled Sculptor", combat_start=combat_if(lambda g, p, y: g.enter(p, engine._treasure(), token=True)))
for n in ("Human Torch", "The Thing", "Invisible Woman", "Mister Fantastic", "Alicia Masters, Skilled Sculptor",
          "Mister Fantastic, Reed Richards", "Human Torch, Johnny Storm", "The Fantastic Four", "Black Bolt, Inhuman King"):
    strip(n, "static")

reg("Black Bolt, Inhuman King", spellcast=lambda g, p, y, c: setattr(y, "eot_pump", (y.eot_pump[0] + 2 * echo(p, y), y.eot_pump[1] + 2 * echo(p, y))))
reg("Mister Fantastic, Reed Richards", token=lambda g, p, y, n: g.draw(p, echo(p, y)))


def thor_got_spell(g, p, y, c):
    for _ in range(echo(p, y)):
        n = c.cmc
        if n <= 0:
            return
        cands = [z for o in p.opponents() for z in o.creatures()
                 if 0 < z.T - z.dmg <= n and not z.indestructible and "hexproof" not in z.kw and "shroud" not in z.kw]
        big = [z for z in cands if g.threat(z) >= 6]
        if big:
            z = max(big, key=g.threat)
            g.damage(z, n)
            g.check()
        else:
            o = min(p.opponents(), key=lambda q: q.life, default=None)
            if o is not None and o.life <= n + 3:
                opp_damage(g, p, y, o, n)
            elif g.leader(p) is not None:
                opp_damage(g, p, y, g.leader(p), n)


def thor_got_etb(g, p, y):
    spells = [c for c in p.gy if instsorc(c) or "Equipment" in c.subtypes]
    if spells:
        c = max(spells, key=lambda c: c.cmc if c.cmc <= p.mana_available() + 2 else 0)
        p.gy.remove(c)
        p.hand.append(c)


reg("Thor, God of Thunder", spellcast=thor_got_spell, etb=thor_got_etb)


def valeria_static(g, p, y):
    flag(p, "discount", y, lambda g_, p_, c: 0 if "Creature" in c.types or c.land else 1)


reg("Valeria Richards, Precocious", static=valeria_static, leaves=lambda g, p, y, to: unflag(p, "discount", y))


def torch_draw(g, p, y, n):
    if any(z is not y and "Hero" in z.card.subtypes for z in p.creatures()):
        o = g.leader(p)
        for _ in range(n * echo(p, y)):
            if o is not None and not o.lost:
                opp_damage(g, p, y, o, 1)


reg("Human Torch, Johnny Storm", draw=torch_draw)


FF_MODES = ("dmg", "draw", "counters", "wall")


def ff_mode(g, p, y):
    used = y.tags.get("ff") if y.tags.get("ff_round") == g.round else set()
    y.tags["ff_round"] = g.round
    for m in FF_MODES:
        if m in used:
            continue
        used.add(m)
        y.tags["ff"] = used
        if m == "dmg":
            for o in p.opponents():
                opp_damage(g, p, y, o, 3)
        elif m == "draw":
            g.draw(p)
        elif m == "counters":
            cs = p.creatures()
            if cs:
                max(cs, key=lambda z: (z.is_commander, z.P)).counters += 2
        else:
            g.token(p, "Wall", 0, 4, {"defender"})
        return


reg("The Fantastic Four", etb=lambda g, p, y: [ff_mode(g, p, y) for _ in range(echo(p, y))],
    spellcast=lambda g, p, y, c: [ff_mode(g, p, y) for _ in range(echo(p, y))] if c.cmc == 4 else None)


# ---------------- Cosmic Crucible, Storm ----------------
def crucible_upkeep(g, p, y):
    p.mana_bonus += 4


def crucible_spell(g, p, y, c):
    if y.tags.get("copied") == g.round or not instsorc(c) or not worth_copying(c):
        return
    y.tags["copied"] = g.round
    copy_spell(g, p, c)


reg("Cosmic Crucible", upkeep=crucible_upkeep, spellcast=crucible_spell)


def storm_static(g, p, y):
    p.flags["no_fly_block"] = p.flags.get("no_fly_block", 0) + 1


def storm_leaves(g, p, y, to):
    p.flags["no_fly_block"] = p.flags.get("no_fly_block", 1) - 1
    if p.flags["no_fly_block"] <= 0:
        p.flags.pop("no_fly_block")


reg("Storm, Windrider", static=storm_static, leaves=storm_leaves)


# ---------------- spells ----------------
def rebound(effect):
    """Cast from hand: exile it and cast it free at the next upkeep (once)."""
    def cast(g, p, c, x):
        effect(g, p, c, x)
        if g.cast_mode == "rebound":
            return None
        key = ("rebound", id(c), g.round)

        def again(g2, p2, key=key, c=c):
            p.flags.get("turn_hooks", {}).pop(key, None)
            g.cast(p, c, free=True, from_zone="rebound", mode="rebound")
        p.flags.setdefault("turn_hooks", {})[key] = again
        return "nogy"
    return cast


def best_own(g, p):
    cs = p.creatures()
    return max(cs, key=lambda z: (z.name == CRYSTAL, z.is_commander, z.P)) if cs else None


def flame_on(g, p, c, x):
    t = best_own(g, p)
    if t:
        t.counters += sum(1 for k in p.gy if "Creature" not in k.types and not k.land)
        eot_kw(g, t, "flying")


def elasticity(g, p, c, x):
    g.do_removal(p, {"mode": "bounce", "what": "creature"})


strip("Fantastic Elasticity", "cast")
reg("Flame On!", cast=rebound(flame_on), want=lambda g, p, c: 6 if p.creatures() else -1)
reg("Fantastic Elasticity", cast=rebound(elasticity))
reg("Invisible Force Field", cast=rebound(lambda g, p, c, x: None), want=lambda g, p, c: -1)


def snakeskin(g, p, c, x):
    t = best_own(g, p)
    if t:
        t.counters += 1


reg("Snakeskin Veil", cast=snakeskin, want=lambda g, p, c: -1)
reg("Tyvar's Stand", cast=lambda g, p, c, x: None, want=lambda g, p, c: -1)


def boros_charm(g, p, c, x):
    opps = p.opponents()
    if not opps:
        return
    low = min(opps, key=lambda o: o.life)
    o = low if low.life <= 6 else (g.leader(p) or low)
    opp_damage(g, p, None, o, 4)


def boros_respond(g, o, event, info, c):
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


reg("Boros Charm", cast=boros_charm, respond=boros_respond,
    want=lambda g, p, c: 7 if any(o.life <= 4 for o in p.opponents()) else -1)
reg("Invisible Force Field", respond=boros_respond)


def jeskai_charm(g, p, c, x):
    cands = [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw and "shroud" not in z.kw]
    big = max(cands, key=g.threat) if cands else None
    if big is not None and g.threat(big) >= 7:
        g.log(f"{p} Jeskai Charms {big} to the top of the library")
        g.leave(big, "library")
    elif g.leader(p) is not None:
        opp_damage(g, p, None, g.leader(p), 4)


strip("Jeskai Charm", "cast")
reg("Jeskai Charm", cast=jeskai_charm)


def electrolyze(g, p, c, x):
    cands = [z for o in p.opponents() for z in o.creatures()
             if 0 < z.T - z.dmg <= 2 and not z.indestructible and "hexproof" not in z.kw and "shroud" not in z.kw]
    left = 2
    for z in sorted(cands, key=g.threat, reverse=True):
        need = z.T - z.dmg
        if need <= left and g.threat(z) >= 2:
            g.damage(z, need)
            left -= need
    if left and g.leader(p) is not None:
        opp_damage(g, p, None, g.leader(p), left)
    g.check()
    g.draw(p)


strip("Electrolyze", "cast")
reg("Electrolyze", cast=electrolyze)


def first_family(g, p, c, x):
    n = len({k for z in p.bf for k in "WUBRG" if z.card.cost.get(k)} | {k for k in "WUBRG" if c.cost.get(k)})
    g.draw(p, n)
    g.gain(p, n)


strip("First Family", "cast")
reg("First Family", cast=first_family, want=lambda g, p, c: 7)
reg("Expressive Iteration", cast=lambda g, p, c, x: g.draw(p), want=lambda g, p, c: 5)
