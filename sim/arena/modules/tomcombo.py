"""Tom's Bombs combo lines (vault: tom-bombadil), on top of the Saga engine in tom.py.

Infinite mana: Freed from the Real or Pemmin's Aura on a creature that taps for 2+ mana (Sage of the Maze,
Bloom Tender / Faeburrow Elder with 2+ colours among your permanents, Sanctum Weaver with 2+ enchantments),
once the creature can tap. Also There and Back Again's chapter III with Clockspinning in hand and 8 mana
(remove/re-add the lore counter for a second Smaug, legend rule, 14 Treasures a lap). Opponents get one
instant-speed answer at the creature when the Aura is cast, and may counter the outlet.
Outlets with infinite mana: Fireball and Crackle with Power (every opponent), Clockspinning with buyback +
All Will Be One, Helix Pinnacle (100 counters, wins at the next upkeep if it survives). Without an outlet the
deck tutors for one (Demonic Tutor, Muddle the Mixture's transmute -> Crackle, Perplex's -> a missing Aura);
tutors in general fetch the missing combo piece first.
Maze's End: {3}, tap, return it: fetch a Gate with a new name; ten different Gates wins. Played as the land
drop when it can untap the same turn (Amulet of Vigor, Spelunking, untapped Archelos). Hour of Promise,
Circuitous Route, Navigation Orb and Crop Rotation fetch Gates (and Maze's End). Gond Gate untaps Gates.
Sage of the Maze's Gate army: animates Gates as 2xGates X/X haste attackers (one more per two spare
Gates), with Basilisk Gate's pump and The Black Gate's unblockable.
Enchantress draws (Enchantress's Presence, Satyr Enchanter, Sythis, Eidolon of Blossoms, Setessan Champion),
Herald of the Pantheon and Jukai Naturalist discounts, Destiny Spinner (no counters on creature and
enchantment spells), All Will Be One damage for every lore and +1/+1 counter.
Not modelled: Hex Parasite and Power Conduit counter tricks, Weaver of Harmony copies, Goldberry, Azusa's
extra land, Thran Portal, Gateway Plaza's {1}.
"""
import cards
import engine
from engine import HOOKS
from modules.jace import strip
import modules.tom as TOM

H = HOOKS
AURAS = ("Freed from the Real", "Pemmin's Aura")
HOSTS = ("Sage of the Maze", "Bloom Tender", "Faeburrow Elder", "Sanctum Weaver")
OUTLETS = ("Fireball", "Crackle with Power", "Helix Pinnacle")
INF = 60  # 'infinite' mana for a turn


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def stamp(g):
    return (g.round, id(g.active))


strip("Weaver of Harmony", "static")  # 'other enchantment creatures +1/+1' read as a team anthem
for _n in ("Enchantress's Presence", "Eidolon of Blossoms", "Satyr Enchanter", "Setessan Champion",
           "Sythis, Harvest's Hand", "Herald of the Pantheon"):
    strip(_n, "static")

_prev_card = cards.card


def _card_tom(name, ident="WUBRG"):
    c = _prev_card(name, ident)
    if name == "Sage of the Maze" and not c.produces:
        c.produces, c.mana_amt = tuple("WUBRG"), 2
    elif name in ("Bloom Tender", "Faeburrow Elder", "Sanctum Weaver") and not c.produces:
        c.produces, c.mana_amt = tuple("WUBRG"), 1
    if name in OUTLETS + AURAS + ("Clockspinning",):
        c.imp = 6
    return c


cards.card = _card_tom
engine.card = _card_tom


# ---------------- mana ----------------
def colours(p):
    cols = set()
    for x in p.bf:
        if not x.card.land:
            cols |= {k for k in "WUBRG" if x.card.cost.get(k)}
    return len(cols)


def enchantments(p):
    return sum(1 for x in p.bf if "Enchantment" in x.card.types)


def host_amt(p, x):
    if x.name == "Sage of the Maze":
        return 2
    if x.name in ("Bloom Tender", "Faeburrow Elder"):
        return max(1, colours(p))
    if x.name == "Sanctum Weaver":
        return max(1, enchantments(p))
    return x.card.mana_amt


