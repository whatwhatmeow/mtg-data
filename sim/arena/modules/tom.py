"""Sagas for every deck, plus Tom Bombadil (vault: tom-bombadil = Tom's Bombs, tom-bombadil-oldest).

Generic saga engine: chapter lines ("I —", "I, II —") are parsed with the same Oracle-text parser as spells
and run when their chapter is reached. A Saga (or Summon Saga creature) enters with one lore counter and runs
chapter I; it gains a counter at the start of its controller's first main phase (right after the draw step);
after the final chapter it is sacrificed, or, if it transforms ("Exile this Saga, then return it ...
transformed"), its back face comes back as a creature with the back face's power/toughness. Proliferate,
Satsuki and Clockspinning add lore counters, which run the next chapter at once.

Tom Bombadil: hexproof + indestructible with 4+ lore counters among your Sagas; once per turn, when a final
chapter resolves, reveal until a Saga and put it onto the battlefield (it runs chapter I). Narci drains for
the Saga's mana value. Ondu Spiritdancer copies the first enchantment each turn. Summon: Bahamut's Mega Flare
and The World Spell's chapter III are hand-written. Not modelled: read ahead (always starts at I),
Hex Parasite/Power Conduit counter tricks, the Gates (Maze's End) plan.
"""
import re

import cards
import engine
from engine import HOOKS

H = HOOKS
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7}
CHAP = re.compile(r"^((?:I|II|III|IV|V|VI|VII)(?:, (?:I|II|III|IV|V|VI|VII))*) — (.*)$")
HAND_WRITTEN = {"The Legend of Kyoshi"}  # sagas with their own module


def reg(name, **kw):
    d = H.setdefault(name, {})
    for k, v in kw.items():
        d.setdefault(k, v)


# ---------------- parse chapters onto Card objects ----------------
def _chapters(c, ident):
    out, final = {}, 0
    for line in c.text.split("\n"):
        m = CHAP.match(line.strip())
        if not m:
            continue
        body = re.sub(r"\([^)]*\)", "", m.group(2)).strip()
        if re.match(r"^[A-Z][\w' -]+ — ", body):  # named chapter ("Mega Flare — ...")
            body = body.split(" — ", 1)[1]
        effs = cards._effects(body, "cast", ident)
        tr = "transformed" in body.lower() and "exile this saga" in body.lower()
        for r in m.group(1).split(", "):
            n = ROMAN[r]
            out.setdefault(n, []).extend(effs)
            final = max(final, n)
            if tr:
                out.setdefault("transform", n)
    return out, final


_prev_card = cards.card


def _card_sagas(name, ident="WUBRG"):
    c = _prev_card(name, ident)
    if "Saga" in c.subtypes and not hasattr(c, "chapters"):
        ch, final = _chapters(c, ident)
        c.chapters, c.final = ch, final
        c.effects = [e for e in c.effects if e.trigger != "static"]
        r = cards.db().get(name) or cards.db().get(c.name)
        c.back = None
        if r and " // " in r["type_line"]:
            bt = r["type_line"].split(" // ")[1]
            if "Creature" in bt:
                c.back = (r["name"].split(" // ")[1], cards._int(r["power"].split(" // ")[1]) if " // " in (r["power"] or "") else 2,
                          cards._int(r["toughness"].split(" // ")[1]) if " // " in (r["toughness"] or "") else 2)
    return c


cards.card = _card_sagas
engine.card = _card_sagas


# ---------------- lore counters ----------------
def is_saga(y):
    return hasattr(y.card, "chapters") and y.card.name not in HAND_WRITTEN


def lore_total(p):
    return sum(y.tags.get("lore", 0) for y in p.bf if is_saga(y))


def update_tom(p):
    on = lore_total(p) >= 4
    for y in p.bf:
        if y.name == "Tom Bombadil":
            if on:
                y.kw |= {"hexproof", "indestructible"}
            elif not y.tags.get("kw_own"):
                y.kw -= {"hexproof", "indestructible"}


