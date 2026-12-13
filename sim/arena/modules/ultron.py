"""Ultron the Annihilator (vault: ultron-the-annihilator, "Ultron: Age of Annihilation"), plus artifact-aristocrat
cards for every deck.

Events added here (engine wrappers, so they work for any deck):
    art_gy(g, p, perm, art)   an artifact of p's went to p's graveyard from the battlefield (tokens and spent
                              Treasures included). Ultron the Annihilator drains 1, Ultron's Auxiliary grows.
    tok_made(g, p, perm, tok) p created a token (Mirkwood Bats drains 1, Idol of Oblivion can draw).
    villain(g, p, perm, new)  a Villain entered under p's control (Doom Reigns Supreme).
sac(g, p, x) is the one way this module sacrifices: Bats (token), Kingpin, Wilson Fisk (two Treasures once a turn),
Hammerhead counters.

Robot Villain tokens (Ultron, Doctor Doom's Doombots, Myr Battlesphere's Myr) are real artifact tokens with
subtypes. Sac outlets: Hammerhead (free; at end step spends spare Treasures/Food when a payoff is out, and sacs
creatures in response to a wipe), Kingpin's Enforcers, Trading Post, Rat King, Pale Piper, Skullclamp on fodder,
Deadly Dispute / Nasty End pay their sacrifice. Affinity for artifacts, Metalwork Colossus and Foundry Inspector
reduce costs. Big Mother Mouser, Steel Overseer, Darksteel Juggernaut, Graaz, Duplicant, All Is Dust, Myr
Retriever / Workshop Assistant, Ichor Wellspring, Coin of Mastery, Forsaken Monument ({C} doubling as bonus mana
on your turn), Foundry of the Consuls, Myr Battlesphere's attack, Ultron, Machine Overlord (+1/+1 team approx).
Not modelled: Smokestack, Shimmer Myr's flash, Buried Ruin, Molecule Man's miracle, Doom Reigns Supreme's free
spells (draws 2 instead), Graaz/Juggernaut must-attack, Living Brain animating.
"""
import engine
from engine import HOOKS, Game, Player, _token_card
from modules.jace import strip

H = HOOKS


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def is_art(x):
    return "Artifact" in x.card.types


def fire(g, p, what, *a):
    for y in list(p.bf):
        f = g.hook(y.name, what)
        if f and y in p.bf:
            f(g, p, y, *a)


# ---------------- engine wrappers ----------------
_leave = Game.leave


def _leave_w(self, x, to="gy"):
    p = x.ctrl
    art = x in p.bf and is_art(x) and to == "gy"
    _leave(self, x, to)
    if art and not p.lost:
        fire(self, p, "art_gy", x)


Game.leave = _leave_w

_pay = Player.pay


def _pay_w(self, cost, x=0):
    before = [y for y in self.bf if y.name == "Treasure"]
    ok = _pay(self, cost, x)
    if ok:
        for t in before:
            if t not in self.bf:
                fire(self.g, self, "art_gy", t)
                fire(self.g, self, "tok_sac", t)
    return ok


Player.pay = _pay_w

_enter = Game.enter


def _enter_w(self, p, c, token=False, *a, **kw):
    x = _enter(self, p, c, token, *a, **kw)
    if token:
        p.flags["tok_turn"] = self.turn
        fire(self, p, "tok_made", x)
    if "Villain" in c.subtypes and x in p.bf:
        fire(self, p, "villain", x)
    return x


Game.enter = _enter_w

_respond = Game.respond


def _respond_w(self, o, event, info):
    if event == "wipe" and any(y.name == HAMMER for y in o.bf) and payoff(o):
        for y in list(o.creatures()):
            if y.name != HAMMER and not y.indestructible and not y.is_commander:
                sac(self, o, y)
    return _respond(self, o, event, info)


Game.respond = _respond_w

AFFINITY = {"Panther Robot", "Frogmite", "Myr Enforcer", "Thoughtcast", "Somber Hoverguard"}
_total = Player.total_cost