_sources = engine.Player.sources


def _sources_tom(self):
    out = _sources(self)
    return [(x, cols, host_amt(self, x) if x.name in HOSTS else n) for x, cols, n in out]


engine.Player.sources = _sources_tom


# ---------------- entering untapped ----------------
def is_gate(c):
    return "Gate" in c.subtypes


def untaps_on_entry(p, x):
    if any(z.name == "Amulet of Vigor" for z in p.bf):
        return True
    if x.card.land and any(z.name == "Spelunking" for z in p.bf):
        return True
    if is_gate(x.card) and any(z.name == "Gond Gate" for z in p.bf if z is not x):
        return True
    return any(z.name == "Archelos, Lagoon Mystic" and not z.tapped and z is not x for z in p.bf)


_enter = engine.Game.enter


def _enter_tom(self, p, c, *a, **kw):
    x = _enter(self, p, c, *a, **kw)
    if x is None or x not in p.bf:
        return x
    if x.tapped and untaps_on_entry(p, x):
        x.tapped = False
    if "Enchantment" in c.types:
        for z in list(p.bf):
            if z.name in ("Eidolon of Blossoms", "Setessan Champion") and (z is not x or z.name == "Eidolon of Blossoms"):
                if z.name == "Setessan Champion":
                    z.counters += 1
                    awbo(self, p, 1)
                self.draw(p)
    return x


engine.Game.enter = _enter_tom


# ---------------- enchantress, discounts, Destiny Spinner, All Will Be One ----------------
_spellcast = engine.Game.spellcast


def _spellcast_tom(self, p, c):
    _spellcast(self, p, c)
    if "Enchantment" not in c.types or p.lost or self.winner:
        return
    for z in list(p.bf):
        if z.name in ("Enchantress's Presence", "Satyr Enchanter"):
            self.draw(p)
        elif z.name == "Sythis, Harvest's Hand":
            self.gain(p, 1)
            self.draw(p)
        elif z.name == "Herald of the Pantheon":
            self.gain(p, 1)


engine.Game.spellcast = _spellcast_tom


def ench_discount(g, p, c):
    if "Enchantment" not in c.types:
        return 0
    return sum(1 for z in p.bf if z.name in ("Herald of the Pantheon", "Jukai Naturalist"))


_total = engine.Player.total_cost


def _total_tom(self, c):
    cost = _total(self, c)
    k = ench_discount(self.g, self, c)
    if k:
        cost = dict(cost, gen=max(0, cost["gen"] - k))
    return cost


engine.Player.total_cost = _total_tom

_counter_check = engine.Game.counter_check


def _counter_check_tom(self, p, c):
    if ({"Creature", "Enchantment"} & c.types) and any(z.name == "Destiny Spinner" for z in p.bf):
        return False
    return _counter_check(self, p, c)


engine.Game.counter_check = _counter_check_tom


def awbo(g, p, n):
    if n <= 0 or p.lost:
        return
    for z in p.bf:
        if z.name == "All Will Be One":
            o = g.leader(p)
            if o:
                g.lose_life(o, n, z)
    g.check()


_add_lore = TOM.add_lore


def _add_lore_awbo(g, p, y, n=1):
    for _ in range(n):
        if y not in p.bf or y.tags.get("done") or p.lost or g.winner:
            return
        awbo(g, p, 1)
        _add_lore(g, p, y, 1)


TOM.add_lore = _add_lore_awbo


# ---------------- infinite mana and outlets ----------------
def inf_on(g, p):
    return p.flags.get("inf") == stamp(g)


def kill_all(g, p, why):
    g.log(f"{p}: {why}")
    for o in p.opponents():
        g.lose_life(o, 999)
    g.check()


def fireball(g, p, c, x):
    if inf_on(g, p):
        return kill_all(g, p, "Fireball for infinite")
    lethal = [o for o in p.opponents() if o.life <= x]
    if lethal:
        g.lose_life(min(lethal, key=lambda o: o.life), x)
        g.check()
        return
    cs = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= x and "hexproof" not in z.kw]
    if cs:
        g.damage(max(cs, key=g.threat), x)
        g.check()