def add_lore(g, p, y, n=1):
    """Put n lore counters on saga y, running each chapter reached."""
    for _ in range(n):
        if y not in p.bf or y.tags.get("done"):
            return
        y.tags["lore"] = y.tags.get("lore", 0) + 1
        run_chapter(g, p, y, y.tags["lore"])
        if p.lost or g.winner:
            return
    update_tom(p)


def run_chapter(g, p, y, n):
    c = y.card
    f = H.get(c.name, {}).get(f"ch{n}")
    if f:
        f(g, p, y)
    else:
        for e in c.chapters.get(n, []):
            g.effect(p, e, y)
            if p.lost or g.winner:
                return
    g.check()
    if n >= c.final and y in p.bf and not y.tags.get("done"):
        y.tags["done"] = True
        final_chapter(g, p, y)


def final_chapter(g, p, y):
    c = y.card
    for z in list(p.bf):
        if z.name == "Narci, Fable Singer":
            for o in p.opponents():
                g.lose_life(o, c.cmc, z)
            g.gain(p, c.cmc)
    tom = next((z for z in p.bf if z.name == "Tom Bombadil"), None)
    stamp = (g.round, id(g.active))
    if tom and tom.tags.get("tom_stamp") != stamp:
        tom.tags["tom_stamp"] = stamp
        lib = p.library
        i = next((k for k, d in enumerate(lib) if "Saga" in d.subtypes), None)
        if i is not None:
            d = lib.pop(i)
            rest, p.library = lib[:i], lib[i:]
            g.rng.shuffle(rest)
            p.library.extend(rest)
            g.log(f"{p}: Tom Bombadil finds {d.name}")
            # the new saga enters after this one is gone
            sacrifice_saga(g, p, y)
            g.enter(p, d, from_cast=False)
            update_tom(p)
            return
    sacrifice_saga(g, p, y)


def sacrifice_saga(g, p, y):
    if y not in p.bf:
        return
    back = y.card.back if y.card.chapters.get("transform") else None
    g.leave(y, "exile" if back else "gy")
    if back:
        name, pw, tg = back
        t = g.token(p, name, pw, tg)
        for x in t:
            x.token = False  # it's the real card
        g.log(f"{p}: {y.card.name} returns transformed as {name}")
    for z in p.bf:
        if z.name == "Narci, Fable Singer":
            g.draw(p, 1)
    update_tom(p)


# ---------------- engine wrappers ----------------
_enter = engine.Game.enter


def _enter_saga(self, p, c, *a, **kw):
    x = _enter(self, p, c, *a, **kw)
    if x is not None and x in p.bf and is_saga(x):
        add_lore(self, p, x, 1)
    if x is not None and "Enchantment" in c.types and not kw.get("token"):
        for z in list(p.bf):
            if z.name == "Ondu Spiritdancer" and z is not x and z.tags.get("ondu") != (self.round, id(self.active)):
                z.tags["ondu"] = (self.round, id(self.active))
                cp = _enter(self, p, c, token=True)
                if cp in p.bf and is_saga(cp):
                    add_lore(self, p, cp, 1)
                self.log(f"{p}: Ondu Spiritdancer copies {c.name}")
                break
    return x


engine.Game.enter = _enter_saga

_main = engine.Game.main_phase


def _main_saga(self, p):
    if self.phase == "main1" and self.active is p:
        for y in [y for y in p.bf if is_saga(y)]:
            if p.lost or self.winner:
                return
            add_lore(self, p, y, 1)
    return _main(self, p)


engine.Game.main_phase = _main_saga


def proliferate(g, p):
    for y in [y for y in p.bf if is_saga(y)]:
        add_lore(g, p, y, 1)
    for y in p.bf:
        if y.counters > 0 and not y.card.land:
            y.counters += 1


# ---------------- cards ----------------
def satsuki_activate(g, p, y):
    if y.sick or g.phase != "main1" or not any(is_saga(z) for z in p.bf):
        return False
    y.tapped = True
    g.log(f"{p}: Satsuki adds a lore counter to each Saga")
    for z in [z for z in p.bf if is_saga(z)]:
        add_lore(g, p, z, 1)
    return True


