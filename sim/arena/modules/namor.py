"""Namor the Sub-Mariner (vault: namor-merfolk, Namor: Atlantis Rising): mono-blue Merfolk go-wide.

Namor's power is the number of Merfolk you control, and every noncreature spell with blue pips makes that many
1/1 Merfolk tokens (counterspells cast on other turns too). Lords only pump OTHER Merfolk (Lord of Atlantis,
Master of the Pearl Trident, Merfolk Sovereign, Merrow Reejerey, Attuma; Mist Dancer +1/+0 and flying;
Patchwork Banner on Merfolk). Evasion is read at block time: Mist Dancer's team flying, Namor Scourge of the
Seas' flying for Merfolk with +1/+1 counters, islandwalk from Lord of Atlantis / Master of the Pearl Trident
(and Stonybrook Banneret) against anyone with an Island (Tideshaper Mystic makes one; Harbinger of the Seas
makes every nonbasic land an Island), Merfolk Sovereign's and Daughter of the Deep's one-target unblockable,
Mist-Cloaked Herald, Pym Particles. Card flow: Attuma (one card per player attacked), Svyelun, Coastal Piracy
and Bident of Thassa (a card per creature that connects), Daughter of the Deep and Atlantean Cavalry on the
second draw each turn, Summon: Leviathan (I bounces every non-Merfolk creature, II/III draw per attacking
Merfolk), Harmonized Crescendo (convoked in main 2), delve, Brainstorm, Thirst, Super Intelligence.

Back to Basics: nonbasic lands don't untap (Game.no_untap). Andrew's table rule (Dec 8 2026): when it
resolves, an opponent whose deck leans on nonbasic lands (10 or more) is locked out and scoops unless their
deck has blue removal that can answer it (bounce/exile/destroy a nonland permanent or enchantment, cast with
blue mana). Opponents with an answer keep playing under the real lock (their nonbasics stay tapped) and cast
the answer once they hold it and can pay. Decks with few nonbasics (mono-colour precons, Bears, Gandalf,
Man-At-Arms, Sauron, Ultron) shrug it off.
Harbinger of the Seas (tested as a swap): nonbasic lands tap only for {U}, and they count as Islands.

Not modelled: Kopala's tax, Merrow Reejerey's untap, Mist Dancer's encore, Idol's token condition,
Aetherize (defensive), Muddle's transmute, Extract Power's exact cards (drawn as three), Svyelun's ward.
"""
import re

import cards
import engine
from engine import HOOKS, Perm
from modules.jace import strip
from modules.doom import connive

H = HOOKS
NAMOR = "Namor the Sub-Mariner"
B2B = "Back to Basics"
BASIC = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}
LOCK_MIN_NONBASIC = 10


def reg(name, **kw):
    H.setdefault(name, {}).update(kw)


def flag(p, kind, y, fn):
    p.flags.setdefault(kind, {})[id(y)] = fn


def unflag(p, kind, y):
    p.flags.get(kind, {}).pop(id(y), None)


def is_merfolk(y):
    return y.creature and ("Merfolk" in y.card.subtypes or y.tags.get("merfolk"))


def merfolk(p):
    return [y for y in p.creatures() if is_merfolk(y)]


def merfolk_tokens(g, p, n):
    made = []
    for _ in range(n):
        t = g.token(p, "Merfolk", 1, 1)
        for x in t:
            x.tags["merfolk"] = True
        made += t
    return made


def basic(c):
    return c.name in BASIC or c.name.startswith("Snow-Covered")


# ---------------- card fixes (parser misreads) ----------------
for _n in ("Master of the Pearl Trident", "Merfolk Sovereign", "Merrow Reejerey"):
    strip(_n, "static")  # the parser read 'other Merfolk +1/+1' as a team anthem for every creature
for _n in ("Attuma, Atlantean Warlord", "Daughter of the Deep", "Namora, the Sea Queen", "Merfolk Windrobber"):
    strip(_n, "static")
for _n in ("Coastal Piracy", "Bident of Thassa"):
    strip(_n, "hit")
