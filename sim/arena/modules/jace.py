"""Jace, Multiverse Architect (vault: jace-multiverse-reforged): the polymorph deck.

The plan: make cheap bodies (tokens, kobolds, Secure the Wastes, Martial Coup soldiers), then turn
them into the big creatures in the library with Jace's -3, Mass Polymorph, Synthetic Destiny,
Proteus Staff, Nissa's landfall and Dack Fayden. Every hand-written card in the precon is here,
so they also work in any other deck that runs them.
"""
import engine
from engine import HOOKS
from cards import card as _card

H = HOOKS


def strip(name, *triggers):
    """Drop the parser's effects for a card (when a hook does the whole job)."""
    for key, c in list(__import__("cards")._cache.items()):
        if key[0] == name:
            c.effects = [e for e in c.effects if e.trigger not in triggers]
    _STRIP.append((name, triggers))


_STRIP = []
_orig_card = __import__("cards").card


def _card_stripped(name, ident="WUBRG"):
    c = _orig_card(name, ident)
    for n, trig in _STRIP:
        if n == c.name and not getattr(c, "_stripped_" + "_".join(trig), False):
            c.effects = [e for e in c.effects if e.trigger not in trig]
            setattr(c, "_stripped_" + "_".join(trig), True)
    return c


__import__("cards").card = _card_stripped
engine.card = _card_stripped


# ---------------- shared helpers ----------------
def card_value(c):
    """What a creature/planeswalker card is worth on the battlefield (same scale as Game.threat)."""
    if "Planeswalker" in c.types:
        return 3 + c.cmc + c.loyalty * 0.5
    v = c.power + 0.4 * c.toughness + 2 * ("flying" in c.kw) + 1.5 * ("double strike" in c.kw) + ("trample" in c.kw)
    v += 1.5 * ("indestructible" in c.kw) + 0.5 * c.cmc + (2 if c.effects or c.name in H else 0)
    return v


def lib_creature_value(p, pw=False):
    cs = [card_value(c) for c in p.library if "Creature" in c.types or (pw and "Planeswalker" in c.types)]
    return sum(cs) / len(cs) if cs else 0


def reveal_until(g, p, ok, n=1, rest="bottom", who=None):
    """Reveal from the top of p's library until n cards match ok(); return them; the rest go to the bottom
    in random order (or get shuffled in)."""
    got, other = [], []
    while p.library and len(got) < n:
        c = p.library.pop()
        (got if ok(c) else other).append(c)
    if rest == "shuffle":
        p.library += other
        g.rng.shuffle(p.library)
    else:
        g.rng.shuffle(other)
        p.library[:0] = other
    return got


is_creature = lambda c: "Creature" in c.types  # noqa: E731


def fodder(g, p, exclude=()):
    """Own creatures/planeswalkers worth less than an average hit off the top, cheapest first."""
    avg = lib_creature_value(p, pw=True)
    out = [y for y in p.bf if (y.creature or "Planeswalker" in y.card.types) and y not in exclude
           and not y.is_commander and g.threat(y) < avg - 1]
    return sorted(out, key=g.threat), avg


def polymorph_gain(g, p):
    """Value gained by turning every creature we control into a random creature off the top."""
    mine = [y for y in p.creatures()]
    if not mine:
        return 0, 0
    avg = lib_creature_value(p)
    left = sum(1 for c in p.library if is_creature(c))
    n = min(len(mine), left)
    gain = n * avg - sum(g.threat(y) for y in mine)
    return gain, len(mine)


def empower(g, p, n):
    """Plan for All Outcomes / Fatehold Charm: loyalty on a Jace token, creating one if needed."""
    tok = next((y for y in p.bf if y.name == "Jace token"), None)
    if tok is None:
        tok = g.enter(p, _jace_token(), token=True)
        tok.loyalty = 0
    tok.loyalty += n


_JT = None


def _jace_token():
    global _JT
    if _JT is None:
        from cards import Card
        _JT = Card(name="Jace token", cost={"gen": 0, "X": False}, cmc=0, types={"Planeswalker"}, subtypes={"Jace"})
    return _JT


def jace_token_pw(g, p, y):
    if y.loyalty >= 3:
        y.loyalty -= 3
        g.draw(p)
        g.log(f"{p} Jace token -3: draw")
        g.check()