def _total_w(self, c):
    cost = _total(self, c)
    cut = 0
    if c.name in AFFINITY:
        cut = sum(1 for y in self.bf if is_art(y))
    elif c.name == "Metalwork Colossus":
        cut = sum(y.card.cmc for y in self.bf if is_art(y) and not y.creature and not y.token)
    if cut:
        cost = dict(cost, gen=max(0, cost["gen"] - cut))
    return cost


Player.total_cost = _total_w


# ---------------- helpers ----------------
def robot(g, p, n=1, pw=2, tg=2, name="Robot Villain", subs=("Robot", "Villain"), kw=()):
    key = ("tok", name, pw, tg, tuple(kw), ("Artifact", "Creature"))
    c = engine._tok_cache.get(key)
    if c is None:
        c = _token_card(name, pw, tg, kw, ("Artifact", "Creature"))
        c.subtypes = set(subs)
    return [g.enter(p, c, token=True) for _ in range(n)]


def payoff(p):
    names = {y.name for y in p.bf}
    return bool(names & {"Ultron the Annihilator", "Mirkwood Bats", "Ultron's Auxiliary", "Kingpin, Wilson Fisk"})


FODDER_CARDS = {"Project Deathlok Soldier", "Myr Retriever", "Workshop Assistant", "Ichor Wellspring",
                "Doombot Harbinger", "Frogmite", "Doom's Servo-Guards", "Solemn Simulacrum"}


def fodder(g, p, creature=None, artifact=None, keep=()):
    out = []
    for y in p.bf:
        if y in keep or y.is_commander or y.card.land:
            continue
        if creature and not y.creature:
            continue
        if artifact and not is_art(y):
            continue
        if y.name in ("Treasure", "Food", "Clue", "Mutagen"):
            out.append((0 if y.name != "Treasure" else 1, y))
        elif y.token and y.creature and y.P <= 3 and not y.gear:
            out.append((2, y))
        elif y.name in FODDER_CARDS and not y.gear:
            out.append((3, y))
    out.sort(key=lambda t: t[0])
    return [y for _, y in out]


def sac(g, p, x):
    if x not in p.bf:
        return
    was_tok, was_cr = x.token, x.creature
    g.leave(x, "gy")
    if was_tok:
        fire(g, p, "tok_sac", x)
    if was_cr:
        fire(g, p, "cr_sac", x)
    for y in p.bf:
        if y.name == HAMMER and y is not x:
            y.counters += 1
            break
    g.check()


# ---------------- Ultron the Annihilator ----------------
ULTRON = "Ultron the Annihilator"
strip(ULTRON, "etb", "attack", "static")


def drain1(g, p, y, *a):
    for o in p.opponents():
        g.lose_life(o, 1)
    g.check()


reg(ULTRON, etb=lambda g, p, y: robot(g, p), attack=lambda g, p, y: robot(g, p), art_gy=drain1)
reg("Ultron's Auxiliary", art_gy=lambda g, p, y, a: setattr(y, "counters", y.counters + 1) if a is not y else None)
strip("Mirkwood Bats", "static", "etb")
reg("Mirkwood Bats", tok_made=drain1, tok_sac=drain1)


def drs(g, p, y, new):
    for o in p.opponents():
        g.lose_life(o, 1)
    g.gain(p, 1)
    y.counters += 1
    if y.counters >= 5 and y in p.bf:
        g.leave(y, "gy")
        g.draw(p, 2)  # stand-in for casting two spells off an opponent's library
    g.check()


reg("Doom Reigns Supreme", villain=drs)


def kingpin(g, p, y, x):
    if y.tags.get("kp") != g.turn:
        y.tags["kp"] = g.turn
        for _ in range(2):
            g.enter(p, engine._treasure(), token=True)


strip("Kingpin, Wilson Fisk", "static")
reg("Kingpin, Wilson Fisk", cr_sac=kingpin)

strip("Doctor Doom", "etb")
reg("Doctor Doom", etb=lambda g, p, y: robot(g, p, 2, 3, 3, "Doombot"))
strip("Myr Battlesphere", "etb")