strip("Brainstorm", "cast")
strip("Thirst for Knowledge", "cast")
strip("Treasure Cruise", "cast")

_prev_card = cards.card


def _card_namor(name, ident="WUBRG"):
    c = _prev_card(name, ident)
    if name == B2B:
        c.imp = 6  # worth a counterspell: it's a game-ender at Andrew's table
    return c


cards.card = _card_namor
engine.card = _card_namor


# ---------------- lords and Namor's power ----------------
def lord(dp, dt, kw=None):
    def fn_for(y):
        return lambda host: (dp, dt) if host is not y and is_merfolk(host) else (0, 0)
    return dict(static=lambda g, p, y: flag(p, "gear_bonus", y, fn_for(y)),
                leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y))


for _n in ("Lord of Atlantis", "Master of the Pearl Trident", "Merfolk Sovereign", "Merrow Reejerey",
           "Attuma, Atlantean Warlord"):
    reg(_n, **lord(1, 1))
reg("Mist Dancer", **lord(1, 0))


def banner_static(g, p, y):
    if any("Merfolk" in c.subtypes for c in p.library + p.hand) or merfolk(p):
        flag(p, "gear_bonus", y, lambda host: (1, 1) if is_merfolk(host) else (0, 0))


reg("Patchwork Banner", static=banner_static, leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y))


def namor_static(g, p, y):
    flag(p, "gear_bonus", y, lambda host: (len(merfolk(p)), 0) if host is y else (0, 0))
    y.tags["threat"] = 3


def namor_cast_trigger(g, p, y, c):
    if "Creature" in c.types:
        return
    n = c.cost.get("U", 0)
    if n:
        merfolk_tokens(g, p, n)
        g.log(f"{p}: Namor makes {n} Merfolk")


reg(NAMOR, static=namor_static, leaves=lambda g, p, y, to: unflag(p, "gear_bonus", y), spellcast=namor_cast_trigger)


# ---------------- evasion ----------------
def has_island(g, o):
    if any("Island" in x.card.subtypes or x.name == "Island" for x in o.lands()):
        return True
    if harbinger_on(g) and any(not basic(x.card) for x in o.lands()):
        return True
    return False


def harbinger_on(g):
    return any(z.name == "Harbinger of the Seas" for q in g.alive() for z in q.bf)


def islandwalk(g, y):
    p = y.ctrl
    if y.name == "Stonybrook Banneret":
        return True
    return any(z.name in ("Lord of Atlantis", "Master of the Pearl Trident") and z is not y for z in p.bf)


_can_block = engine.Game.can_block


def _can_block_merfolk(self, b, y, o):
    if not _can_block(self, b, y, o):
        return False
    if y.tags.get("unblockable_round") == (self.round, id(self.active)):
        return False
    if not is_merfolk(y):
        return True
    p = y.ctrl
    fly = any(z.name == "Mist Dancer" and z is not y for z in p.bf) or \
        (y.counters > 0 and any(z.name == "Namor, Scourge of the Seas" and z is not y for z in p.bf))
    if fly and not ({"flying", "reach"} & b.kw):
        return False
    if islandwalk(self, y):
        tide = any(z.name == "Tideshaper Mystic" and not z.sick for z in p.bf) and self.active is p
        if tide or has_island(self, o):
            return False
    return True


engine.Game.can_block = _can_block_merfolk


def evasive(g, y):
    """True if nothing on the table can block y."""
    return all(not _can_block_merfolk(g, b, y, o) for o in y.ctrl.opponents() for b in o.creatures() if not b.tapped)


def make_unblockable(g, p, y):
    y.tags["unblockable_round"] = (g.round, id(g.active))


def best_unblock_target(g, p, skip=None):
    cs = [z for z in merfolk(p) if z is not skip and not z.tapped and not z.sick and not evasive(g, z)]
    return max(cs, key=lambda z: z.P, default=None)


def sovereign_combat(g, p, y):
    if y.tapped or y.sick:
        return
    t = best_unblock_target(g, p, skip=y)
    if t and t.P >= max(3, y.P + 1):
        y.tapped = True
        make_unblockable(g, p, t)