def clockspinning(g, p, c, x):
    s = [z for z in p.bf if is_saga(z)]
    if s:
        z = max(s, key=lambda z: z.tags.get("lore", 0))
        g.log(f"{p}: Clockspinning adds lore to {z}")
        add_lore(g, p, z, 1)


def clock_want(g, p, c):
    s = [z for z in p.bf if is_saga(z)]
    if not s:
        return -1
    return 6 if any(z.tags.get("lore", 0) + 1 >= z.card.final for z in s) else 3


def bahamut_ch4(g, p, y):
    n = sum(z.card.cmc for z in p.bf if z is not y and not z.token)
    g.log(f"{p}: Mega Flare for {n}")
    for o in p.opponents():
        g.lose_life(o, n, y)


def world_spell_ch3(g, p, y):
    for _ in range(2):
        cs = [c for c in p.hand if c.permanent and not c.land and "Saga" not in c.subtypes]
        if not cs:
            break
        c = max(cs, key=lambda c: c.cmc)
        p.hand.remove(c)
        g.enter(p, c, from_cast=False)


reg("Satsuki, the Living Lore", activate=satsuki_activate)
reg("Evolution Sage", landfall=lambda g, p, y, land: proliferate(g, p))
reg("Clockspinning", cast=clockspinning, want=clock_want)
reg("Summon: Bahamut", ch4=bahamut_ch4)
reg("The World Spell", ch3=world_spell_ch3)
reg("Tom Bombadil", static=lambda g, p, y: y.tags.__setitem__("threat", 3))


# ---------------- hand-written chapters (the ones the parser can't read and that matter) ----------------
from modules.lawyer import steal  # noqa: E402


def opp_creatures(g, p, ok=lambda y: True):
    return [y for o in p.opponents() for y in o.creatures()
            if "hexproof" not in y.kw and "shroud" not in y.kw and ok(y)]


def best(g, p, ys):
    return g.best_target(p, ys) if ys else None


def stun_best(n):
    def ch(g, p, y):
        for t in sorted(opp_creatures(g, p), key=g.threat, reverse=True)[:n]:
            t.tapped = True
            t.tags["stun"] = True
    return ch


def draw_per_tapped(g, p, y):
    lead = max(p.opponents(), key=lambda o: sum(1 for z in o.creatures() if z.tapped), default=None)
    if lead:
        g.draw(p, sum(1 for z in lead.creatures() if z.tapped))


def copy_token(g, p, y):
    toks = [z for z in p.bf if z.token and z.creature and not z.tags.get("earthbent")]
    if toks:
        t = max(toks, key=lambda z: z.P + z.T)
        g.token(p, t.name, t.power, t.tough, set(t.kw))


def steal_while(kind="creature", nonlegendary=False, each=False):
    def ch(g, p, y):
        opps = p.opponents() if each else [g.leader(p)] if g.leader(p) else []
        for o in opps:
            if o is None or o.lost:
                continue
            cs = [z for z in o.bf if not z.card.land and "hexproof" not in z.kw and "shroud" not in z.kw
                  and (kind != "creature" or z.creature) and (kind != "artifact" or "Artifact" in z.card.types)
                  and not (nonlegendary and z.card.legendary)]
            t = best(g, p, cs)
            if t:
                steal(g, p, t)
                y.tags.setdefault("stolen", []).append((t, o))
                g.log(f"{p}: {y.card.name} takes {t}")
    return ch


def reanimate_any(g, p, y):
    cs = [(c, q) for q in g.players for c in q.gy if "Creature" in c.types]
    if cs:
        c, q = max(cs, key=lambda t: t[0].cmc + t[0].power)
        q.gy.remove(c)
        g.enter(p, c, from_cast=False, owner=q)
        g.log(f"{p} reanimates {c.name}")