def sphere_attack(g, p, y):
    myr = [z for z in p.bf if z.name == "Myr" and z.creature and not z.tapped and z is not y
           and not z.tags.get("atk_target")]
    t = y.tags.get("atk_target")
    if myr and t is not None and hasattr(t, "life"):
        for z in myr:
            z.tapped = True
        g.lose_life(t, len(myr))
        g.check()


reg("Myr Battlesphere", etb=lambda g, p, y: robot(g, p, 4, 1, 1, "Myr", ("Myr",)), attack=sphere_attack)

# ---------------- sac outlets ----------------
HAMMER = "Hammerhead, Maggia Boss"


def hammer_end(g, p, y):
    if not payoff(p):
        return
    spare = [z for z in p.bf if z.name in ("Food", "Clue", "Mutagen")]
    tre = [z for z in p.bf if z.name == "Treasure"]
    spare += tre[2:]
    for z in spare:
        sac(g, p, z)


reg(HAMMER, end=hammer_end)


def outlet(cost, creature=None, artifact=None, token=False, draw=1):
    def act(g, p, y):
        f = [z for z in fodder(g, p, creature, artifact, keep=(y,)) if (z.token or not token)]
        if not f or not p.can_pay(cost):
            return False
        if y.name == "Trading Post":
            y.tapped = True
        p.pay(cost)
        sac(g, p, f[0])
        g.draw(p, draw)
        return True
    return act


strip("Kingpin's Enforcers", "act")
reg("Kingpin's Enforcers", activate=outlet({"gen": 2, "B": 1, "X": False}))
strip("Trading Post", "act")
reg("Trading Post", activate=outlet({"gen": 1, "X": False}, artifact=True))
strip("Rat King, Pale Piper", "act")
reg("Rat King, Pale Piper", activate=outlet({"gen": 2, "X": False}, token=True))


def clamp(g, p, y):
    if y.tags.get("clamps", (None, 0))[0] == g.turn and y.tags["clamps"][1] >= 3:
        return False
    free = any(z.name == HAMMER for z in p.bf)
    f = [z for z in fodder(g, p, creature=True) if z.T <= 1 or free]
    if not f or not p.can_pay({"gen": 1, "X": False}):
        return False
    p.pay({"gen": 1, "X": False})
    t = y.tags.get("clamps", (g.turn, 0))
    y.tags["clamps"] = (g.turn, (t[1] if t[0] == g.turn else 0) + 1)
    sac(g, p, f[0])
    g.draw(p, 2)
    return True


reg("Skullclamp", activate=clamp)


def sac_spell(creature_only, draw, treasure=False, legend_bonus=False):
    def cast(g, p, c, x):
        f = fodder(g, p, creature=creature_only or None)
        if not f:
            pool = [z for z in p.bf if (z.creature if creature_only else (z.creature or is_art(z)))
                    and not z.is_commander and not z.card.land]
            if not pool:
                return
            f = [min(pool, key=g.threat)]
        legend = f[0].card.legendary
        sac(g, p, f[0])
        g.draw(p, draw + (1 if legend_bonus and legend else 0))
        if treasure:
            g.enter(p, engine._treasure(), token=True)

    def want(g, p, c):
        return 6 if fodder(g, p, creature=creature_only or None) else -1
    return dict(cast=cast, want=want)


reg("Deadly Dispute", **sac_spell(False, 2, treasure=True))
reg("Nasty End", **sac_spell(True, 2, legend_bonus=True))

# ---------------- bodies ----------------


def mouser_etb(g, p, y):
    y.counters = 2


def mouser_leaves(g, p, y, to):
    if to == "gy" and y.counters > 0:
        robot(g, p, y.counters, 1, 1, "Robot", ("Robot",))


reg("Big Mother Mouser", etb=mouser_etb, attack=lambda g, p, y: setattr(y, "counters", y.counters * 2),
    leaves=mouser_leaves)


def overseer(g, p, y):
    if y.sick:
        return False
    y.tapped = True
    for z in p.creatures():
        if is_art(z):
            z.counters += 1
    return True


reg("Steel Overseer", activate=overseer)


def jugg(g, p, y):
    n = sum(1 for z in p.bf if is_art(z))
    y.power = y.tough = n