def daughter_combat(g, p, y):
    if y.tapped or y.sick or not p.can_pay({"gen": 0, "X": False, "U": 1}):
        return
    t = best_unblock_target(g, p, skip=y)
    if t and t.P >= max(3, y.P + 1) and p.mana_available() - 1 >= g.reserve(p):
        p.pay({"gen": 0, "X": False, "U": 1})
        y.tapped = True
        make_unblockable(g, p, t)


reg("Merfolk Sovereign", combat_start=sovereign_combat)
reg("Daughter of the Deep", combat_start=daughter_combat)
reg("Mist-Cloaked Herald", static=lambda g, p, y: y.kw.add("unblockable"))


def pym(g, p, c, x):
    t = best_unblock_target(g, p) or max((z for z in p.creatures() if not z.sick), key=lambda z: z.P, default=None)
    if t:
        make_unblockable(g, p, t)
        t.kw.add("vigilance")
    g.draw(p)


reg("Pym Particles", cast=pym, want=lambda g, p, c: 6 if g.phase == "main1" and best_unblock_target(g, p) else (3 if g.phase == "main2" else -1))

# Svyelun: indestructible with two other Merfolk
_indes = Perm.indestructible.fget


def _indes_svy(self):
    if _indes(self):
        return True
    return self.name == "Svyelun of Sea and Sky" and sum(1 for z in merfolk(self.ctrl) if z is not self) >= 2


Perm.indestructible = property(_indes_svy)


# ---------------- card flow ----------------
def attuma_on_attack(g, p, y):
    if not is_merfolk(y):
        return
    t = y.tags.get("atk_target")
    o = t if isinstance(t, engine.Player) else getattr(t, "ctrl", None)
    if o is None:
        return
    seen = p.flags.setdefault("_attuma", set())
    for z in p.bf:
        if z.name == "Attuma, Atlantean Warlord":
            key = (g.round, id(g.active), id(z), id(o))
            if key not in seen:
                seen.add(key)
                g.draw(p)


def second_draw(g, p, y, n):
    if p.drawn_turn == 2:
        if y.name == "Daughter of the Deep":
            merfolk_tokens(g, p, 1)
        else:
            y.counters += 1


def flow_static(kind, fn):
    return dict(static=lambda g, p, y: flag(p, kind, y, fn), leaves=lambda g, p, y, to: unflag(p, kind, y))


def attuma_static(g, p, y):
    flag(p, "gear_bonus", y, lambda host: (1, 1) if host is not y and is_merfolk(host) else (0, 0))
    flag(p, "on_attack", y, attuma_on_attack)


def attuma_leaves(g, p, y, to):
    unflag(p, "gear_bonus", y)
    unflag(p, "on_attack", y)


reg("Attuma, Atlantean Warlord", static=attuma_static, leaves=attuma_leaves)
for _n in ("Coastal Piracy", "Bident of Thassa"):
    reg(_n, **flow_static("on_hit", lambda g, p, y, o, n: g.draw(p)))

reg("Daughter of the Deep", draw=second_draw)
reg("Atlantean Cavalry", draw=second_draw)
reg("Super Intelligence", upkeep=lambda g, p, y: g.draw(p))
reg("Atlantean Skirmisher", attack=lambda g, p, y: connive(g, p, y))


def scourge_combat(g, p, y):
    cs = [z for z in p.creatures() if not z.sick and not z.tapped]
    if not cs:
        return
    t = next((z for z in sorted(cs, key=lambda z: -z.P) if is_merfolk(z) and z.counters == 0 and z is not y), None) or \
        max(cs, key=lambda z: z.P)
    connive(g, p, t)


reg("Namor, Scourge of the Seas", combat_start=scourge_combat)


def namora_activate(g, p, y):
    if y.tags.get("powered"):
        return False
    fresh = y.tags.get("entered") == (g.round, id(g.active))
    cost = {"gen": 2 if fresh else 5, "X": False, "U": 1}
    if not p.can_pay(cost) or p.mana_available() - (cost["gen"] + 1) < g.reserve(p):
        return False
    p.pay(cost)
    y.tags["powered"] = True
    y.counters += 1
    merfolk_tokens(g, p, 2)
    g.log(f"{p}: Namora powers up")
    return True