H["Jace token"] = dict(pw=jace_token_pw)


# ---------------- Jace, Multiverse Architect ----------------
def jace_static(g, p, y):
    p.flags["pw_tax"] = 2


def jace_leaves(g, p, y, to):
    if not any(z.name == y.name for z in p.bf if z is not y):
        p.flags.pop("pw_tax", None)


def bottom_one(g, p):
    lands = [c for c in p.hand if c.land]
    if lands and len(p.lands()) + len(lands) >= 7:
        c = lands[0]
    else:
        nonl = [c for c in p.hand if not c.land]
        if not nonl:
            c = p.hand[0]
        else:
            avail = p.mana_available() + 2
            c = max(nonl, key=lambda c: (c.cmc > avail + 2, -g.want(p, c) if c.cmc <= avail else c.cmc))
    p.hand.remove(c)
    p.library.insert(0, c)


def jace_pw(g, p, y):
    fod, avg = fodder(g, p, exclude=(y,))
    # -3 when it keeps Jace alive and turns something small into something big
    if fod and y.loyalty >= 4 and (y.loyalty >= 5 or g.threat(fod[0]) <= 1.5 or len(p.hand) >= 4):
        t = fod[0]
        y.loyalty -= 3
        g.log(f"{p} Jace -3 on {t}")
        g.leave(t, "exile")
        hit = reveal_until(g, p, lambda c: is_creature(c) or "Planeswalker" in c.types)
        for c in hit:
            g.log(f"   -> {c.name}")
            g.enter(p, c)
    else:
        y.loyalty += 1
        g.draw(p, 2)
        if p.hand:
            bottom_one(g, p)
        g.log(f"{p} Jace +1 (draw 2, bottom 1) -> {y.loyalty}")
    g.check()


def jace_want(g, p, c):
    return 11  # the engine: cast as soon as possible


H["Jace, Multiverse Architect"] = dict(static=jace_static, leaves=jace_leaves, pw=jace_pw, want=jace_want)


# ---------------- polymorph spells ----------------
def mass_polymorph(g, p, c, x):
    n = len(p.creatures())
    for y in list(p.creatures()):
        g.leave(y, "exile")
    hits = reveal_until(g, p, is_creature, n, rest="shuffle")
    g.log(f"{p} Mass Polymorph: {n} -> {[h.name for h in hits]}")
    for h in hits:
        g.enter(p, h)
    p.gy.append(c)


def poly_want(g, p, c):
    gain, n = polymorph_gain(g, p)
    if n >= 2 and gain >= 10:
        return 10 + gain * 0.1
    return -1


H["Mass Polymorph"] = dict(cast=lambda g, p, c, x: mass_polymorph(g, p, c, x), want=poly_want)


def synthetic_destiny(g, p, c, x):
    n = len(p.creatures())
    for y in list(p.creatures()):
        g.leave(y, "exile")
    g.log(f"{p} Synthetic Destiny exiles {n}")

    def later():
        if p.lost:
            return
        hits = reveal_until(g, p, is_creature, n, rest="shuffle")
        g.log(f"{p} Synthetic Destiny returns {[h.name for h in hits]}")
        for h in hits:
            g.enter(p, h)
    g.delayed.append(later)
    p.gy.append(c)


def sd_respond(g, o, event, info, c):
    """Answer an opponent's board wipe: save our creatures' count and get fresh ones at end step."""
    if event != "wipe" or info["by"] is o or c.name != "Synthetic Destiny":
        return False
    if info["q"].get("what") not in ("creatures", "permanents", "nonland permanents"):
        return False
    if len(o.creatures()) < 2 or not o.can_pay(c.cost):
        return False
    o.pay(c.cost)
    o.hand.remove(c)
    synthetic_destiny(g, o, c, 0)
    return True


def sd_want(g, p, c):
    gain, n = polymorph_gain(g, p)
    if n >= 3 and gain >= 14:  # main-phase use only when it's a big upgrade; otherwise hold it for a wipe
        return 9 + gain * 0.1
    return -1


H["Synthetic Destiny"] = dict(cast=synthetic_destiny, respond=sd_respond, want=sd_want)