def fireball_want(g, p, c):
    if inf_on(g, p):
        return 60
    x = p.max_x(c.cost)
    if any(o.life <= x for o in p.opponents()):
        return 30
    cs = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= x and g.threat(z) >= 7]
    return 3 + x * 0.3 if cs and x >= 4 else -1


def crackle(g, p, c, x):
    if inf_on(g, p):
        return kill_all(g, p, "Crackle with Power for infinite")
    opps = sorted(p.opponents(), key=lambda o: o.life)[:x]
    for o in opps:
        g.lose_life(o, 5 * x)
    g.check()


def crackle_want(g, p, c):
    if inf_on(g, p):
        return 60
    x = p.max_x(c.cost)
    if x >= 1 and any(o.life <= 5 * x for o in p.opponents()):
        return 25
    return -1


def helix_activate(g, p, y):
    if y.tags.get("tower", 0) >= 100:
        return False
    if inf_on(g, p):
        y.tags["tower"] = 100
        g.log(f"{p}: Helix Pinnacle to 100")
        return True
    spare = p.mana_available() - g.reserve(p) - 2
    if g.phase == "main2" and spare > 0:
        p.pay({"gen": spare, "X": False})
        y.tags["tower"] = y.tags.get("tower", 0) + spare
        return True
    return False


def helix_upkeep(g, p, y):
    if y.tags.get("tower", 0) >= 100:
        g.win(p, "Helix Pinnacle")


def clock_inf(g, p, c, x):
    if inf_on(g, p) and any(z.name == "All Will Be One" for z in p.bf):
        return kill_all(g, p, "Clockspinning with buyback + All Will Be One")
    return TOM.clockspinning(g, p, c, x)


def clock_want(g, p, c):
    if inf_on(g, p) and any(z.name == "All Will Be One" for z in p.bf):
        return 60
    if inf_on(g, p):
        return -1
    # keep it for There and Back Again's chapter III
    if any(z.name == "There and Back Again" for z in p.bf) or any(k.name == "There and Back Again" for k in p.hand):
        return -1
    return TOM.clock_want(g, p, c)


reg("Fireball", cast=fireball, want=fireball_want)
reg("Crackle with Power", cast=crackle, want=crackle_want)
reg("Helix Pinnacle", activate=helix_activate, upkeep=helix_upkeep,
    want=lambda g, p, c: 60 if inf_on(g, p) else (2 if g.round >= 6 else -1))
reg("Clockspinning", cast=clock_inf, want=clock_want)
reg("All Will Be One", want=lambda g, p, c: 60 if inf_on(g, p) and any(k.name == "Clockspinning" for k in p.hand) else None)


def host_ok(p, x):
    if x.name not in HOSTS or x not in p.bf:
        return False
    if x.name in ("Bloom Tender", "Faeburrow Elder"):
        return colours(p) >= 2 and "U" in "".join(k for z in p.bf if not z.card.land for k in "WUBRG" if z.card.cost.get(k))
    if x.name == "Sanctum Weaver":
        return enchantments(p) >= 2
    return True


def aura_cast(g, p, c, x):
    hosts = [z for z in p.creatures() if z.name in HOSTS]
    if not hosts:
        g.enter(p, c)
        return
    h = max(hosts, key=lambda z: (not z.sick, z.name == "Sage of the Maze"))
    if g.instant_answer(h):
        p.gy.append(c)
        return
    a = g.enter(p, c)
    a.tags["host"] = h
    g.log(f"{p}: {c.name} on {h}")
    try_combo(g, p)


def aura_want(g, p, c):
    if any(z.name in HOSTS for z in p.creatures()) and not any(z.name in AURAS for z in p.bf):
        return 20
    return -1


for _n in AURAS:
    reg(_n, cast=aura_cast, want=aura_want)