reg("Namora, the Sea Queen", activate=namora_activate, static=lambda g, p, y: y.tags.__setitem__("entered", (g.round, id(g.active))))


def wayfinder_etb(g, p, y):
    top = p.library[-3:]
    isl = [c for c in top if c.land and "Island" in (c.subtypes | {c.name})]
    for c in isl:
        p.library.remove(c)
        p.hand.append(c)


reg("Merfolk Wayfinder", etb=wayfinder_etb)


def leviathan_ch1(g, p, y):
    keep = {"Kraken", "Leviathan", "Merfolk", "Octopus", "Serpent"}
    for q in g.alive():
        for z in list(q.creatures()):
            if not (keep & z.card.subtypes) and not z.tags.get("merfolk") and "hexproof" not in z.kw:
                g.leave(z, "hand")
    g.log(f"{p}: Summon: Leviathan bounces every non-Merfolk creature")


def leviathan_draw(g, p, y):
    p.flags["_lev"] = (g.round, id(g.active))


def lev_on_attack(g, p, y):
    if p.flags.get("_lev") == (g.round, id(g.active)) and is_merfolk(y):
        g.draw(p)


reg("Summon: Leviathan", ch1=leviathan_ch1, ch2=leviathan_draw, ch3=leviathan_draw,
    static=lambda g, p, y: flag(p, "on_attack", y, lev_on_attack), leaves=lambda g, p, y, to: unflag(p, "on_attack", y))


# ---------------- spells ----------------
def delve_discount(g, p, c):
    return min(len(p.gy), c.cost["gen"]) if "delve" in c.kw else 0


def delve_exile(p, c):
    k = min(len(p.gy), c.cost["gen"])  # the spell itself goes to the graveyard after this
    for _ in range(max(0, k)):
        p.exile.append(p.gy.pop(0))


def cruise(g, p, c, x):
    delve_exile(p, c)
    g.draw(p, 3)


def dig(g, p, c, x):
    delve_exile(p, c)
    g.draw(p, 2)


def brainstorm(g, p, c, x):
    g.draw(p, 3)
    back = g.choose_discard(p, 2)
    for k in back:
        p.hand.remove(k)
        p.library.append(k)


def thirst(g, p, c, x):
    g.draw(p, 3)
    arts = [k for k in p.hand if "Artifact" in k.types]
    if arts:
        g.discard(p, [min(arts, key=lambda k: k.cmc)])
    else:
        g.discard(p, g.choose_discard(p, 2))


def unstable(g, p, c, x):
    g.draw(p)
    cs = p.creatures()
    if cs:
        connive(g, p, max(cs, key=lambda z: z.P))


def crescendo(g, p, c, x):
    g.draw(p, len(merfolk(p)))


def crescendo_discount(g, p, c):
    if c.name != "Harmonized Crescendo":
        return 0
    return min(c.cost["gen"], sum(1 for z in p.creatures() if not z.tapped))


def crescendo_want(g, p, c):
    if g.phase != "main2" or g.active is not p:
        return -1
    return 7 + len(merfolk(p)) * 0.3 if len(merfolk(p)) >= 3 else -1


def incursion(g, p, c, x):
    for z in [z for z in p.creatures() if not z.token]:
        t = g.enter(p, z.card, token=True, from_cast=False)
        if is_merfolk(z):
            t.tags["merfolk"] = True
    g.log(f"{p}: Multiversal Incursion copies the board")


def new_hero(g, p, c, x):
    g.draw(p, x)
    cs = [z for z in p.creatures() if not z.token and z.card.cmc <= x]
    if cs:
        z = max(cs, key=lambda z: g.threat(z))
        t = g.enter(p, z.card, token=True, from_cast=False)
        if is_merfolk(z):
            t.tags["merfolk"] = True