def proteus_activate(g, p, y):
    if y.tags.get("sick_art"):
        return False
    cost = {"gen": 2, "U": 1, "X": False}
    if not p.can_pay(cost):
        return False
    fod, avg = fodder(g, p)
    fod = [f for f in fod if f.creature]
    if fod:
        t = fod[0]
        p.pay(cost)
        y.tapped = True
        g.log(f"{p} Proteus Staff on own {t}")
        g.leave(t, "library")
        if not t.token:  # it went to the top: move it to the bottom
            if p.library and p.library[-1] is t.card:
                p.library.insert(0, p.library.pop())
        for h in reveal_until(g, p, is_creature):
            g.enter(p, h)
        return True
    # otherwise, downgrade the scariest opposing creature
    best = None
    for o in p.opponents():
        for z in o.creatures():
            if "hexproof" in z.kw or "shroud" in z.kw:
                continue
            if g.threat(z) >= 9 and lib_creature_value(o) < g.threat(z) - 3:
                if best is None or g.threat(z) > g.threat(best):
                    best = z
    if best:
        p.pay(cost)
        y.tapped = True
        o = best.ctrl
        g.log(f"{p} Proteus Staff on {o}'s {best}")
        g.leave(best, "library")
        if not best.token and best.owner.library and best.owner.library[-1] is best.card:
            best.owner.library.insert(0, best.owner.library.pop())
        for h in reveal_until(g, best.owner, is_creature):
            g.enter(o, h)
        return True
    return False


H["Proteus Staff"] = dict(activate=proteus_activate)
strip("Proteus Staff", "act")


# ---------------- creatures ----------------
def nissa_landfall(g, p, y, land):
    if y.tags.get("nissa_round") == (g.round, g.active):
        return
    y.tags["nissa_round"] = (g.round, g.active)
    for h in reveal_until(g, p, is_creature):
        g.log(f"{p} Nissa reveals {h.name}")
        g.enter(p, h)


H["Nissa, Leyline Tamer"] = dict(landfall=nissa_landfall)


def dack_etb(g, p, y):
    opps = p.opponents()
    hits = reveal_until(g, p, is_creature, len(opps), rest="shuffle")
    for h, o in zip(hits, sorted(opps, key=lambda o: -o.board_value())):
        z = g.enter(o, h, owner=p)
        z.goaded_by = p
        g.log(f"{p} Dack gives {h.name} to {o} (goaded)")


H["Dack Fayden, Helping Hand"] = dict(etb=dack_etb, want=lambda g, p, c: 6 if len(p.opponents()) >= 2 else 3)


def archon(g, p, y, draw=True):
    o = g.leader(p)
    if o is None:
        return
    vict = [z for z in o.bf if z.creature or "Planeswalker" in z.card.types]
    if vict:
        z = min(vict, key=g.threat)
        g.leave(z, "gy")
    if o.hand:
        c = min(o.hand, key=lambda c: c.cmc)
        o.hand.remove(c)
        o.gy.append(c)
    g.lose_life(o, 3)
    g.gain(p, 3)
    if draw:
        g.draw(p)
    g.check()


H["Archon of Cruelty"] = dict(etb=lambda g, p, y: archon(g, p, y), attack=lambda g, p, y: archon(g, p, y))
strip("Archon of Cruelty", "etb")


def archfiend_static(g, p, y):
    p.flags["no_gain"] = True


def archfiend_leaves(g, p, y, to):
    p.flags.pop("no_gain", None)


def archfiend_each_end(g, p, y):
    if g.active is None:
        return
    for o in p.opponents():
        if o.life_lost_turn > 0:
            n = o.life_lost_turn
            g.lose_life(o, n)
            g.log(f"Archfiend: {o} loses {n} more")
    g.check()


H["Archfiend of Despair"] = dict(static=archfiend_static, leaves=archfiend_leaves, each_end=archfiend_each_end)


def avacyn_static(g, p, y):
    def back(g_, q, x):
        if x.token or "on_dies" not in q.flags:
            return
        c = x.card

        def ret():
            if c in x.owner.gy and not q.lost:
                x.owner.gy.remove(c)
                g_.log(f"Avacyn returns {c.name}")
                g_.enter(q, c, owner=x.owner)
        g_.delayed.append(ret)
    p.flags.setdefault("on_dies", {})["avacyn"] = back