def aura_live(g, p):
    for a in p.bf:
        if a.name in AURAS:
            h = a.tags.get("host")
            if h is not None and h in p.bf and not h.sick and host_ok(p, h):
                return True
    return False


def taba_ch3(g, p, y):
    TOM.token_ch("Smaug", 6, 6, ("flying", "haste"))(g, p, y)
    if any(k.name == "Clockspinning" for k in p.hand) and p.can_pay({"gen": 6, "X": False, "U": 2}):
        p.pay({"gen": 6, "X": False, "U": 2})
        g.log(f"{p}: There and Back Again + Clockspinning: endless Smaugs and Treasures")
        start_inf(g, p)


H.setdefault("There and Back Again", {})["ch3"] = taba_ch3


def start_inf(g, p):
    if inf_on(g, p):
        return
    p.flags["inf"] = stamp(g)
    p.mana_bonus = max(p.mana_bonus, INF)


def try_combo(g, p):
    if p.lost or g.winner or g.active is not p or g.phase not in ("main1", "main2"):
        return
    if aura_live(g, p):
        if not inf_on(g, p):
            g.log(f"{p}: infinite mana online")
        start_inf(g, p)
    if not inf_on(g, p):
        return
    p.mana_bonus = max(p.mana_bonus, INF)
    # outlets
    for name in ("Fireball", "Crackle with Power"):
        c = next((k for k in p.hand if k.name == name), None)
        if c:
            g.cast(p, c, x=99, free=True)
            if g.winner or p.lost:
                return
    if any(z.name == "All Will Be One" for z in p.bf):
        c = next((k for k in p.hand if k.name == "Clockspinning"), None)
        if c:
            g.cast(p, c, free=True)
            if g.winner or p.lost:
                return
    # tutor for an outlet
    if not any(k.name in OUTLETS for k in p.hand) and not any(z.name == "Helix Pinnacle" for z in p.bf):
        sg = next((z for z in p.bf if z.name == "Sterling Grove"), None)
        hx = next((k for k in p.library if k.name == "Helix Pinnacle"), None)
        if sg and hx:
            g.leave(sg, "gy")
            p.library.remove(hx)
            p.library.append(hx)
            g.log(f"{p}: Sterling Grove puts Helix Pinnacle on top")
        dt = next((k for k in p.hand if k.name == "Demonic Tutor"), None)
        out = next((k for k in reversed(p.library) if k.name in ("Fireball", "Crackle with Power")), None)
        if dt and out:
            p.hand.remove(dt)
            p.gy.append(dt)
            p.library.remove(out)
            p.hand.append(out)
            g.log(f"{p}: Demonic Tutor for {out.name}")
            return try_combo(g, p)
        mu = next((k for k in p.hand if k.name == "Muddle the Mixture"), None)
        cr = next((k for k in p.library if k.name == "Crackle with Power"), None)
        if mu and cr and g.phase in ("main1", "main2"):
            p.hand.remove(mu)
            p.gy.append(mu)
            p.library.remove(cr)
            p.hand.append(cr)
            g.log(f"{p}: Muddle the Mixture transmutes for Crackle with Power")
            return try_combo(g, p)


# ---------------- tutors pick the missing piece ----------------
def tom_pick(g, p):
    have = {k.name for k in p.hand} | {z.name for z in p.bf}
    lib = {c.name: c for c in p.library}
    host = any(n in have for n in HOSTS)
    aura = any(n in have for n in AURAS)
    outlet = any(n in have for n in OUTLETS)
    order = []
    if host and aura and not outlet:
        order = ["Fireball", "Crackle with Power", "Helix Pinnacle"]
    elif host and not aura:
        order = list(AURAS)
    elif aura and not host:
        order = ["Sage of the Maze", "Sanctum Weaver", "Bloom Tender", "Faeburrow Elder"]
    elif "Maze's End" not in have:
        order = ["Maze's End"]
    order += list(AURAS) + ["Sage of the Maze", "Amulet of Vigor", "There and Back Again"]
    for n in order:
        if n in lib:
            return lib[n]
    return None