def opp_discard_best_creature(g, p, y):
    o = g.leader(p) or (p.opponents() or [None])[0]
    if o:
        cs = [c for c in o.hand if "Creature" in c.types or "Planeswalker" in c.types]
        if cs:
            g.discard(o, [max(cs, key=lambda c: c.cmc)])


def each_opp_sac(n_life=0):
    def ch(g, p, y):
        for o in p.opponents():
            cs = [z for z in o.bf if z.creature or "Planeswalker" in z.card.types]
            if cs:
                g.leave(min(cs, key=g.threat), "gy")
            if n_life:
                g.lose_life(o, n_life, y)
        g.check()
    return ch


def each_opp_discard(g, p, y):
    for o in p.opponents():
        if o.hand:
            g.discard(o, g.choose_discard(o, 1))


def look7(g, p, y):
    top = p.library[:7]
    cs = [c for c in top if c.permanent and not c.land and "Saga" not in c.subtypes]
    if cs:
        c = max(cs, key=lambda c: c.cmc)
        p.library.remove(c)
        p.hand.append(c)


def token_ch(name, pw, tg, kw=()):
    return lambda g, p, y: g.token(p, name, pw, tg, set(kw))


def team(dp, dt, kw=()):
    def ch(g, p, y):
        for z in p.creatures():
            z.eot_pump = (z.eot_pump[0] + dp, z.eot_pump[1] + dt)
            z.kw |= set(kw)
    return ch


def pump_best(n):
    def ch(g, p, y):
        cs = p.creatures()
        if cs:
            z = max(cs, key=lambda z: z.P)
            z.eot_pump = (z.eot_pump[0] + n, z.eot_pump[1] + n)
            z.kw.add("trample")
    return ch


def kiora_tap(g, p, y):
    o = g.leader(p)
    if o:
        for z in o.bf:
            if not z.card.land:
                z.tapped = True
                z.tags["stun"] = True


def kiora_steal(g, p, y):
    o = g.leader(p)
    cs = [z for z in o.bf if not z.card.land and "hexproof" not in z.kw] if o else []
    t = best(g, p, cs)
    if t:
        steal(g, p, t)
        t.tapped = False


def kami_bounce(g, p, y):
    cs = [z for o in p.opponents() for z in o.bf if not z.card.land and "hexproof" not in z.kw]
    t = best(g, p, cs)
    if t:
        g.leave(t, "hand")
    each_opp_discard(g, p, y)


def one_ring_wipe(g, p, y):
    for q in g.alive():
        for z in list(q.creatures()):
            if not z.card.legendary:
                g.destroy(z)
    g.check()


def one_ring_drain(g, p, y):
    for o in p.opponents():
        g.lose_life(o, sum(1 for c in o.gy if "Creature" in c.types), y)
    g.check()


def tutor_legend(g, p, y):
    cs = [c for c in p.library if "Creature" in c.types and c.legendary]
    if cs:
        c = max(cs, key=lambda c: c.cmc)
        p.library.remove(c)
        p.hand.append(c)


def akroan_end(g, p, y):
    for o in p.opponents():
        for z in list(o.creatures()):
            if z.tapped and z.P >= z.T:
                g.destroy(z)
    g.check()


def horus_draw(g, p, y):
    g.draw(p, sum(1 for z in p.creatures() if z.owner is not p))


def showdown(g, p, y):
    g.draw(p, 4)  # exiled with permission to play: close enough to drawing them


def gil_galad(g, p, y):
    cs = p.creatures()
    if cs:
        max(cs, key=lambda z: z.P).counters += 2


def kujata1(g, p, y):
    for t in sorted(opp_creatures(g, p, lambda z: z.T - z.dmg <= 3), key=g.threat, reverse=True)[:2]:
        g.damage(t, 3)
    g.check()


def garuda1(g, p, y):
    t = best(g, p, opp_creatures(g, p, lambda z: z.tapped and z.T - z.dmg <= 4))
    if t:
        g.damage(t, 4)
        g.check()