def avacyn_leaves(g, p, y, to):
    def clear():
        if not any(z.name == y.name for z in p.bf):
            p.flags.get("on_dies", {}).pop("avacyn", None)
    g.delayed.append(clear)  # Avacyn's own death is caught by the on_dies watcher, still set at that moment


H["Avacyn, Angel of Horror"] = dict(static=avacyn_static, leaves=avacyn_leaves)


def overlord_alt(g, p, c):
    cost = {"gen": 2, "W": 2, "X": False}
    if p.can_pay(cost) and not p.can_pay(c.cost):
        return cost, "impending", 7, 0
    return None


def overlord_etb(g, p, y):
    if g.cast_mode == "impending":
        y.tags["not_creature"] = True
        y.tags["time"] = 4
    g.token(p, "Insect", 2, 1, {"flying"}, 2)


def overlord_end(g, p, y):
    if y.tags.get("time"):
        y.tags["time"] -= 1
        if y.tags["time"] == 0:
            y.tags.pop("not_creature", None)


H["Overlord of the Mistmoors"] = dict(alt=overlord_alt, etb=overlord_etb, end=overlord_end,
                                      attack=lambda g, p, y: g.token(p, "Insect", 2, 1, {"flying"}, 2))
strip("Overlord of the Mistmoors", "etb")


def emissary_static(g, p, y):
    p.flags["pro_creatures"] = True


def emissary_leaves(g, p, y, to):
    if not any(z.name == y.name for z in p.bf if z is not y):
        p.flags.pop("pro_creatures", None)


H["Serra's Emissary"] = dict(static=emissary_static, leaves=emissary_leaves)


def venser_etb(g, p, y):
    best = None
    for o in p.opponents():
        for z in o.creatures():
            if best is None or z.P > best.P:
                best = z
    if best is None or best.P < 3:
        return
    made = []
    for _ in range(2):
        z = g.enter(p, best.card, token=True)
        z.sick = False
        z.kw.add("haste")
        made.append(z)
    g.log(f"{p} Venser copies {best} twice")

    def sac():
        for z in made:
            if z in p.bf:
                g.leave(z, "gy")
    g.delayed.append(sac)


H["Venser, Fervent Forger"] = dict(etb=venser_etb)


def jhoira(g, p, y):
    o = g.leader(p)
    if o is None:
        return
    hist = lambda c: c.permanent and not c.land and ("Artifact" in c.types or c.legendary or "Saga" in c.subtypes)  # noqa: E731
    for c in reveal_until(g, o, hist):
        g.enter(p, c, owner=o)
        g.lose_life(p, c.cmc)
        g.log(f"{p} Jhoira steals {c.name} from {o}")
    g.check()


H["Jhoira, Weatherlight Corsair"] = dict(etb=jhoira, attack=jhoira)


def ur_sphinx_attack(g, p, y):
    for q in g.alive():
        if not q.library:
            continue
        c = q.library.pop()
        q.gy.append(c)
        if c.land:
            continue
        q.gy.remove(c)
        g.log(f"{p} Ur-Sphinx casts {q}'s {c.name} free")
        if c.permanent:
            g.enter(p, c, owner=q)
        else:
            f = g.hook(c.name, "cast")
            if f:
                f(g, p, c, 0)
            else:
                for e in c.effects:
                    if e.trigger == "cast":
                        g.effect(p, e, None, 0)
            q.gy.append(c)
    g.check()


H["The Ur-Sphinx"] = dict(attack=ur_sphinx_attack)


def omnath_landfall(g, p, y, land):
    if g.active is p:
        p.mana_bonus += 2


H["Omnath, Locus of the Void"] = dict(landfall=omnath_landfall)


def ob_etb(g, p, y):
    n = 0
    for o in p.opponents():
        for z in list(o.creatures()):
            if z.tapped and g.destroy(z):
                n += 1
    g.log(f"{p} Ob Nixilis destroys {n} tapped creatures")
    g.gain(p, n)


H["Ob Nixilis, the Ascended"] = dict(etb=ob_etb)


def niv_activate(g, p, y):
    if y.sick or y.tapped:
        return False
    y.tapped = True
    for o in p.opponents():
        g.lose_life(o, 1)
    g.gain(p, 1)
    g.check()
    return True