reg("Darksteel Juggernaut", etb=jugg, combat_start=jugg, upkeep=jugg,
    static=lambda g, p, y: y.kw.add("indestructible"))


def graaz(g, p, y):
    for z in p.creatures():
        if z is not y and "graaz" not in z.tags:
            z.tags["graaz"] = (z.power, z.tough)
            z.power, z.tough = 5, 3


def graaz_leaves(g, p, y, to):
    for z in p.creatures():
        if "graaz" in z.tags:
            z.power, z.tough = z.tags.pop("graaz")


reg("Graaz, Unstoppable Juggernaut", etb=graaz, combat_start=graaz, leaves=graaz_leaves)

strip("Duplicant", "static", "etb")


def duplicant(g, p, y):
    ts = [z for o in p.opponents() for z in o.creatures() if not z.token]
    if ts:
        t = max(ts, key=g.threat)
        y.power, y.tough = t.P, t.T
        g.leave(t, "exile")


reg("Duplicant", etb=duplicant)


def colored(x):
    c = x.card
    if c.land:
        return False
    if any(c.cost.get(k) for k in "WUBRG"):
        return True
    if x.token and not is_art(x):
        return True  # Rats, Zombies, Goats, Spirits...
    return False


def dust_cast(g, p, c, x):
    for q in g.alive():
        for z in list(q.bf):
            if colored(z):
                g.leave(z, "gy")
    g.check()


def dust_want(g, p, c):
    theirs = sum(g.threat(z) for o in p.opponents() for z in o.bf if colored(z))
    mine = sum(g.threat(z) for z in p.bf if colored(z))
    return 7 if theirs - mine >= 12 else -1


strip("All Is Dust", "cast")
reg("All Is Dust", cast=dust_cast, want=dust_want)


def retriever(g, p, y, to):
    if to != "gy" or y.token:
        return
    arts = [c for c in y.owner.gy if "Artifact" in c.types and c is not y.card]
    if arts:
        best = max(arts, key=lambda c: c.cmc)
        y.owner.gy.take([best])
        y.owner.hand.append(best)


reg("Myr Retriever", leaves=retriever)
reg("Workshop Assistant", leaves=retriever)
reg("Ichor Wellspring", leaves=lambda g, p, y, to: g.draw(p, 1) if to == "gy" else None)


def coin(g, p, y):
    y.tapped = True
    g.enter(p, engine._treasure(), token=True)
    return True


reg("Coin of Mastery", activate=coin)


def monument_up(g, p, y):
    p.mana_bonus += sum(1 for z in p.bf if z.card.produces == ("C",) and not z.tapped) + \
        sum(1 for z in p.bf if z.name == "Sol Ring")


reg("Forsaken Monument", upkeep=monument_up)


def idol(g, p, y):
    if p.flags.get("tok_turn") == g.turn:
        y.tapped = True
        g.draw(p, 1)
        return True
    return False


strip("Idol of Oblivion", "act")
reg("Idol of Oblivion", activate=idol)


def consuls(g, p, y):
    if len(p.lands()) < 7 or p.hand and any(not c.land for c in p.hand if p.can_pay(p.total_cost(c))):
        return False
    y.tapped = True
    if not p.pay({"gen": 5, "X": False}):
        y.tapped = False
        return False
    g.leave(y, "gy")
    robot(g, p, 2, 1, 1, "Thopter", ("Thopter",), kw=("flying",))
    return True


reg("Foundry of the Consuls", activate=consuls)


def inspector(g, p, y):
    p.flags.setdefault("discount", {})[id(y)] = lambda g, q, c: 1 if "Artifact" in c.types else 0


reg("Foundry Inspector", static=inspector,
    leaves=lambda g, p, y, to: p.flags.get("discount", {}).pop(id(y), None))


def overlord(g, p, y):
    p.anthem[0] += 1
    p.anthem[1] += 1


def overlord_off(g, p, y, to):
    p.anthem[0] -= 1
    p.anthem[1] -= 1


reg("Ultron, Machine Overlord", static=overlord, leaves=overlord_off)