def atlantis_attacks(g, p, c, x):
    team = sum(z.P for z in p.creatures() if not z.tapped) >= 4
    g.token(p, "Leviathan", 6, 5, {"hexproof"})
    if team:
        for z in p.creatures():
            z.tapped = True
        for _ in range(2):
            cs = [z for o in p.opponents() for z in o.bf if not z.card.land and "hexproof" not in z.kw and "shroud" not in z.kw]
            t = g.best_target(p, cs) if cs else None
            if t:
                g.leave(t, "hand")


def peel(g, p, c, x):
    toks = [z for z in p.creatures() if z.token]
    cs = [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw and "shroud" not in z.kw]
    t = g.best_target(p, cs) if cs else None
    if t:
        if toks:
            g.leave(min(toks, key=lambda z: z.P), "hand")
        g.leave(t, "hand")


def peel_want(g, p, c):
    cs = [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw]
    t = g.best_target(p, cs) if cs else None
    return 3 + g.threat(t) * 0.4 if t and g.threat(t) >= 6 and any(z.token for z in p.creatures()) else -1


def quantum(g, p, c, x):
    g.do_removal(p, {"mode": "exile", "what": "creature"})
    p.gy.append(c)


def quantum_want(g, p, c):
    cs = g.removal_targets(p, {"mode": "exile", "what": "creature"})
    t = g.best_target(p, cs) if cs else None
    return 3 + g.threat(t) * 0.5 if t and g.threat(t) >= 6 else -1


def high_tide(g, p, c, x):
    p.mana_bonus += sum(1 for z in p.lands() if not z.tapped and (z.name == "Island" or "Island" in z.card.subtypes))


def high_tide_want(g, p, c):
    if g.active is not p or g.phase != "main1":
        return -1
    if any(z.name == NAMOR for z in p.bf) or any(not k.land and k.cmc >= 4 for k in p.hand):
        return 9
    return -1


def seedshark(g, p, y, c):
    if c.cmc > 0 and "Creature" not in c.types:
        t = g.token(p, "Phyrexian", c.cmc, c.cmc, types=("Artifact", "Creature"))
        for z in t:
            z.sick = True


def gauntlet_etb(g, p, y):
    o = g.leader(p)
    if o:
        for z in o.creatures():
            z.tapped = True


def patrol_etb(g, p, y):
    cs = [z for o in p.opponents() for z in o.creatures() if "hexproof" not in z.kw]
    if cs:
        t = max(cs, key=g.threat)
        t.tapped = True
        t.tags["stun"] = True


def harbinger_tides_etb(g, p, y):
    cs = [z for o in p.opponents() for z in o.creatures() if z.tapped and "hexproof" not in z.kw]
    if cs:
        g.leave(max(cs, key=g.threat), "hand")


def stony_static(g, p, y):
    flag(p, "discount", y, lambda g, p, c: 1 if ({"Merfolk", "Wizard"} & c.subtypes) and "Creature" in c.types else 0)


reg("Treasure Cruise", cast=cruise)
reg("Dig Through Time", cast=dig, want=lambda g, p, c: 6 if g.active is p else -1)
reg("Brainstorm", cast=brainstorm, want=lambda g, p, c: 4 if g.active is p and g.phase == "main2" else -1)
reg("Thirst for Knowledge", cast=thirst, want=lambda g, p, c: 5 if g.active is p and g.phase == "main2" else -1)
reg("Stock Up", cast=lambda g, p, c, x: g.draw(p, 2))
reg("Fact or Fiction", cast=lambda g, p, c, x: g.draw(p, 2), want=lambda g, p, c: 5 if g.active is p and g.phase == "main2" else -1)
reg("Extract Power", cast=lambda g, p, c, x: g.draw(p, 3))
reg("Unstable Experiment", cast=unstable, want=lambda g, p, c: 3 if g.active is p and g.phase == "main2" else -1)
reg("Harmonized Crescendo", cast=crescendo, want=crescendo_want)
reg("Multiversal Incursion", cast=incursion, want=lambda g, p, c: 4 + 1.2 * sum(1 for z in p.creatures() if not z.token) if sum(1 for z in p.creatures() if not z.token) >= 3 else -1)
reg("Here Comes a New Hero!", cast=new_hero)
reg("Atlantis Attacks", cast=atlantis_attacks, want=lambda g, p, c: 6 if g.phase == "main2" else -1)
reg("Peel from Reality", cast=peel, want=peel_want)
reg("Quantum Reduction", cast=quantum, want=quantum_want)
reg("High Tide", cast=high_tide, want=high_tide_want)
reg("Chrome Host Seedshark", spellcast=seedshark)
reg("Assassin Gauntlet", etb=gauntlet_etb)
reg("Shipwreck Patrol", etb=patrol_etb)
reg("Harbinger of the Tides", etb=harbinger_tides_etb)
reg("Stonybrook Banneret", static=stony_static, leaves=lambda g, p, y, to: unflag(p, "discount", y))