def valefor1(g, p, y):
    for o in p.opponents():
        cs = o.creatures()
        if cs:
            g.leave(max(cs, key=lambda z: z.card.cmc), "hand")


def titan_lands(g, p, y):
    lands = [c for c in p.gy if c.land]
    p.gy[:] = [c for c in p.gy if not c.land]
    for c in lands:
        x = g.enter(p, c, from_cast=False)
        if x is not None:
            x.tapped = True


def mill(n):
    def ch(g, p, y):
        for _ in range(min(n, len(p.library))):
            p.gy.append(p.library.pop(0))
    return ch


def yojimbo_tax(g, p, y):
    p.flags.setdefault("atk_tax", {})[f"yoj{id(y)}"] = lambda g, d: 2


def yojimbo_treasure(g, p, y):
    p.flags.get("atk_tax", {}).pop(f"yoj{id(y)}", None)
    n = sum(1 for o in p.opponents() if any(z.P >= 4 for z in o.creatures()))
    for _ in range(n):
        g.effect(p, cards.Effect("cast", "treasure", {"n": 1}), y)


CH = {
    "City of Death": {k: copy_token for k in (2, 3, 4, 5, 6)},
    "Kiora Bests the Sea God": {2: kiora_tap, 3: kiora_steal},
    "Summon: Titan": {1: mill(5), 2: titan_lands, 3: pump_best(5)},
    "Summon: Yojimbo": {2: yojimbo_tax, 3: yojimbo_tax, 4: yojimbo_treasure},
    "The Cruelty of Gix": {1: opp_discard_best_creature, 3: reanimate_any},
    "The Eldest Reborn": {1: each_opp_sac(), 2: each_opp_discard, 3: reanimate_any},
    "The Kami War": {2: kami_bounce},
    "The World Spell": {1: look7, 2: look7},
    "There and Back Again": {},
    "Scroll of Isildur": {1: steal_while("artifact"), 2: stun_best(2), 3: draw_per_tapped},
    "One Ring to Rule Them All": {2: one_ring_wipe, 3: one_ring_drain},
    "Battle at the Helvault": {3: token_ch("Avacyn", 8, 8, ("flying", "vigilance", "indestructible"))},
    "In the Darkness Bind Them": {},
    "Three Blind Mice": {2: copy_token, 3: copy_token, 4: team(1, 1, ("vigilance",))},
    "War of the Last Alliance": {1: tutor_legend, 2: tutor_legend, 3: team(0, 0, ("double strike",))},
    "The Akroan War": {1: steal_while("creature"), 3: akroan_end},
    "The Horus Heresy": {1: steal_while("creature", nonlegendary=True, each=True), 2: horus_draw},
    "Showdown of the Skalds": {1: showdown},
    "Fall of Gil-galad": {2: gil_galad},
    "The Weatherseed Treaty": {3: pump_best(5)},
    "Firja's Retribution": {3: team(0, 0, ("double strike",))},
    "Summon: Anima": {4: each_opp_sac(3)},
    "Summon: Shiva": {1: stun_best(1), 2: stun_best(1), 3: draw_per_tapped},
    "Summon: Valefor": {1: valefor1, 2: stun_best(1), 3: stun_best(1), 4: stun_best(1)},
    "Summon: Primal Garuda": {1: garuda1},
    "Summon: Kujata": {1: kujata1},
}
for _n, _chs in CH.items():
    for _k, _f in _chs.items():
        reg(_n, **{f"ch{_k}": _f})
reg("There and Back Again", ch3=token_ch("Smaug", 6, 6, ("flying", "haste")))

_sac = sacrifice_saga


def sacrifice_saga(g, p, y):  # noqa: F811  stolen-while-this-saga-remains permanents go home
    for t, o in y.tags.pop("stolen", []):
        if t in p.bf and not o.lost:
            p.bf.remove(t)
            t.ctrl = o
            o.bf.append(t)
    p.flags.get("atk_tax", {}).pop(f"yoj{id(y)}", None)
    _sac(g, p, y)