def niv_gain(g, p, y, n):
    if p.life - n >= 20:
        p.life -= n
        g.draw(p, n)


H["Niv-Mizzet, Ghost Counsel"] = dict(activate=niv_activate, gain=niv_gain)
strip("Niv-Mizzet, Ghost Counsel", "act")


def ginger_each_upkeep(g, p, y):
    if g.monarch is p:
        g.token(p, "Gingerbrute", 1, 1, {"haste"})


H["Ginger, Queen of Sweets"] = dict(each_upkeep=ginger_each_upkeep)
strip("Ginger, Queen of Sweets", "act")


def memnarch_attack(g, p, y):
    n = sum("Artifact" in z.card.types for z in p.bf)
    g.draw(p, max(0, n - 1))  # the parser already draws 1


H["Memnarch, the Warden"] = dict(attack=memnarch_attack)


def akroma_alt(g, p, c):
    cost = {"gen": 3, "X": False}
    if p.can_pay(cost) and not p.can_pay(c.cost):
        return cost, "morph", 3.5, 0
    return None


def akroma_etb(g, p, y):
    if g.cast_mode == "morph":
        y.tags["facedown"] = True
        y.power, y.tough, y.kw = 2, 2, set()


def akroma_activate(g, p, y):
    cost = {"gen": 3, "R": 3, "X": False}
    if y.tags.get("facedown") and p.can_pay(cost):
        p.pay(cost)
        y.tags.pop("facedown")
        y.power, y.tough, y.kw = 6, 6, set(y.card.kw)
        g.log(f"{p} unmorphs Akroma")
        return True
    return False


H["Akroma, Angel of Fury"] = dict(alt=akroma_alt, etb=akroma_etb, activate=akroma_activate)


# ---------------- enchantments / artifacts ----------------
def plan_etb(g, p, y):
    t = g.best_target(p, [z for o in p.opponents() for z in o.bf if not z.card.land and "hexproof" not in z.kw])
    if t:
        g.log(f"{p} Plan for All Outcomes tucks {t}")
        g.leave(t, "library")
        lib = t.owner.library
        if not t.token and lib and lib[-1] is t.card:
            lib.insert(0, lib.pop())


def plan_spellcast(g, p, y, c):
    key = (g.round, g.active)
    if y.tags.get("emp") == key:
        return
    y.tags["emp"] = key
    empower(g, p, 1)


H["Plan for All Outcomes"] = dict(etb=plan_etb, spellcast=plan_spellcast)


def fatehold(g, p, c, x):
    g.draw(p)
    empower(g, p, 2)


H["Fatehold Charm"] = dict(cast=fatehold, want=lambda g, p, c: 3.5)


def dreadhorde_upkeep(g, p, y):
    g.lose_life(p, 1)
    army = next((z for z in p.bf if z.name == "Zombie Army"), None)
    if army is None:
        army = g.token(p, "Zombie Army", 0, 0)[0]
    army.counters += 1
    g.check()


H["Dreadhorde Invasion"] = dict(upkeep=dreadhorde_upkeep)


H["Windcrag Siege"] = dict(upkeep=lambda g, p, y: [z.kw.update({"haste", "lifelink"}) for z in g.token(p, "Goblin", 1, 1)])
strip("Windcrag Siege", "static")


def hive_upkeep(g, p, y):
    g.lose_life(p, 1)
    for z in g.token(p, "Mite", 1, 1, {"toxic"}):
        z.tags["cant_block"] = True


H["Skrelv's Hive"] = dict(upkeep=hive_upkeep)
strip("Skrelv's Hive", "upkeep")


def staff_token(g, p, y, n):
    y.counters += 1


def staff_activate(g, p, y):
    if y.counters > 0 and not y.tapped and p.can_pay({"gen": 0, "W": 1, "X": False}) and p.mana_available() > g.reserve(p):
        p.pay({"gen": 0, "W": 1, "X": False})
        y.tapped = True
        y.counters -= 1
        g.draw(p)
        return True
    return False


H["Staff of the Storyteller"] = dict(token=staff_token, activate=staff_activate)
strip("Staff of the Storyteller", "act")