def _install_discounts():
    """Delve and convoke discounts for whoever runs these (keyed so they never stack)."""
    _orig_total = engine.Player.total_cost

    def total_cost(self, c):
        cost = _orig_total(self, c)
        k = delve_discount(self.g, self, c) + crescendo_discount(self.g, self, c)
        if k:
            cost = dict(cost, gen=max(0, cost["gen"] - k))
        return cost

    engine.Player.total_cost = total_cost


_install_discounts()

# ---------------- Back to Basics and Harbinger of the Seas ----------------
ANSWER = re.compile(r"(return|exile|destroy|put|shuffle)[^.]*?(target (nonland )?permanent|target enchantment|"
                    r"target artifact or enchantment|target artifact, enchantment|nonland permanents|each permanent|all permanents|"
                    r"target nonland permanent|target noncreature)", re.I)


def blue_answer(c):
    if c.land or not c.cost.get("U"):
        return False
    t = c.text.lower()
    m = ANSWER.search(t)
    if not m:
        return False
    return "you control" not in t[m.start(): m.end() + 14] or "don't control" in t[m.start(): m.end() + 20]


def nonbasic_count(o):
    if "_nonbasic" not in o.flags:
        pool = o.library + o.hand + o.gy + o.exile + [x.card for x in o.bf]
        o.flags["_nonbasic"] = sum(1 for c in pool if c.land and not basic(c))
    return o.flags["_nonbasic"]


def answers(o):
    return [c for c in o.library + o.hand if blue_answer(c)]


def b2b_locks(g, p):
    return [o for o in p.opponents() if nonbasic_count(o) >= LOCK_MIN_NONBASIC and not answers(o)]


def b2b_static(g, p, y):
    g.no_untap[id(y)] = lambda g, x: x.card.land and not basic(x.card)
    for o in b2b_locks(g, p):
        g.lose(o, "Back to Basics lock (no blue answer: scoops)")
    g.check()


def b2b_leaves(g, p, y, to):
    g.no_untap.pop(id(y), None)


def b2b_want(g, p, c):
    locks = b2b_locks(g, p)
    if locks:
        return 15
    hurt = sum(1 for o in p.opponents() if nonbasic_count(o) >= LOCK_MIN_NONBASIC)
    return 6 if hurt else -1


reg(B2B, static=b2b_static, leaves=b2b_leaves, want=b2b_want)

_main = engine.Game.main_phase


def _main_answer_b2b(self, p):
    """Opponents with a blue answer remove Back to Basics as soon as they can."""
    if self.phase == "main1" and self.active is p:
        for o in p.opponents():
            for y in [y for y in o.bf if y.name == B2B]:
                for k in [k for k in p.hand if blue_answer(k)]:
                    if p.can_pay(p.total_cost(k)):
                        p.pay(p.total_cost(k))
                        p.hand.remove(k)
                        p.gy.append(k)
                        self.log(f"{p} answers Back to Basics with {k.name}")
                        self.spellcast(p, k)
                        self.leave(y, "hand")
                        break
    return _main(self, p)


engine.Game.main_phase = _main_answer_b2b

_sources = engine.Player.sources


def _sources_harbinger(self):
    out = _sources(self)
    if not harbinger_on(self.g):
        return out
    return [(x, ("U",) if x.card.land and not basic(x.card) else cols, n) for x, cols, n in out]


engine.Player.sources = _sources_harbinger