def sterling_activate(g, p, y):
    """Sterling Grove: sac to put the missing enchantment piece on top (an Aura, or Helix Pinnacle)."""
    if g.phase != "main2" or not p.can_pay({"gen": 1, "X": False}):
        return False
    want = None
    have = {k.name for k in p.hand} | {z.name for z in p.bf}
    if any(n in have for n in HOSTS) and not any(n in have for n in AURAS):
        want = next((c for c in p.library if c.name in AURAS), None)
    if want is None:
        return False
    p.pay({"gen": 1, "X": False})
    g.leave(y, "gy")
    p.library.remove(want)
    p.library.append(want)
    g.log(f"{p}: Sterling Grove puts {want.name} on top")
    return True


reg("Sterling Grove", activate=sterling_activate)
strip("Sterling Grove", "act")


def perplex_transmute(g, p):
    """Perplex (mana value 3) finds a missing Aura or Sage; Muddle (2) finds Crackle or Sanctum Weaver."""
    have = {k.name for k in p.hand} | {z.name for z in p.bf}
    for name, cost, picks in (("Perplex", {"gen": 1, "X": False, "U": 1, "B": 1},
                               (AURAS if any(n in have for n in HOSTS) else ("Sage of the Maze",) + AURAS)),
                              ("Muddle the Mixture", {"gen": 1, "X": False, "U": 2},
                               (("Crackle with Power",) if any(n in have for n in AURAS) and any(n in have for n in HOSTS)
                                else ("Sanctum Weaver",)))):
        k = next((c for c in p.hand if c.name == name), None)
        if not k:
            continue
        if picks is AURAS and any(n in have for n in AURAS):
            continue
        t = next((c for n in picks for c in p.library if c.name == n and n not in have), None)
        if t and p.can_pay(cost) and p.mana_available() - 3 >= 2:
            p.pay(cost)
            p.hand.remove(k)
            p.gy.append(k)
            p.library.remove(t)
            p.hand.append(t)
            g.log(f"{p}: {name} transmutes for {t.name}")
            return


# ---------------- Maze's End and Gates ----------------
def gate_names(p):
    return {z.name for z in p.lands() if is_gate(z.card)}


def fetch_gate(g, p, tapped=None):
    names = gate_names(p)
    cs = [c for c in p.library if is_gate(c) and c.name not in names]
    if not cs:
        return None
    cs.sort(key=lambda c: (c.name == "Gond Gate", c.name == "Basilisk Gate", c.name == "The Black Gate", c.tapped_land == 0), reverse=True)
    c = cs[0]
    p.library.remove(c)
    x = g.enter(p, c, from_cast=False)
    if tapped and x is not None and not untaps_on_entry(p, x):
        x.tapped = True
    g.rng.shuffle(p.library)
    return x


def maze_activate(g, p, y):
    if y.tapped:
        return False
    y.tapped = True
    if not p.can_pay({"gen": 3, "X": False}):
        y.tapped = False
        return False
    p.pay({"gen": 3, "X": False})
    g.leave(y, "hand")
    got = fetch_gate(g, p)
    g.log(f"{p}: Maze's End fetches {got.name if got else 'nothing'} ({len(gate_names(p))} Gates)")
    if len(gate_names(p)) >= 10:
        g.win(p, "Maze's End: ten different Gates")
    return True


reg("Maze's End", activate=maze_activate)


def route(n, any_land=False):
    def cast(g, p, c, x):
        for _ in range(n):
            maze = next((k for k in p.library if k.name == "Maze's End"), None)
            if maze and not any(k.name == "Maze's End" for k in p.hand) and not any(z.name == "Maze's End" for z in p.bf) and any_land:
                p.library.remove(maze)
                z = g.enter(p, maze, from_cast=False)
                continue
            if fetch_gate(g, p, tapped=True) is None:
                break
    return cast


reg("Circuitous Route", cast=route(2))
reg("Hour of Promise", cast=route(2, any_land=True))


def crop_rotation(g, p, c, x):
    lands = sorted(p.lands(), key=lambda z: (is_gate(z.card), z.name == "Maze's End", not z.tapped))
    if not lands:
        return
    g.leave(lands[0], "gy")
    route(1, any_land=True)(g, p, c, x)