def converter_activate(g, p, y):
    cost = {"gen": 2, "X": False}
    if y.tapped or not p.can_pay(cost) or p.mana_available() - 2 < g.reserve(p):
        return False
    p.pay(cost)
    y.tapped = True
    g.draw(p)
    if p.hand:
        c = max(p.hand, key=lambda c: (c.land and len(p.lands()) >= 6, -g.want(p, c)))
        p.hand.remove(c)
        y.tags.setdefault("exiled", []).append(c)
    return True


def converter_upkeep(g, p, y):
    ex = y.tags.get("exiled")
    if ex:  # next turn: tap to put it back for a Treasure or a 2/2
        c = ex.pop()
        p.gy.append(c)
        if c.land:
            g.effect(p, __import__("cards").Effect("act", "treasure", {"n": 1}))
        else:
            g.token(p, "Rogue", 2, 2)
        y.tags["skip"] = True


H["Currency Converter"] = dict(activate=converter_activate, upkeep=converter_upkeep)
strip("Currency Converter", "act")


def shark_alt(g, p, c):
    x = p.max_x({"gen": 1, "U": 1, "X": True})
    if x >= 3:
        return {"gen": 1, "U": 1, "X": False}, "cycle", 1.8 + x * 0.3, x
    return None


def shark_cast(g, p, c, x):
    if g.cast_mode == "cycle":
        p.gy.append(c)
        g.token(p, "Shark", x, x, {"flying"})
        g.draw(p)
        return False
    g.enter(p, c)


H["Shark Typhoon"] = dict(alt=shark_alt, cast=shark_cast, want=lambda g, p, c: 4 if g.round >= 5 else -1)
strip("Shark Typhoon", "static")


def souls(g, p, c, x):
    g.token(p, "Spirit", 1, 1, {"flying"}, 2)
    p.gy.append(c)

    def fb(g_, q):
        cost = {"gen": 1, "B": 1, "X": False}
        if c in q.gy and q.can_pay(cost):
            q.pay(cost)
            q.gy.remove(c)
            q.exile.append(c)
            g_.token(q, "Spirit", 1, 1, {"flying"}, 2)
            q.flags["turn_hooks"].pop(id(c), None)
    p.flags.setdefault("turn_hooks", {})[id(c)] = fb


H["Lingering Souls"] = dict(cast=souls)


def brainstorm(g, p, c, x, draw=3, back=2):
    g.draw(p, draw)
    for _ in range(back):
        if p.hand:
            bottom_one(g, p)
            p.library.append(p.library.pop(0))  # those go on top, not the bottom
    p.gy.append(c)


H["Brainstorm"] = dict(cast=lambda g, p, c, x: brainstorm(g, p, c, x, 3, 2), want=lambda g, p, c: 2)
H["Brainsurge"] = dict(cast=lambda g, p, c, x: brainstorm(g, p, c, x, 4, 2), want=lambda g, p, c: 3)
H["Fact or Fiction"] = dict(cast=lambda g, p, c, x: (g.draw(p, 2), p.gy.append(c)), want=lambda g, p, c: 4)


def epiphany(g, p, c, x):
    g.draw(p, x)
    for _ in range(min(x, len(p.hand))):
        d = max(p.hand, key=lambda k: (k.land and len(p.lands()) >= 6, -g.want(p, k)))
        p.hand.remove(d)
        p.gy.append(d)
    g.token(p, "Spirit", 1, 1, {"flying"}, min(x, 3))
    p.gy.append(c)


H["Occult Epiphany"] = dict(cast=epiphany)


# Teferi's Reproach phases out an opponent's board; the AI has no use for it yet, so it is never cast.
H["Teferi's Reproach"] = dict(want=lambda g, p, c: -1, cast=lambda g, p, c, x: p.gy.append(c))
strip("Teferi's Reproach", "cast")


# ---------------- vault upgrade cards for this deck (Top 14 swaps) ----------------
def divergent(g, p, c, x):
    fod, avg = fodder(g, p)
    fod = [f for f in fod if f.creature]
    targets = fod[:1]
    best = g.best_target(p, [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw
                             and g.threat(z) > lib_creature_value(o) + 2])
    targets += [best] if best else fod[1:2]
    for t in targets:
        o, own = t.ctrl, t.owner
        g.log(f"{p} Divergent Transformations on {t} ({o})")
        g.leave(t, "exile")
        for h in reveal_until(g, own, is_creature, rest="shuffle"):
            g.enter(o, h, owner=own)
    p.gy.append(c)


