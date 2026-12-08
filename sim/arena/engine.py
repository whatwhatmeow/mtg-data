"""Arena game engine: 1v1 or multiplayer Commander games between vault decks.

Everything runs through Game. Card-specific behaviour the parser can't read lives in deck modules
(sim/arena/modules/*.py) that register hooks in HOOKS by card name:

    HOOKS["Mass Polymorph"] = dict(cast=fn, value=fn, ...)

Hook names (all optional, all take (g, p, ...)):
    cast(g, p, card, x)            -> replaces the card's parsed spell/ETB effects when it resolves
    etb(g, p, perm)                -> extra ETB behaviour for a permanent (after parsed effects)
    attack(g, p, perm)             -> extra attack trigger
    upkeep(g, p, perm) / end(g, p, perm)
    landfall(g, p, perm)
    pw(g, p, perm)                 -> planeswalker turn: choose and use an ability (replaces generic)
    activate(g, p, perm)           -> use an activated ability in main phase (return True if used)
    want(g, p, card)               -> AI priority score to cast this card now (None = use default)
    respond(g, p, event, info)     -> instant-speed response to a game event ('wipe' for now)
    leaves(g, p, perm)             -> when it leaves the battlefield
    static(g, p, perm)             -> called once on entering to set player flags
    cast hook returning "nogy"     -> an instant/sorcery that put itself somewhere else (Approach)

Player flags modules can set (dicts are keyed by card name or perm id so several copies stack):
    atk_tax {key: fn(g, defender) -> int}   mana each creature pays to attack this player (Ghostly Prison)
    opp_tax {key: fn(g, caster, card) -> int}  extra generic cost for opponents' spells (Grand Arbiter)
    discount {key: fn(g, p, card) -> int}  cheaper spells for this player
    cost_fn  {key: fn(g, p, card, cost) -> cost}  rewrite this player's costs (colored reductions)
    spell_cap_all  int                      Rule of Law: every player may cast this many spells per turn
    draw_cap_opp   int                      Narset: opponents draw at most this many cards per turn
    focus          Player                   send this turn's attackers at that player (Insurrection)
    labman         bool                     drawing from an empty library wins (Jace, Wielder of Mysteries)
    notion_thief   int                      opponents' extra draws come to this player instead
    ageless        int                      draws after the first in the draw step become two
    tutor_pick     fn(g, p) -> card         what this player's tutors fetch (None = default)
    no_max_hand    bool                     skip cleanup discard (Library of Leng)
More hooks: draw(g, p, perm, n) after p draws; discard(g, q, perm, who, cards) for every permanent on the
battlefield when `who` discards a batch; combat_start(g, p, perm) at the start of p's combat.
damaged(g, p, perm, n) when perm is dealt damage (Game.damage); any_attack(g, q, perm, attacker) for every
permanent on the battlefield when any creature attacks (Caltrops). Game.extra_combats: more combat phases
this turn (Incredible Hulk's enrage). Game.instant_answer(perm): opponents use held instant removal on it.
Game.discard(p, cards) is the one way cards get discarded; Game.join_attack(token, target) adds an
attacker during attack triggers (Living Laser copies). Each attacker's target is in perm.tags["atk_target"].
Game.extra_turns: list of players who take another turn after this one.
Game.no_untap {key: fn(g, perm) -> bool}: permanents that don't untap in their controller's untap step (Back to Basics).
perm.tags["stun"] = True on a tapped permanent: it skips its next untap.
"""
import random
from dataclasses import dataclass, field

from cards import card, COLORS
import gear as GEAR

HOOKS = {}
MAX_ROUNDS = 20