reg("Crop Rotation", cast=crop_rotation, want=lambda g, p, c: 5 if g.phase == "main1" and p.lands() and
    not any(z.name == "Maze's End" for z in p.bf) and not any(k.name == "Maze's End" for k in p.hand) else -1)


def orb_activate(g, p, y):
    if y.tapped or not p.can_pay({"gen": 2, "X": False}) or p.mana_available() - 3 < g.reserve(p):
        return False
    y.tapped = True
    p.pay({"gen": 2, "X": False})
    g.leave(y, "gy")
    fetch_gate(g, p, tapped=True)
    cs = [c for c in p.library if is_gate(c) and c.name not in gate_names(p)]
    if cs:
        c = cs[0]
        p.library.remove(c)
        p.hand.append(c)
    return True


reg("Navigation Orb", activate=orb_activate)


def sage_activate(g, p, y):
    """Gate army: animate Gates as 2xGates X/X haste attackers in main 1."""
    if g.phase != "main1" or y.tapped or y.sick or y.tags.get("army") == stamp(g):
        return False
    gates = [z for z in p.lands() if is_gate(z.card)]
    x = 2 * len(gates)
    free = [z for z in gates if not z.tapped]
    k = (len(free) + 1) // 2
    if x < 6 or k < 1:
        return False
    y.tags["army"] = stamp(g)
    y.tapped = True
    animated = free[:k]
    spent = free[k:2 * k - 1]
    for z in animated + spent:
        z.tapped = True
    for z in animated:
        t = g.token(p, "Gate Citizen", x, x, {"haste"})
        for tk in t:
            tk.sick = False
            tk.tags["land"] = z
            tk.tags["gate_army"] = True
    toks = [t for t in p.creatures() if t.tags.get("gate_army")]
    for z in p.lands():
        if z.name == "Basilisk Gate" and not z.tapped and toks and p.can_pay({"gen": 2, "X": False}):
            z.tapped = True
            p.pay({"gen": 2, "X": False})
            toks[0].eot_pump = (toks[0].eot_pump[0] + len(gates), toks[0].eot_pump[1] + len(gates))
        if z.name == "The Black Gate" and not z.tapped and toks and p.can_pay({"gen": 1, "X": False, "B": 1}):
            z.tapped = True
            p.pay({"gen": 1, "X": False, "B": 1})
            toks[0].tags["unblockable_round"] = stamp(g)
    g.log(f"{p}: Sage of the Maze animates {k} Gates as {x}/{x}")

    def gone():
        for t in [t for t in p.bf if t.tags.get("gate_army")]:
            p.bf.remove(t)
    g.delayed.append(gone)
    return True


def army_leaves(g, p, y, to):
    if y.tags.get("gate_army") and to == "gy":
        land = y.tags.get("land")
        if land is not None and land in p.bf:
            g.leave(land, "gy")


reg("Sage of the Maze", activate=sage_activate)
reg("Gate Citizen", leaves=army_leaves)


# ---------------- Tom's main phase ----------------
_main = engine.Game.main_phase


def _main_tom(self, p):
    if not any(c.name == "Tom Bombadil" for c in p.cmdrs):
        return _main(self, p)
    p.flags["tutor_pick"] = tom_pick
    if self.phase == "main1" and not p.land_played:
        maze = next((k for k in p.hand if k.name == "Maze's End"), None)
        quick = any(z.name in ("Amulet of Vigor", "Spelunking") for z in p.bf) or \
            any(z.name == "Archelos, Lagoon Mystic" and not z.tapped for z in p.bf)
        if maze and quick:
            p.hand.remove(maze)
            p.land_played = True
            self.enter(p, maze)
    try_combo(self, p)
    if self.winner or p.lost:
        return
    if self.phase == "main1":
        perplex_transmute(self, p)
    r = _main(self, p)
    if not (self.winner or p.lost):
        try_combo(self, p)
    return r


engine.Game.main_phase = _main_tom