def divergent_want(g, p, c):
    fod, _ = fodder(g, p)
    return 7 if [f for f in fod if f.creature] else -1


def undaunted(g, p, c):
    cost = dict(c.cost, gen=max(0, c.cost["gen"] - len(p.opponents())))
    if p.can_pay(cost):
        w = divergent_want(g, p, c)
        if w > 0:
            return cost, None, w, 0
    return None


H["Divergent Transformations"] = dict(cast=divergent, want=divergent_want, alt=undaunted)


def oath_static(g, p, y):
    p.flags["pw_twice"] = True


def oath_etb(g, p, y):
    pass  # blink is ignored (no good target in this deck most of the time)


def jace_pw_twice(g, p, y):
    jace_pw(g, p, y)
    if p.flags.get("pw_twice") and y in p.bf:
        jace_pw(g, p, y)


H["Oath of Teferi"] = dict(static=oath_static, leaves=lambda g, p, y, to: p.flags.pop("pw_twice", None))
H["Jace, Multiverse Architect"]["pw"] = jace_pw_twice


def agent_etb(g, p, y):
    t = g.best_target(p, [z for o in p.opponents() for z in o.bf if "hexproof" not in z.kw and not z.card.land])
    if t:
        g.log(f"{p} Agent of Treachery steals {t}")
        t.ctrl.bf.remove(t)
        t.ctrl = p
        p.bf.append(t)


H["Agent of Treachery"] = dict(etb=agent_etb)


def chaos_warp(g, p, c, x):
    t = g.best_target(p, [z for o in p.opponents() for z in o.bf if "hexproof" not in z.kw and not z.card.land])
    if t:
        o = t.owner
        g.log(f"{p} Chaos Warps {t}")
        g.leave(t, "library")
        g.rng.shuffle(o.library)
        if o.library and o.library[-1].permanent:
            g.enter(t.ctrl if not t.ctrl.lost else o, o.library.pop())
    p.gy.append(c)


def chaos_want(g, p, c):
    t = g.best_target(p, [z for o in p.opponents() for z in o.bf if "hexproof" not in z.kw and not z.card.land])
    return 3 + g.threat(t) * 0.5 if t and g.threat(t) >= 7 else -1


H["Chaos Warp"] = dict(cast=chaos_warp, want=chaos_want)


def inferno(g, p, y):
    left = 3
    for z in sorted([z for o in p.opponents() for z in o.creatures()], key=lambda z: -g.threat(z)):
        need = max(1, z.T - z.dmg)
        if need <= left and not z.indestructible:
            z.dmg += need
            left -= need
    if left:
        o = g.leader(p)
        if o:
            g.lose_life(o, left)
    g.check()


H["Inferno Titan"] = dict(etb=inferno, attack=inferno)


def sun_titan(g, p, y):
    cs = [c for c in p.gy if c.permanent and c.cmc <= 3]
    if cs:
        c = max(cs, key=lambda c: (not c.land, c.cmc))
        p.gy.remove(c)
        g.enter(p, c)


H["Sun Titan"] = dict(etb=sun_titan, attack=sun_titan)


def sphinx_end(g, p, y):
    """Extra beginning phase after the second main phase: untap, upkeep, draw, then one more main phase."""
    if y.tags.get("extra") == g.round:
        return
    y.tags["extra"] = g.round
    for z in p.bf:
        z.tapped = False
    for z in list(p.bf):
        for e in z.card.effects:
            if e.trigger == "upkeep":
                g.effect(p, e, z)
        f = g.hook(z.name, "upkeep")
        if f and z in p.bf and z is not y:
            f(g, p, z)
    g.draw(p)
    g.main_phase(p)


H["Sphinx of the Second Sun"] = dict(end=sphinx_end)


def tempt(g, p, c, x):
    g.token(p, "Elemental", 1, 1, {"haste"}, x)  # opponents almost always decline
    p.gy.append(c)


H["Tempt with Vengeance"] = dict(cast=tempt)