class Yard(list):
    """A graveyard that tells the game when cards leave it ('whenever one or more cards leave your graveyard').
    remove()/pop() fire one event per call; take() moves several cards as one event. Slicing and clear() are silent."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def remove(self, c):
        super().remove(c)
        self.owner.g.gy_left(self.owner, [c])

    def pop(self, i=-1):
        c = super().pop(i)
        self.owner.g.gy_left(self.owner, [c])
        return c

    def append(self, c):
        super().append(c)
        self.owner.gy_in_turn = getattr(self.owner, "gy_in_turn", 0) + 1

    def take(self, cards):
        cards = [c for c in cards if c in self]
        for c in cards:
            super().remove(c)
        if cards:
            self.owner.g.gy_left(self.owner, cards)
        return cards
COMMANDER_DMG = 21


@dataclass(eq=False)
class Perm:
    card: object
    owner: object
    ctrl: object
    token: bool = False
    tapped: bool = False
    sick: bool = True
    power: int = 0
    tough: int = 0
    counters: int = 0
    loyalty: int = 0
    dmg: int = 0
    kw: set = field(default_factory=set)
    goaded_by: object = None
    eot_pump: tuple = (0, 0)
    indestructible_eot: bool = False
    is_commander: bool = False
    tags: dict = field(default_factory=dict)
    name: str = ""
    gear: list = field(default_factory=list)   # Equipment/Auras attached to this creature
    on: object = None                          # for Equipment/Auras: the creature it's attached to

    @property
    def creature(self):
        return "Creature" in self.card.types and not self.tags.get("not_creature")

    @property
    def P(self):
        if self.gear or self.ctrl.flags.get("gear_bonus"):
            dp, _, base = GEAR.mods(self)
            v = max(0, (base[0] if base else self.power) + dp + self.counters + self.eot_pump[0] + self.ctrl.anthem[0])
            return v * 2 if any("double" in (GEAR.gear_of(e) or {}).get("flags", ()) for e in self.gear) else v
        return max(0, self.power + self.counters + self.eot_pump[0] + self.ctrl.anthem[0])

    @property
    def T(self):
        if self.gear or self.ctrl.flags.get("gear_bonus"):
            _, dt, base = GEAR.mods(self)
            return (base[1] if base else self.tough) + dt + self.counters + self.eot_pump[1] + self.ctrl.anthem[1]
        return self.tough + self.counters + self.eot_pump[1] + self.ctrl.anthem[1]

    @property
    def indestructible(self):
        return "indestructible" in self.kw or self.indestructible_eot

    def __repr__(self):
        return f"{self.name}{'*' if self.token else ''}"


class Player:
    def __init__(self, g, name, cards, commanders, ident):
        self.g, self.name, self.ident = g, name, ident
        self.library = [card(n, ident) for n in cards]
        g.rng.shuffle(self.library)
        self.cmdrs = [card(n, ident) for n in commanders]
        self.cmd_zone = list(self.cmdrs)
        self.tax = {c.name: 0 for c in self.cmdrs}
        self.hand, self.exile, self.bf = [], [], []
        self.gy = Yard(self)
        self.life, self.poison, self.cdmg = 40, 0, {}
        self.lost = False
        self.land_played = False
        self.anthem = [0, 0]
        self.flags = {}
        self.life_lost_turn = 0
        self.gained_turn = 0
        self.spells_this_turn = 0
        self.drawn_turn = 0
        self.discarded_turn = 0
        self.mana_bonus = 0

    def __repr__(self):
        return self.name

    # --- board helpers ---
    def creatures(self):
        return [x for x in self.bf if x.creature]

    def lands(self):
        return [x for x in self.bf if x.card.land]

    def opponents(self):
        return [q for q in self.g.players if q is not self and not q.lost]

    def board_value(self):
        return sum(self.g.threat(x) for x in self.bf if not x.card.land)

    # --- mana ---
    def sources(self):
        out = []
        for x in self.bf:
            if x.tapped:
                continue
            c = x.card
            if c.land:
                cols = c.produces
                if self.flags.get("lantern"):
                    cols = tuple(self.ident) or cols
                out.append((x, cols, 1))
            elif c.produces and not (x.creature and x.sick):
                out.append((x, c.produces, c.mana_amt))
        return out

    def mana_available(self):
        return sum(a for _, _, a in self.sources()) + self.mana_bonus

    def _plan(self, cost, x=0):
        srcs = sorted(self.sources(), key=lambda s: (len(s[1]), s[2]))
        used, pips = [], []
        for col in COLORS:
            pips += [col] * cost.get(col, 0)
        pips.sort(key=lambda col: sum(col in s[1] for s in srcs))
        bonus = self.mana_bonus
        for col in pips:
            pick = next((s for s in srcs if s not in used and col in s[1]), None)
            if pick is None:
                if bonus:
                    bonus -= 1
                    continue
                return None
            used.append(pick)
        gen = cost["gen"] + x
        extra = sum(s[2] - 1 for s in used)  # Sol Ring used for a pip still gives its 2nd mana
        gen -= extra
        rest = sorted((s for s in srcs if s not in used), key=lambda s: (-s[2] if s[1] == ("C",) else 0, len(s[1])))
        for s in rest:
            if gen <= 0:
                break
            used.append(s)
            gen -= s[2]
        if gen > 0:
            if bonus >= gen:
                bonus -= gen
                gen = 0
            else:
                return None
        return used, bonus

    def can_pay(self, cost, x=0):
        return self._plan(cost, x) is not None

    def pay(self, cost, x=0):
        plan = self._plan(cost, x)
        if plan is None:
            return False
        used, bonus = plan
        for s in used:
            s[0].tapped = True
            if s[0].name == "Treasure" and s[0] in self.bf:
                self.bf.remove(s[0])
        self.mana_bonus = bonus
        return True

    def max_x(self, cost):
        x = 0
        while self.can_pay(cost, x + 1):
            x += 1
        return x

    def total_cost(self, c):
        extra = self.tax[c.name] if c in self.cmdrs else 0
        if not c.land:
            for o in self.opponents():
                for fn in o.flags.get("opp_tax", {}).values():
                    extra += fn(self.g, self, c)
            for fn in self.flags.get("discount", {}).values():
                extra -= fn(self.g, self, c)
        cost = c.cost if not extra else dict(c.cost, gen=max(0, c.cost["gen"] + extra))
        for fn in self.flags.get("cost_fn", {}).values():  # may also remove colored pips (Aang, Master of Elements)
            cost = fn(self.g, self, c, cost)
        return cost

    def attack_tax(self):
        return sum(fn(self.g, self) for fn in self.flags.get("atk_tax", {}).values())

    def spell_cap(self):
        caps = [q.flags["spell_cap_all"] for q in self.g.alive() if "spell_cap_all" in q.flags]
        return min(caps) if caps else 99


class Game:
    def __init__(self, decks, seed=0, log=False):
        """decks = list of (label, card names, commander names, color identity)"""
        self.rng = random.Random(seed)
        self.log_on = log
        self.lines = []
        self.players = [Player(self, *d) for d in decks]
        self.rng.shuffle(self.players)
        self.turn = 0
        self.round = 0
        self.active = None
        self.monarch = None
        self.delayed = []  # (when, player, fn) when in ('end',) for the current turn
        self.winner = None
        self.cast_mode = None
        self.extra_turns = []
        self.in_draw_step = False
        self.joining = []
        self.attackers = []
        self._blink_chain = None
        self.phase = None
        self.extra_combats = 0
        self.no_untap = {}  # key -> fn(g, perm) True if perm skips untapping (Back to Basics)
        for p in self.players:
            for _ in range(7):
                self.draw(p)
            self.mulligan(p)
            p.flags["self_mill"] = any(self.hook(c.name, "self_mill") for c in p.cmdrs)  # graveyard decks mill themselves
            p.flags["mill_focus"] = any(self.hook(c.name, "mill_focus") for c in p.cmdrs)
        self.started = True

    # ---------- utilities ----------
    def log(self, *a):
        if self.log_on:
            self.lines.append(f"[R{self.round} {self.active}] " + " ".join(str(x) for x in a))

    def hook(self, name, what):
        h = HOOKS.get(name)
        return h.get(what) if h else None

    def mulligan(self, p):
        lands = sum(c.land for c in p.hand)
        if lands < 2 or lands > 5:
            p.library += p.hand
            p.hand = []
            self.rng.shuffle(p.library)
            for _ in range(7):
                self.draw(p)
            lands = sorted(p.hand, key=lambda c: (c.land, c.cmc), reverse=True)
            p.library.append(lands[-1])  # free first mulligan in multiplayer is common; bottom 1 anyway
            p.hand.remove(lands[-1])

    def draw(self, p, n=1, stolen=False):
        for _ in range(n):
            if p.lost or self.winner:
                return
            first = self.in_draw_step and p is self.active and not p.flags.get("_step_drawn")
            if first:
                p.flags["_step_drawn"] = True
            elif not stolen:  # a draw Notion Thief already stole can't be stolen back (two Thieves looped forever)
                thief = next((q for q in p.opponents() if q.flags.get("notion_thief")), None)
                if thief is not None:
                    self.log(f"{thief} steals a draw from {p}")
                    self.draw(thief, stolen=True)
                    continue
            k = 2 if (not first and p.flags.get("ageless")) else 1
            for _ in range(k):
                self._draw_one(p)

    def _draw_one(self, p):
        cap = min((o.flags["draw_cap_opp"] for o in p.opponents() if "draw_cap_opp" in o.flags), default=None)
        if cap is not None and p.drawn_turn >= cap:
            return
        if not p.library:
            if p.flags.get("labman"):
                self.win(p, "drew from an empty library")
            elif not p.flags.get("cant_lose"):
                self.lose(p, "decked")
            return
        p.drawn_turn += 1
        p.hand.append(p.library.pop())
        for y in list(p.bf):
            f = self.hook(y.name, "draw")
            if f:
                f(self, p, y, 1)

    def discard(self, p, cards):
        """p discards cards (a list, one batch). Fires discard hooks on every battlefield."""
        cards = [c for c in cards if c in p.hand]
        if not cards:
            return
        leng = any(y.name == "Library of Leng" for y in p.bf)
        for c in cards:
            p.hand.remove(c)
            if leng and c.land:
                p.library.append(c)  # back on top to draw again
            else:
                p.gy.append(c)
        p.discarded_turn += len(cards)
        for q in self.alive():
            for y in list(q.bf):
                f = self.hook(y.name, "discard")
                if f and y in q.bf:
                    f(self, q, y, p, cards)
                if p.lost or self.winner:
                    return

    def choose_discard(self, p, n=1, avoid=()):
        """The n cards p would rather throw away: extra lands first once there are enough, else the clunkiest."""
        enough = len(p.lands()) >= 5 or p.flags.get("likes_land_discard")
        def keep(c):
            if c.land:
                return 0 if enough else 5
            return 10 - min(c.cmc, 9) if p.can_pay(p.total_cost(c)) else 6 - min(c.cmc, 6) * 0.5
        hand = sorted((c for c in p.hand if c not in avoid), key=keep)
        return hand[:n]

    def join_attack(self, tok, target):
        self.joining.append((tok, target))

    def alive(self):
        return [p for p in self.players if not p.lost]

    def lose(self, p, why):
        if p.lost or p.flags.get("cant_lose"):
            return
        p.lost = True
        self.log(f"{p} LOSES ({why})")
        for x in list(p.bf):
            p.bf.remove(x)
        for q in self.players:
            for x in list(q.bf):
                if x.owner is p:
                    q.bf.remove(x)
        if self.monarch is p:
            self.monarch = self.active if self.active is not p else None
        a = self.alive()
        if len(a) == 1:
            self.winner = a[0]

    def win(self, p, why):
        """p wins outright (Approach, Felidar, Laboratory Maniac...)."""
        self.log(f"{p} WINS ({why})")
        for o in p.opponents():
            o.flags.pop("cant_lose", None)
            self.lose(o, why)
        if not self.winner:
            self.winner = p

    def check(self):
        for p in self.alive():
            if p.life <= 0 or p.poison >= 10 or any(v >= COMMANDER_DMG for v in p.cdmg.values()):
                if p.flags.get("cant_lose"):
                    continue
                self.lose(p, "life" if p.life <= 0 else "poison" if p.poison >= 10 else "commander damage")
        for p in self.alive():
            for x in list(p.bf):
                if x.creature and x.T <= 0:
                    self.leave(x, "gy")
                elif x.creature and x.dmg >= x.T and not x.indestructible:
                    self.leave(x, "gy")
                elif "Planeswalker" in x.card.types and x.loyalty <= 0:
                    self.leave(x, "gy")

    def lose_life(self, p, n, src=None):
        if n <= 0 or p.lost:
            return
        if p.flags.get("phased"):
            return
        p.life -= n
        p.life_lost_turn += n

    def gain(self, p, n):
        if n <= 0 or any(q.flags.get("no_gain") for q in p.opponents()):
            return
        p.life += n
        p.gained_turn += n
        for x in p.bf:
            f = self.hook(x.name, "gain")
            if f:
                f(self, p, x, n)

    # ---------- value / threat ----------
    def threat(self, x):
        c = x.card
        v = 0.0
        if x.creature:
            v = x.P * 1.0 + x.T * 0.4 + 2 * ("flying" in x.kw) + 1.5 * ("double strike" in x.kw) + 1.0 * ("trample" in x.kw)
            v += 1.5 * ("indestructible" in x.kw) + (0.5 * c.cmc if not x.token else 0)
            if c.effects:
                v += 2
        elif "Planeswalker" in c.types:
            v = 3 + c.cmc + x.loyalty * 0.5
        elif c.land:
            v = 0.2
        else:
            v = 0.8 * c.cmc + (2 if c.effects or HOOKS.get(c.name) else 0)
            if c.produces:
                v = 1.0 + 0.5 * c.mana_amt
        if x.is_commander:
            v += 4
        v += x.tags.get("threat", 0)
        return v

    def leader(self, p):
        """The opponent p considers most dangerous."""
        opps = p.opponents()
        if not opps:
            return None
        return max(opps, key=lambda q: q.board_value() + q.life * 0.1 - q.poison + (5 if self.monarch is q else 0))

    # ---------- zones ----------
    def enter(self, p, c, token=False, tapped=False, owner=None, from_cast=True):
        x = Perm(card=c, owner=owner or p, ctrl=p, token=token, tapped=tapped, power=c.power, tough=c.toughness,
                 loyalty=c.loyalty, kw=set(c.kw), name=c.name)
        x.is_commander = c in (owner or p).cmdrs and not token
        if "haste" in x.kw:
            x.sick = False
        p.bf.append(x)
        if c.land:
            if c.tapped_land == 1 or (c.tapped_land == 2 and len(p.lands()) <= 3):
                x.tapped = True
            for y in list(p.bf):
                for e in y.card.effects:
                    if e.trigger == "landfall":
                        self.effect(p, e, y)
                f = self.hook(y.name, "landfall")
                if f:
                    f(self, p, y, x)
            return x
        if c.name.startswith("Chromatic Lantern"):
            p.flags["lantern"] = True
        for e in c.effects:
            if e.trigger == "static" and e.kind == "anthem":
                p.anthem[0] += e.p["p"]
                p.anthem[1] += e.p["t"]
        f = self.hook(c.name, "static")
        if f:
            f(self, p, x)
        if not token:
            for e in c.effects:
                if e.trigger == "etb":
                    self.effect(p, e, x)
            f = self.hook(c.name, "etb")
            if f:
                f(self, p, x)
        if x in p.bf:
            GEAR.on_enter(self, p, x)
        if x.creature and x in p.bf:
            for y in list(p.bf):
                f = self.hook(y.name, "ally_enters")
                if f and y is not x and y in p.bf:
                    f(self, p, y, x)
        self.check()
        return x

    def token(self, p, name, pw, tg, kw=(), n=1, tapped=False, types=("Creature",)):
        made = []
        for _ in range(n):
            c = _token_card(name, pw, tg, kw, types)
            x = self.enter(p, c, token=True, tapped=tapped)
            x.tags["fresh"] = True
            made.append(x)
        for y in list(p.bf):
            f = self.hook(y.name, "token")
            if f:
                f(self, p, y, len(made))
        return made

    def leave(self, x, to="gy"):
        p = x.ctrl
        if x not in p.bf:
            return
        p.bf.remove(x)
        if x.gear or x.on is not None:
            GEAR.on_leave(self, x, to)
        if x.tags.get("front") is not None:  # a transformed card goes back to its front face
            x.card = x.tags.pop("front")
        for e in x.card.effects:
            if e.trigger == "static" and e.kind == "anthem":
                p.anthem[0] -= e.p["p"]
                p.anthem[1] -= e.p["t"]
        f = self.hook(x.name, "leaves")
        if f:
            f(self, p, x, to)
        if x.token:
            return
        o = x.owner
        if x.is_commander and to in ("gy", "exile", "hand", "library"):
            o.cmd_zone.append(x.card)
            self.log(f"{x} -> command zone")
        elif to == "gy":
            o.gy.append(x.card)
            if x.creature:
                for fn in list(p.flags.get("on_dies", {}).values()):
                    fn(self, p, x)
                for y in list(p.bf):
                    f = self.hook(y.name, "dies")
                    if f:
                        f(self, p, y, x)
                self.died_turn = getattr(self, "died_turn", 0) + 1
                for q in self.alive():
                    for y in list(q.bf):
                        f = self.hook(y.name, "any_dies")  # Grave Betrayal: any creature, anyone's
                        if f and y in q.bf:
                            f(self, q, y, x)
        elif to == "exile":
            o.exile.append(x.card)
        elif to == "hand":
            o.hand.append(x.card)
        elif to == "library":
            o.library.insert(0, x.card)

    def destroy(self, x):
        if x.indestructible:
            return False
        self.leave(x, "gy")
        return True

    # ---------- graveyard ----------
    def gy_left(self, p, cards):
        """cards just left p's graveyard (one event): hooks gy_leave(g, p, perm, cards) on p's permanents."""
        if not getattr(self, "started", False):
            return
        for y in list(p.bf):
            f = self.hook(y.name, "gy_leave")
            if f and y in p.bf:
                f(self, p, y, cards)
            if self.winner:
                return

    def mill(self, p, n):
        """Top n cards of p's library into p's graveyard; hooks milled(g, q, perm, p, cards) on every permanent."""
        got = []
        for _ in range(n):
            if not p.library:
                break
            c = p.library.pop()
            p.gy.append(c)
            got.append(c)
        if got:
            self.log(f"{p} mills {len(got)}")
            for q in self.alive():
                for y in list(q.bf):
                    f = self.hook(y.name, "milled")
                    if f and y in q.bf:
                        f(self, q, y, p, got)
        return got

    def mill_target(self, p):
        """Who p points 'target player mills' at: itself if it plays the graveyard, else the leader."""
        if p.flags.get("self_mill"):
            return p
        if p.flags.get("mill_focus") and p.opponents():  # mill decks deck one player at a time
            return min(p.opponents(), key=lambda o: len(o.library))
        return self.leader(p) or p

    # ---------- blink ----------
    BLINK_ETB = {"removal": 5, "tokens": 2.5, "draw": 2.5, "treasure": 1.5, "ramp": 2.5, "tutor": 3, "reanimate": 3,
                 "wipe": -4, "gain": 0.5, "monarch": 2, "drain": 2, "blink": 1}

    def blink_value(self, x):
        """How much x's controller gains by exiling and returning it (ETBs again; loses gear, counters, back face)."""
        if x.token or x.card.land:
            return -99
        c = x.tags.get("front", x.card)
        v = sum(self.BLINK_ETB.get(e.kind, 1) for e in c.effects if e.trigger == "etb")
        f = self.hook(c.name, "blink_value")
        if f:
            v += f(self, x.ctrl, x)
        elif self.hook(c.name, "etb"):
            v += 2
        if x.tags.get("front") is not None:
            v -= 6
        v -= 2 * len(x.gear) + 0.5 * x.counters
        if "Saga" in c.subtypes:
            v -= 3
        return v

    def blink_targets(self, p, skip=None):
        return [x for x in p.bf if x is not skip and (x.creature or "Artifact" in x.card.types) and self.blink_value(x) > 0]

    def blink(self, x, tapped=False, counter=False, delay=False):
        o, c = x.owner, x.tags.get("front", x.card)
        self.log(f"{x.ctrl} blinks {x}" + (" (back at end of turn)" if delay else ""))
        self.leave(x, "blink")

        def back():
            if o.lost:
                return None
            y = self.enter(o, c)
            if tapped:
                y.tapped = True
            if counter and y.creature:
                y.counters += 1
            return y
        if delay:
            self.delayed.append(back)
            return None
        return back()

    def blink_best(self, p, n=1, counter=False, tapped=False, skip=None, delay=False):
        """Blink p's best targets. One chain never blinks the same card twice (Silver Surfer + Flying Car looped)."""
        top = not self._blink_chain
        if top:
            self._blink_chain = set()
        try:
            cands = [x for x in self.blink_targets(p, skip) if id(x.tags.get("front", x.card)) not in self._blink_chain]
            for x in sorted(cands, key=self.blink_value, reverse=True)[:n]:
                if x in p.bf:
                    self._blink_chain.add(id(x.tags.get("front", x.card)))
                    self.blink(x, tapped=tapped, counter=counter, delay=delay)
        finally:
            if top:
                self._blink_chain = None

    # ---------- effects ----------
    def effect(self, p, e, src=None, x=0):
        k, q = e.kind, e.p
        n = q.get("n", 1)
        if n == "X":
            n = x
        if k == "draw":
            self.draw(p, n)
        elif k == "tokens":
            pw = x if q["pw"] in ("x", "X") else int(q["pw"])
            tg = x if q["tg"] in ("x", "X") else int(q["tg"])
            if n > 0:
                self.token(p, "Token", pw, tg, q.get("kw", ()), n, q.get("tapped", False))
        elif k == "treasure":
            for _ in range(n):
                self.enter(p, _treasure(), token=True)
        elif k == "drain":
            for o in p.opponents():
                self.lose_life(o, n)
        elif k == "gain":
            self.gain(p, n)
        elif k == "ramp":
            for _ in range(n):
                land = next((c for c in reversed(p.library) if c.land and "Basic" in str(c.types | c.subtypes) or
                             c.name in ("Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes")), None)
                if land:
                    p.library.remove(land)
                    y = self.enter(p, land)
                    y.tapped = q.get("tapped", True)
            self.rng.shuffle(p.library)
        elif k == "tutor" and q.get("what") == "equipment":
            eqs = [c for c in p.library if "Equipment" in c.subtypes or (c.gear and c.gear["kind"] == "aura")]
            if eqs:
                got = max(eqs, key=lambda c: GEAR.card_value(c))
                p.library.remove(got)
                p.hand.append(got)
                self.rng.shuffle(p.library)
                self.log(f"{p} tutors {got.name}")
        elif k == "tutor":
            pick = p.flags.get("tutor_pick")
            got = pick(self, p) if pick else None
            if got is not None and got in p.library:
                p.library.remove(got)
                p.hand.append(got)
                self.rng.shuffle(p.library)
                self.log(f"{p} tutors {got.name}")
                return
            best = max(p.library, key=lambda c: (not c.land, c.cmc if c.cmc <= p.mana_available() + 2 else 0), default=None)
            if best:
                p.library.remove(best)
                p.hand.append(best)
                self.rng.shuffle(p.library)
        elif k == "reanimate":
            cr = [c for c in p.gy if "Creature" in c.types]
            if cr:
                c = max(cr, key=lambda c: c.cmc)
                p.gy.remove(c)
                self.enter(p, c)
        elif k == "monarch":
            self.monarch = p
        elif k == "pump":
            for y in p.creatures():
                y.eot_pump = (y.eot_pump[0] + q["p"], y.eot_pump[1] + q["t"])
        elif k == "protect":
            for y in p.creatures():
                y.indestructible_eot = True
        elif k == "removal":
            self.do_removal(p, q, x)
        elif k == "mill":
            who = q.get("who", "self")
            if who == "self":
                self.mill(p, n)
            elif who == "target":
                self.mill(self.mill_target(p), n)
            else:
                for o in (p.opponents() if who == "opps" else self.alive()):
                    self.mill(o, n)
        elif k == "blink":
            self.blink_best(p, n, counter=q.get("counter"), tapped=q.get("tapped"), skip=src, delay=q.get("delay"))
        elif k == "wipe":
            if q.get("x5") and x < 5:
                return
            self.do_wipe(p, q, src)

    def removal_targets(self, p, q, x=0):
        what = q.get("what", "creature")
        out = []
        for o in p.opponents():
            if o.flags.get("phased"):
                continue
            for y in o.bf:
                c = y.card
                if c.land:
                    continue
                if what == "creature" and not y.creature:
                    continue
                if what == "creature or planeswalker" and not (y.creature or "Planeswalker" in c.types):
                    continue
                if what in ("artifact", "enchantment") and what.capitalize() not in c.types:
                    continue
                if what == "artifact or enchantment" and not ({"Artifact", "Enchantment"} & c.types):
                    continue
                if what == "planeswalker" and "Planeswalker" not in c.types:
                    continue
                if "hexproof" in y.kw or "shroud" in y.kw:
                    continue
                mv = q.get("mv")
                if mv and ((mv[1] == "greater" and c.cmc < mv[0]) or (mv[1] == "less" and c.cmc > mv[0])):
                    continue
                if q.get("mode") == "damage":
                    d = x if q.get("dmg") == "X" else q.get("dmg", 0)
                    if y.indestructible or y.T - y.dmg > d:
                        continue
                if q.get("mode") == "destroy" and y.indestructible:
                    continue
                if y.tags.get("pro_removal"):
                    continue
                out.append(y)
        return out

    def best_target(self, p, cands):
        if not cands:
            return None
        lead = self.leader(p)
        return max(cands, key=lambda y: self.threat(y) * (1.25 if y.ctrl is lead else 1.0) + (3 if y.ctrl is self.active and y.creature and y.ctrl is not p else 0))

    def do_removal(self, p, q, x=0):
        t = self.best_target(p, self.removal_targets(p, q, x))
        if not t:
            return None
        mode = q.get("mode")
        self.log(f"{p} removes {t} ({t.ctrl}) [{mode}]")
        if mode == "exile":
            self.leave(t, "exile")
        elif mode == "bounce":
            self.leave(t, "hand")
        elif mode == "tuck":
            self.leave(t, "library")
        elif mode == "damage":
            t.dmg += 99
            self.check()
        else:
            self.destroy(t)
        return t

    def do_wipe(self, p, q, src=None):
        what = q.get("what", "creatures")
        # instant-speed responses (protection spells, Synthetic Destiny, ...)
        for o in self.alive():
            self.respond(o, "wipe", dict(by=p, q=q))
        victims = []
        for o in self.alive():
            if o.flags.get("phased"):
                continue
            for y in list(o.bf):
                if y.card.land:
                    continue
                if what == "creatures" and not y.creature:
                    continue
                if q.get("other") and src is not None and y is src:
                    continue
                if q.get("other") and y.ctrl is p and y.token and y.tags.get("fresh"):
                    continue
                victims.append(y)
        self.log(f"{p} WIPES {len(victims)} permanents")
        for y in victims:
            if q.get("mode") == "exile":
                self.leave(y, "exile")
            else:
                self.destroy(y)
        self.check()

    def respond(self, o, event, info):
        for c in list(o.hand):
            f = self.hook(c.name, "respond")
            if f and f(self, o, event, info, c):
                return
        if event == "wipe" and info["by"] is not o:
            mine = sum(self.threat(y) for y in o.creatures())
            if mine < 8:
                return
            for c in list(o.hand):
                if "Instant" in c.types and any(e.kind == "protect" for e in c.effects) and not self.hook(c.name, "cast"):
                    free = "without paying its mana cost" in c.text and any(y.is_commander for y in o.bf)
                    if free or o.pay(o.total_cost(c)):
                        o.hand.remove(c)
                        o.gy.append(c)
                        self.log(f"{o} responds with {c.name}")
                        self.spellcast(o, c)
                        for e in c.effects:
                            if e.kind == "protect":
                                self.effect(o, e)
                        return

    # ---------- casting ----------
    def spellcast(self, p, c):
        """'Whenever you cast' triggers for p casting c: normal casts, counterspells and responses."""
        for o in p.opponents():
            for y in list(o.bf):
                f = self.hook(y.name, "opp_cast")  # Painful Quandary
                if f and y in o.bf:
                    f(self, o, y, p, c)
            if p.lost or self.winner:
                return
        if "Creature" in c.types:
            return
        if p is self.active:
            p.flags["ncs_round"] = self.round  # 'if you've cast a noncreature spell this turn'
        for y in list(p.bf):
            if y not in p.bf:
                continue
            for e in y.card.effects:
                if e.trigger == "spellcast":
                    if e.kind == "tokens":
                        self.token(p, "Shark", c.cmc, c.cmc, {"flying"}) if y.name == "Shark Typhoon" else self.effect(p, e, y)
                    else:
                        self.effect(p, e, y)
            f = self.hook(y.name, "spellcast")
            if f:
                f(self, p, y, c)
            if p.lost or self.winner:
                return

    def counter_check(self, p, c):
        """Opponents may counter a spell that matters."""
        if "can't be countered" in c.text:
            return False
        imp = c.cmc + (5 if any(e.kind == "wipe" for e in c.effects) else 0) + (4 if c in p.cmdrs else 0) + c.__dict__.get("imp", 0)
        if imp < 5:
            return False
        for o in p.opponents():
            for k in o.hand:
                for e in k.effects:
                    if e.kind == "counter" and e.trigger == "cast":
                        only = e.p.get("only")
                        if only == "noncreature" and "Creature" in c.types:
                            continue
                        if only == "creature" and "Creature" not in c.types:
                            continue
                        if only in ("instant", "sorcery") and only.capitalize() not in c.types:
                            continue
                        if only == "instant or sorcery" and not ({"Instant", "Sorcery"} & c.types):
                            continue
                        if o.pay(o.total_cost(k)):
                            o.hand.remove(k)
                            o.gy.append(k)
                            self.log(f"{o} counters {c.name} with {k.name}")
                            self.spellcast(o, k)
                            return True
        return False

    def cast(self, p, c, x=0, free=False, from_zone="hand", cost=None, mode=None):
        if not free:
            if not p.pay(cost or p.total_cost(c), x):
                return False
        self.cast_mode = mode
        if from_zone == "hand":
            p.hand.remove(c)
        elif from_zone == "cmd":
            p.cmd_zone.remove(c)
            p.tax[c.name] += 0
        p.spells_this_turn += 1
        self.log(f"{p} casts {c.name}" + (f" X={x}" if x else ""))
        self.spellcast(p, c)
        if self.counter_check(p, c):
            if from_zone == "cmd":
                p.cmd_zone.append(c)
                p.tax[c.name] += 2
            else:
                p.gy.append(c)
            return True
        self.resolve(p, c, x)
        self.cast_mode = None
        return True

    def resolve(self, p, c, x=0):
        f = self.hook(c.name, "cast")
        if c.permanent:
            if f and f(self, p, c, x) is False:
                pass
            elif not f:
                self.enter(p, c)
        else:
            r = None
            if f:
                r = f(self, p, c, x)
            else:
                for e in c.effects:
                    if e.trigger == "cast":
                        self.effect(p, e, None, x)
            if r != "nogy":
                p.gy.append(c)
        if c in p.cmdrs:
            p.tax[c.name] += 2
        self.check()

    # ---------- AI: what to cast ----------
    def want(self, p, c):
        f = self.hook(c.name, "want")
        if f:
            v = f(self, p, c)
            if v is not None:
                return v
        v = GEAR.want(self, p, c)
        if v is not None:
            return v
        t = self.turn_of(p)
        kinds = {e.kind for e in c.effects if e.trigger in ("cast", "etb", "static", "act", "upkeep", "end", "spellcast", "attack", "landfall", "pw")}
        if c.produces and not c.land:
            return 9 if t <= 6 else 2
        if not c.permanent and kinds == {"blink"}:
            best = max((self.blink_value(y) for y in self.blink_targets(p)), default=0)
            return 2 + best * 0.6 if best >= 2 else -1
        if "ramp" in kinds and "Creature" not in c.types:
            return 8.5 if t <= 6 else 1.5
        if "Instant" in c.types and kinds & {"counter", "protect"}:
            return -1  # held for responses
        if "wipe" in kinds:
            opp = max((sum(self.threat(y) for y in o.creatures()) for o in p.opponents()), default=0)
            mine = sum(self.threat(y) for y in p.creatures())
            if c.cost["X"] and "tokens" in kinds:
                return 6 if opp >= mine + 8 else (4 if p.max_x(c.cost) >= 3 else -1)
            return 7 if opp >= 14 and opp >= mine * 1.7 + 4 else -1
        if "removal" in kinds and not c.permanent:
            q = next(e.p for e in c.effects if e.kind == "removal")
            t_ = self.best_target(p, self.removal_targets(p, q, p.max_x(c.cost)))
            if not t_:
                return -1
            v = self.threat(t_)
            if "Instant" in c.types and v < 7:
                return -1  # keep instant removal for something big / end of turn
            return 3 + v * 0.5
        if c.cost["X"]:
            mx = p.max_x(c.cost)
            return -1 if mx < 3 else 2 + mx * 0.6
        v = 3 + c.cmc * 0.6
        if "Creature" in c.types:
            v += 0.5
        if "draw" in kinds:
            v += 1 if len(p.hand) < 4 else 0
        if "Instant" in c.types and not kinds:
            return -1
        return v

    def turn_of(self, p):
        return self.round

    def main_phase(self, p):
        # land
        gyl = [c for c in p.gy if c.land] if p.flags.get("gy_lands") else []
        if gyl and not p.land_played:  # Ramunap, Mole Man, Conduit, Muldrotha: graveyard lands first (keeps the hand)
            c = max(gyl, key=lambda c: (c.tapped_land == 0, len(c.produces), bool(c.effects)))
            p.gy.remove(c)
            p.land_played = True
            self.log(f"{p} plays {c.name} from the graveyard")
            self.enter(p, c)
            if self.winner:
                return
        lands = [c for c in p.hand if c.land]
        if lands and not p.land_played:
            need = {col for c in p.hand if not c.land for col in COLORS if c.cost.get(col)}
            have = {col for x in p.lands() for col in x.card.produces}
            lands.sort(key=lambda c: (len(set(c.produces) & (need - have)), c.tapped_land == 0, len(c.produces)), reverse=True)
            c = lands[0]
            p.hand.remove(c)
            p.land_played = True
            self.enter(p, c)
            if self.winner:
                return
        for y in list(p.bf):  # abilities worth more than casting (Nick Fury's power-up)
            f = self.hook(y.name, "activate_first")
            if f and y in p.bf and not y.tapped:
                f(self, p, y)
            if p.lost or self.winner:
                return
        for _ in range(30):
            if p.lost or self.winner:
                return
            if p.spells_this_turn >= p.spell_cap():
                break
            opts = []
            for c in p.hand:
                if c.land:
                    continue
                x = p.max_x(c.cost) if c.cost["X"] else 0
                if c.cost["X"] and x < 1:
                    alt = self.hook(c.name, "alt")
                    a = alt and alt(self, p, c)
                    if a:
                        opts.append((a[2], c, a[3], ("hand", a[0], a[1])))
                    continue
                if p.can_pay(p.total_cost(c), x):
                    opts.append((self.want(p, c), c, x, "hand"))
                else:
                    alt = self.hook(c.name, "alt")
                    a = alt and alt(self, p, c)  # -> (cost, mode, priority, x)
                    if a:
                        opts.append((a[2], c, a[3], ("hand", a[0], a[1])))
            for c in p.cmd_zone:
                if p.can_pay(p.total_cost(c)):
                    f = self.hook(c.name, "want")
                    v = f(self, p, c) if f else None
                    opts.append((v if v is not None else 8 + c.cmc * 0.3, c, 0, "cmd"))
            opts = [o for o in opts if o[0] > 0]
            if not opts:
                break
            opts.sort(key=lambda o: o[0], reverse=True)
            v, c, x, z = opts[0]
            if isinstance(z, tuple):
                ok = self.cast(p, c, x, from_zone=z[0], cost=z[1], mode=z[2])
            else:
                ok = self.cast(p, c, x, from_zone=z)
            if not ok:
                break
        # planeswalkers and activated abilities
        for y in list(p.bf):
            if p.lost or self.winner:
                return
            if y not in p.bf:
                continue
            if "Planeswalker" in y.card.types and not y.tags.get("used"):
                y.tags["used"] = True
                f = self.hook(y.name, "pw")
                if f:
                    f(self, p, y)
                else:
                    self.generic_pw(p, y)
        for _ in range(3):
            used = False
            for y in list(p.bf):
                if y not in p.bf or y.tapped:
                    continue
                f = self.hook(y.name, "activate")
                if f:
                    used |= bool(f(self, p, y))
                    continue
                for e in y.card.effects:
                    if e.trigger != "act" or e.kind in ("mana",) or e.p.get("sac"):
                        continue
                    if e.kind not in ("draw", "tokens", "drain", "treasure", "blink", "mill"):
                        continue
                    if e.kind == "mill" and e.p.get("who") == "self" and not p.flags.get("self_mill"):
                        continue
                    if e.kind == "blink" and not self.blink_targets(p, skip=y):
                        continue
                    if e.p.get("tap") and (y.tapped or (y.creature and y.sick)):
                        continue
                    if y.creature and e.p.get("tap") and y.P >= 3:
                        continue
                    if p.can_pay(e.p["cost"]) and p.mana_available() - (e.p["cost"]["gen"] + 1) >= self.reserve(p):
                        p.pay(e.p["cost"])
                        if e.p.get("tap"):
                            y.tapped = True
                        self.effect(p, e, y)
                        used = True
                        break
            if not used:
                break
        GEAR.jitte_main(self, p)
        if self.phase == "main1":
            GEAR.equip_phase(self, p)

    def reserve(self, p):
        """Mana to keep up for held instants."""
        costs = [c.cmc for c in p.hand if "Instant" in c.types and any(e.kind in ("counter", "protect", "removal") for e in c.effects)]
        return min(costs) if costs else 0

    def generic_pw(self, p, y):
        abil = [e for e in y.card.effects if e.trigger == "pw"]
        if not abil:
            return
        plus = [e for e in abil if e.p["loy"] >= 0]
        minus = [e for e in abil if e.p["loy"] < 0 and y.loyalty + e.p["loy"] > 0]
        pick = None
        for e in minus:
            if e.kind == "wipe":
                opp = sum(self.threat(z) for o in p.opponents() for z in o.creatures() if z.P >= 4)
                if opp >= 12:
                    pick = e
            if e.kind == "removal" and self.removal_targets(p, e.p):
                if self.threat(self.best_target(p, self.removal_targets(p, e.p))) >= 8:
                    pick = e
        if pick is None and plus:
            pick = plus[0]
        if pick is None:
            return
        y.loyalty += pick.p["loy"]
        self.log(f"{p} uses {y} {pick.p['loy']:+d} ({pick.kind})")
        for e in abil:
            if e.p["loy"] == pick.p["loy"]:
                self.effect(p, e, y)
        self.check()

    # ---------- combat ----------
    def combat(self, p):
        for y in list(p.bf):
            f = self.hook(y.name, "combat_start")
            if f and y in p.bf:
                f(self, p, y)
            if p.lost or self.winner:
                return
        GEAR.combat_start(self, p)
        self.check()
        opps = [o for o in p.opponents() if not o.flags.get("phased")]
        if not opps:
            return
        atk = [y for y in p.creatures() if not y.tapped and not y.sick and "defender" not in y.kw and not y.tags.get("cant_attack")]
        if not atk:
            return
        lead = self.leader(p)
        # how much to hold back: keep blockers if very low on life
        threat_in = max((sum(z.P for z in o.creatures()) for o in opps), default=0)
        # keep back up to two good blockers when the board could kill us, unless someone is in lethal range
        total = sum(y.P for y in atk)
        lethal_somewhere = any(o.life <= total - sum(b.T for b in o.creatures() if not b.tapped) // 2 for o in opps)
        keep = set()
        if p.life <= threat_in * 1.2 and not lethal_somewhere:
            for y in sorted(atk, key=lambda z: -(z.T + z.P * 0.5))[:min(2, len(atk) - 1)]:
                if "vigilance" not in y.kw and y.goaded_by is None:
                    keep.add(y)
        assign = {}
        for y in sorted(atk, key=lambda z: -z.P):
            if y.P <= 0 and not y.tags.get("attack_value"):
                continue
            if y in keep:
                continue
            targets = [o for o in opps if not (y.goaded_by is not None and o is y.goaded_by and len(opps) > 1)
                       and not ("flying" in y.kw and o.flags.get("no_fly_block"))]
            if not targets:
                continue
            best, bs = None, -1e9
            for o in targets:
                blockers = [b for b in o.creatures() if not b.tapped and self.can_block(b, y, o)]
                good_block = any(b.P >= y.T - y.dmg and not y.indestructible for b in blockers) and not ("trample" in y.kw and y.P > 6)
                outnumber = len(atk) > len(blockers) + 1
                late = self.round >= 8
                s = y.P * (1.0 if not good_block else (0.4 if (outnumber or late) else -0.6))
                if y.goaded_by is not None:
                    s += 50
                s += 3 if o is lead else 0
                s += 6 if o.life <= total else 0
                s += 2 if self.monarch is o else 0
                s += y.tags.get("attack_value", 0)
                s -= 1.5 * o.attack_tax()
                s += 25 if p.flags.get("focus") is o else 0
                if s > bs:
                    best, bs = o, s
            if best is not None and (bs > 0.5 or y.goaded_by is not None):
                assign[y] = best
        # planeswalker attacks: send enough power at a scary planeswalker
        for o in opps:
            for w in [w for w in o.bf if "Planeswalker" in w.card.types]:
                tax = o.flags.get("pw_tax", 0)
                if tax and p.mana_available() < tax:
                    continue
                if w.is_commander or w.loyalty >= 5 or self.rng.random() < 0.5:
                    pool = sorted([y for y in assign if assign[y] is o and y.goaded_by is None], key=lambda z: -z.P)
                    sent = 0
                    for y in pool:
                        if sent >= w.loyalty:
                            break
                        assign[y] = w
                        sent += y.P
                    if sent and tax:
                        p.pay({"gen": tax, "X": False})
        # attack taxes (Ghostly Prison, Propaganda, Sphere of Safety): pay for the biggest attackers first
        for o in set(t if isinstance(t, Player) else t.ctrl for t in assign.values()):
            tax = o.attack_tax()
            if not tax:
                continue
            for y in sorted([y for y, t in assign.items() if t is o or (not isinstance(t, Player) and t.ctrl is o)], key=lambda z: -z.P):
                if y.P >= 2 and p.can_pay({"gen": tax, "X": False}):
                    p.pay({"gen": tax, "X": False})
                else:
                    del assign[y]
        if not assign:
            return
        for y in assign:
            if "vigilance" not in y.kw:
                y.tapped = True
            y.tags["atk_target"] = assign[y]
            self.log(f"{p}: {y} ({y.P}/{y.T}) -> {assign[y]}")
        self.attackers = list(assign)  # this combat's attackers (War Machine, Reyav)
        p.flags["attacked_round"] = self.round
        self.joining = []
        for q in self.alive():
            for z in list(q.bf):
                f = self.hook(z.name, "any_attack")
                if f:
                    for y in list(assign):
                        if y in p.bf and z in q.bf:
                            f(self, q, z, y)
        self.check()
        for y in list(assign):
            if y not in p.bf:
                continue
            for e in y.card.effects:
                if e.trigger == "attack":
                    self.effect(p, e, y)
            f = self.hook(y.name, "attack")
            if f and y in p.bf:
                f(self, p, y)
            if y.gear and y in p.bf:
                GEAR.on_attack(self, p, y)
            for fn in list(p.flags.get("on_attack", {}).values()):
                if y in p.bf:
                    fn(self, p, y)
            if p.lost or self.winner:
                return
        for tok, t in self.joining:
            assign[tok] = t
        self.joining = []
        assign = {y: t for y, t in assign.items() if y in p.bf and (not isinstance(t, Player) or not t.lost)
                  and (isinstance(t, Player) or t in t.ctrl.bf)}
        # blocks
        blocks = {}
        for o in set(t if isinstance(t, Player) else t.ctrl for t in assign.values()):
            if o.lost:
                continue
            incoming = sorted([y for y, t in assign.items() if (t is o or (not isinstance(t, Player) and t.ctrl is o))], key=lambda z: -z.P)
            dmg_in = sum(y.P * (2 if "double strike" in y.kw else 1) for y, t in assign.items() if t is o)
            avail = [b for b in o.creatures() if not b.tapped]
            for y in incoming:
                cands = [b for b in avail if self.can_block(b, y, o)]
                if not cands:
                    continue
                kill_safe = [b for b in cands if (b.P >= y.T - y.dmg or "deathtouch" in b.kw) and (b.T > y.P or b.indestructible) and not y.indestructible]
                safe = [b for b in cands if (b.T > y.P or b.indestructible) and "deathtouch" not in y.kw]
                trade = [b for b in cands if (b.P >= y.T - y.dmg or "deathtouch" in b.kw) and not y.indestructible and self.threat(b) <= self.threat(y)]
                pick = None
                if kill_safe:
                    pick = min(kill_safe, key=self.threat)
                elif trade:
                    pick = min(trade, key=self.threat)
                elif safe and y.P >= 3:
                    pick = min(safe, key=self.threat)
                elif o.life - dmg_in <= 6 or (y.is_commander and o.cdmg.get(id(y), 0) + y.P >= COMMANDER_DMG - 4):
                    pick = min(cands, key=self.threat)
                if pick:
                    blocks[y] = pick
                    avail.remove(pick)
                    dmg_in -= y.P
        # damage: first strike step then regular
        for step in ("first", "regular"):
            for y, t in list(assign.items()):
                if y not in p.bf:
                    continue
                fs = "first strike" in y.kw or "double strike" in y.kw
                if step == "first" and not fs:
                    continue
                if step == "regular" and fs and "double strike" not in y.kw:
                    continue
                b = blocks.get(y)
                if b is not None and b in b.ctrl.bf:
                    self.deal(y, b, y.P)
                    if "trample" in y.kw:
                        over = y.P - max(0, b.T - b.dmg)
                        if over > 0 and isinstance(t, Player):
                            self.hit_player(p, y, t, over)
                elif b is None:
                    if isinstance(t, Player):
                        self.hit_player(p, y, t, y.P)
                    elif t in t.ctrl.bf:
                        t.loyalty -= y.P
                        self.log(f"{y} hits planeswalker {t} -> {t.loyalty}")
            for y, b in blocks.items():
                if b not in b.ctrl.bf or y not in p.bf:
                    continue
                bfs = "first strike" in b.kw or "double strike" in b.kw
                if (step == "first") == bfs or (step == "regular" and "double strike" in b.kw):
                    self.deal(b, y, b.P)
            self.check()
            if self.winner:
                return

    def can_block(self, b, y, o):
        if b.tags.get("cant_block"):
            return False
        if "flying" in y.kw and not ({"flying", "reach"} & b.kw):
            return False
        if y.tags.get("unblockable") or "unblockable" in y.kw or y.ctrl.flags.get("pro_creatures"):
            return False
        if "flying" in b.kw and y.ctrl.flags.get("no_fly_block"):  # Storm, Windrider
            return False
        if "Wall" in b.card.subtypes and False:
            return True
        return True

    def deal(self, src, dst, n):
        if n <= 0:
            return
        if src.gear:
            GEAR.on_deal(self, src, dst, n)
        self.damage(dst, n)
        if "deathtouch" in src.kw and not dst.indestructible:
            dst.dmg = max(dst.dmg, dst.T)
        if "lifelink" in src.kw:
            self.gain(src.ctrl, n)

    def damage(self, y, n):
        """Noncombat or combat damage to a permanent; fires its 'damaged' hook."""
        if n <= 0 or y not in y.ctrl.bf:
            return
        if "Planeswalker" in y.card.types and not y.creature:
            y.loyalty -= n
            return
        if y.gear:
            n = GEAR.prevent(self, y, n)
            if n <= 0:
                return
        y.dmg += n
        f = self.hook(y.name, "damaged")
        if f:
            f(self, y.ctrl, y, n)

    def instant_answer(self, y):
        """Opponents of y's controller who hold instant removal that can hit y use it now. True if y is gone."""
        p = y.ctrl
        for o in p.opponents():
            for k in list(o.hand):
                if "Instant" not in k.types or self.hook(k.name, "cast"):
                    continue
                e = next((e for e in k.effects if e.kind == "removal" and e.trigger == "cast"), None)
                if e and y in self.removal_targets(o, e.p) and o.pay(o.total_cost(k)):
                    o.hand.remove(k)
                    o.gy.append(k)
                    self.log(f"{o} answers {y} with {k.name}")
                    mode = e.p.get("mode")
                    self.leave(y, "exile" if mode == "exile" else "hand" if mode == "bounce" else "library" if mode == "tuck" else "gy")
                    return True
        return False

    def hit_player(self, p, y, o, n):
        if n <= 0 or o.lost:
            return
        if o.flags.get("pro_creatures") or o.flags.get("phased"):
            return
        self.lose_life(o, n)
        if "toxic" in y.kw or y.tags.get("toxic"):
            o.poison += y.tags.get("toxic", 1)
        if y.is_commander:
            o.cdmg[id(y.card)] = o.cdmg.get(id(y.card), 0) + n
        if "lifelink" in y.kw:
            self.gain(p, n)
        if self.monarch is o:
            self.monarch = p
        for e in y.card.effects:
            if e.trigger == "hit":
                self.effect(p, e, y)
        f = self.hook(y.name, "hit")
        if f:
            f(self, p, y, o)
        if y.gear and not self.winner:
            GEAR.on_hit(self, p, y, o, n)
        for fn in list(p.flags.get("on_hit", {}).values()):
            fn(self, p, y, o, n)

    # ---------- turn ----------
    def take_turn(self, p):
        self.active = p
        p.land_played = False
        p.spells_this_turn = 0
        p.mana_bonus = 0
        for q in self.players:
            q.life_lost_turn = 0
            q.gained_turn = 0
            q.drawn_turn = 0
            q.discarded_turn = 0
            q.gy_in_turn = 0
            q.flags.pop("_step_drawn", None)
        self.died_turn = 0  # nontoken creatures that died this turn (Rise of the Dread Marn)
        if p.flags.get("phased"):
            p.flags.pop("phased")
        for y in p.bf:
            stun = bool(y.tags.pop("stun", False))
            y.tapped = (stun or any(fn(self, y) for fn in self.no_untap.values())) and y.tapped  # a stun counter replaces one untap
            y.sick = False
            y.tags.pop("used", None)
            y.tags.pop("fresh", None)
        # upkeep
        for y in list(p.bf):
            if y not in p.bf:
                continue
            for e in y.card.effects:
                if e.trigger == "upkeep":
                    self.effect(p, e, y)
            f = self.hook(y.name, "upkeep")
            if f:
                f(self, p, y)
        for q in self.alive():
            for y in list(q.bf):
                f = self.hook(y.name, "each_upkeep")
                if f and y in q.bf:
                    f(self, q, y)
        for fn in list(p.flags.get("turn_hooks", {}).values()):
            fn(self, p)
        self.check()
        if p.lost or self.winner:
            return
        if not (self.round == 1 and p is self.players[0] and len(self.players) == 2):
            self.in_draw_step = True
            self.draw(p)
            self.in_draw_step = False
        if p.lost or self.winner:
            return
        self.phase = "main1"
        self.main_phase(p)
        if p.lost or self.winner:
            return
        self.phase = "combat"
        self.extra_combats = 0
        self.combat(p)
        n = 0
        while self.extra_combats > 0 and n < 15 and not p.lost and not self.winner:
            self.extra_combats -= 1
            n += 1
            self.log(f"{p}: additional combat {n}")
            self.combat(p)
        self.extra_combats = 0
        if p.lost or self.winner:
            return
        self.phase = "main2"
        self.main_phase(p)  # second main: cast what combat freed up
        if p.lost or self.winner:
            return
        self.end_step(p)

    def end_step(self, p):
        for y in list(p.bf):
            if y not in p.bf:
                continue
            for e in y.card.effects:
                if e.trigger == "end":
                    if e.kind == "tokens" and "gained life this turn" in y.card.text and not p.gained_turn:
                        continue
                    self.effect(p, e, y)
            f = self.hook(y.name, "end")
            if f:
                f(self, p, y)
        for q in self.alive():
            for y in list(q.bf):
                f = self.hook(y.name, "each_end")
                if f:
                    f(self, q, y)
        for fn in list(self.delayed):
            self.delayed.remove(fn)
            fn()
        if self.monarch is p:
            self.draw(p)
        # opponents use held instant removal at end of turn
        for o in p.opponents():
            for c in list(o.hand):
                if "Instant" in c.types and any(e.kind == "removal" for e in c.effects) and not self.hook(c.name, "cast"):
                    q = next(e.p for e in c.effects if e.kind == "removal")
                    t = self.best_target(o, self.removal_targets(o, q))
                    if t and self.threat(t) >= 5 and o.can_pay(c.cost):
                        self.cast(o, c)
                        break
        self.check()
        # cleanup
        mh = p.flags.get("max_hand", 7)  # Cursed Rack
        if len(p.hand) > mh and not p.flags.get("no_max_hand"):
            self.discard(p, self.choose_discard(p, len(p.hand) - mh))
        for q in self.players:
            for y in q.bf:
                y.dmg = 0
                y.eot_pump = (0, 0)
                y.indestructible_eot = False

    def play(self):
        while not self.winner and self.round < MAX_ROUNDS:
            self.round += 1
            for p in list(self.players):
                if p.lost:
                    continue
                self.take_turn(p)
                while p in self.extra_turns and not self.winner and not p.lost:
                    self.extra_turns.remove(p)
                    self.log(f"{p} takes an extra turn")
                    self.take_turn(p)
                if self.winner:
                    break
        return self.winner, self.round


def _token_card(name, p, t, kw, types=("Creature",)):
    key = ("tok", name, p, t, tuple(sorted(kw)), types)
    c = _tok_cache.get(key)
    if c is None:
        from cards import Card
        c = Card(name=name, cost={"gen": 0, "X": False}, cmc=0, types=set(types), subtypes=set(), power=p, toughness=t, kw=set(kw))
        _tok_cache[key] = c
    return c


def _treasure():
    from cards import Card
    c = _tok_cache.get("treasure")
    if c is None:
        c = Card(name="Treasure", cost={"gen": 0, "X": False}, cmc=0, types={"Artifact"}, subtypes=set(), produces=tuple(COLORS), mana_amt=1)
        c.tok = True
        _tok_cache["treasure"] = c
    return c


_tok_cache = {}
