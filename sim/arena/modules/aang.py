"""Avatar Aang (vault: avatar-aang, the middle kid's deck; She-Ra also runs Aang).

Bending, as the arena models it (Avatar: The Last Airbender set):
  earthbend N   a land becomes a 0/0 haste creature with N +1/+1 counters -> an N/N haste "Earthbent Land"
                token; when it attacks, one of your untapped lands taps (it returns when the creature dies, so no land is lost)
  airbend       exile a nonland permanent; its owner may recast it for {2} -> the best opposing permanent goes
                to its owner's hand (a commander to the command zone) and costs exactly {2} until it re-enters. With no opposing target, a required airbend
                hits your own Earthbent Land.
  firebending N when the creature attacks (the red mana it makes is ignored)
  waterbend {X} pay X, tapping your untapped artifacts and creatures as mana (no summoning-sickness limit)

Avatar Aang draws a card for every bend, and bending all four ways in one turn flips him into Aang, Master of
Elements: spells cost {W}{U}{B}{R}{G} less (colored pips first, the rest off generic) for the rest of the turn,
then at the next upkeep he flips back: gain 4, draw 4, four +1/+1 counters, 4 damage to each opponent.
The AI does earth/air in main 1, firebends by attacking with Aang, then waterbends in main 2 to finish the set.

Generic: any card whose text says "When ... enters, earthbend N" / "airbend up to one", or has firebending,
gets those hooks automatically, so other decks with ATLA cards play them too.
"""
import re

import engine
from engine import HOOKS
from modules.jace import strip
from cards import card, db

H = HOOKS
AANG = "Avatar Aang"
KINDS = ("earth", "air", "fire", "water")


def reg(name, **kw):
    d = H.setdefault(name, {})
    for k, v in kw.items():
        d.setdefault(k, v)


# ---------------- bend bookkeeping ----------------
def bent(g, p):
    stamp = (g.round, id(g.active))
    if p.flags.get("bent_stamp") != stamp:
        p.flags["bent_stamp"] = stamp
        p.flags["bent"] = set()
    return p.flags["bent"]


def front_aang(p):
    return [y for y in p.bf if y.name == AANG and not y.tags.get("master")]


def did_bend(g, p, kind):
    b = bent(g, p)
    b.add(kind)
    for y in front_aang(p):
        g.draw(p, 1)
        if len(b) == 4 and y in p.bf and not y.tags.get("master"):
            to_master(g, p, y)


def needs(g, p, kind):
    """Would bending this way now help Aang (draw at least; flip if it's the last missing kind)?"""
    return bool(front_aang(p)) and kind not in bent(g, p)


# ---------------- the four bends ----------------
def earthbend(g, p, n):
    if n <= 0 or not p.lands():
        return
    have = [y for y in p.bf if y.tags.get("earthbent")]
    if len(have) >= len(p.lands()):  # every land is already a creature: stack the counters
        y = min(have, key=lambda z: z.P)
        y.counters += n
        g.log(f"{p} earthbends {n} onto {y}")
        did_bend(g, p, "earth")
        return
    t = g.token(p, "Earthbent Land", n, n, {"haste"})
    for x in t:
        x.tags["earthbent"] = True
        if any(z.name == "Badgermole" for z in p.bf):
            x.kw.add("trample")
    p.flags["land_counters"] = p.flags.get("land_counters", 0) + n
    for z in p.bf:
        if z.name == "Toph, the Blind Bandit":
            z.power = p.flags["land_counters"]
    g.log(f"{p} earthbends {n}")
    did_bend(g, p, "earth")


def airbend(g, p, required=False, creature_only=False):
    cands = [y for o in p.opponents() if not o.flags.get("phased") for y in o.bf
             if not y.card.land and "hexproof" not in y.kw and "shroud" not in y.kw
             and (y.creature or not creature_only)]
    if cands:
        t = g.best_target(p, cands)
        g.log(f"{p} airbends {t} ({t.ctrl})")
        exile_airbent(g, t)
        did_bend(g, p, "air")
        return t
    if required or needs(g, p, "air"):
        own = [y for y in p.bf if y.tags.get("earthbent") or (y.token and y.creature)]
        if own:
            y = min(own, key=lambda z: z.P)
            g.leave(y, "exile")
            did_bend(g, p, "air")
    return None


def exile_airbent(g, t):
    """Airbend: the owner may cast it for {2} (from hand here; a commander from the command zone, no tax)."""
    o = t.owner
    if t.token:
        g.leave(t, "exile")
        return
    o.flags.setdefault("airbent", set()).add(t.card.name)
    o.flags.setdefault("cost_fn", {})["airbent"] = airbent_cost
    g.leave(t, "hand")


def airbent_cost(g, o, c, cost):
    if c.name in o.flags.get("airbent", ()):
        return {"gen": 2, "X": False}
    return cost


_enter = engine.Game.enter


def _enter_clear(self, p, c, *a, **kw):
    s = (kw.get("owner") or p).flags.get("airbent")
    if s:
        s.discard(c.name)
    return _enter(self, p, c, *a, **kw)


engine.Game.enter = _enter_clear


def earthbent_attack(g, p, y):
    """The animated land taps to attack, so it can't make mana this turn."""
    land = next((x for x in p.lands() if not x.tapped), None)
    if land:
        land.tapped = True


def firebend_attack(g, p, y):
    did_bend(g, p, "fire")


def wpay(g, p, n, use_creatures=True):
    """Waterbend {n}: tap untapped non-mana artifacts and (after combat) small creatures first, then mana."""
    helpers = [y for y in p.bf if not y.tapped and not y.card.produces and not y.card.land and not y.is_commander
               and ("Artifact" in y.card.types or (use_creatures and y.creature and g.phase != "main1" and y.P <= 3))]
    k = min(n, len(helpers))
    rest = n - k
    if rest and not p.can_pay({"gen": rest, "X": False}):
        return False
    for y in helpers[:k]:
        y.tapped = True
    if rest:
        p.pay({"gen": rest, "X": False})
    return True


def wcan(g, p, n):
    helpers = sum(1 for y in p.bf if not y.tapped and not y.card.produces and not y.card.land and not y.is_commander
                  and ("Artifact" in y.card.types or (y.creature and g.phase != "main1" and y.P <= 3)))
    return n <= helpers or p.can_pay({"gen": n - helpers, "X": False})


def waterbend(g, p, n):
    if not wpay(g, p, n):
        return False
    g.log(f"{p} waterbends {n}")
    did_bend(g, p, "water")
    return True


# ---------------- Avatar Aang ----------------
def to_master(g, p, y):
    y.tags["master"] = True
    y.power, y.tough = 6, 6
    y.tags["threat"] = 6
    p.flags.setdefault("cost_fn", {})[f"aang{id(y)}"] = wubrg_less
    g.log(f"{p}: Avatar Aang bends all four elements -> Aang, Master of Elements")


def wubrg_less(g, p, c, cost):
    if c.land or not any(y.name == AANG and y.tags.get("master") for y in p.bf):
        return cost
    cost = dict(cost)
    off = 5
    for col in "WUBRG":
        if cost.get(col):
            cost[col] -= 1
            off -= 1
    cost["gen"] = max(0, cost["gen"] - off)
    return cost


def aang_each_upkeep(g, q, y):
    if not y.tags.get("master"):
        return
    p = y.ctrl
    y.tags.pop("master")
    p.flags.get("cost_fn", {}).pop(f"aang{id(y)}", None)
    y.power, y.tough = 4, 4
    y.tags["threat"] = 2
    y.counters += 4
    g.log(f"{p}: Aang flips back: +4 life, 4 cards, 4 counters, 4 to each opponent")
    g.gain(p, 4)
    g.draw(p, 4)
    for o in p.opponents():
        g.lose_life(o, 4, y)
    g.check()


def aang_leaves(g, p, y, to):
    p.flags.get("cost_fn", {}).pop(f"aang{id(y)}", None)


def aang_combat_start(g, p, y):
    # attack to firebend when it draws a card or completes the set
    y.tags["attack_value"] = (4 if len(bent(g, p)) == 3 else 2) if needs(g, p, "fire") else 0


def aang_static(g, p, y):
    y.tags["threat"] = 2


strip(AANG, "static", "upkeep")
H[AANG] = dict(each_upkeep=aang_each_upkeep, leaves=aang_leaves, combat_start=aang_combat_start,
               attack=firebend_attack, static=aang_static)


# ---------------- hand-written cards ----------------
def want_bend(kind, base=None):
    def w(g, p, c):
        if needs(g, p, kind):
            return 7 + c.cmc * 0.3
        return base
    return w


def crossroads_etb(g, p, y):
    top = p.library[:5]
    pick = [c for c in top if "Creature" in c.types and c.cmc <= 4]
    if pick:
        c = max(pick, key=lambda c: c.cmc)
        p.library.remove(c)
        top.remove(c)
        g.enter(p, c, from_cast=False)
    for c in top:
        if c in p.library:
            p.library.remove(c)
            p.library.append(c)


def airbending_lesson(g, p, c, x):
    airbend(g, p, required=True)
    g.draw(p, 1)


def earthbending_lesson(g, p, c, x):
    earthbend(g, p, 4)


def avatars_wrath(g, p, c, x):
    keep = max(p.creatures(), key=g.threat, default=None)
    for q in g.alive():
        for y in list(q.creatures()):
            if y is not keep:
                exile_airbent(g, y)
    g.log(f"{p} Avatar's Wrath airbends every creature but {keep}")
    did_bend(g, p, "air")


def wrath_want(g, p, c):
    opp = max((sum(g.threat(y) for y in o.creatures()) for o in p.opponents()), default=0)
    mine = sum(g.threat(y) for y in p.creatures())
    return 7 if opp >= 14 and opp >= mine * 1.5 + 4 else -1


def sandbenders(g, p, c, x):
    big = [y for o in p.opponents() for y in o.creatures() if y.P >= 4 and not y.indestructible
           and "hexproof" not in y.kw and "shroud" not in y.kw]
    t = g.best_target(p, big)
    if t and (g.threat(t) >= 7 or not needs(g, p, "earth")):
        g.log(f"{p} Sandbenders' Storm destroys {t}")
        g.destroy(t)
    else:
        earthbend(g, p, 3)


def waterbending_lesson(g, p, c, x):
    g.draw(p, 3)
    if not waterbend(g, p, 2):
        g.discard(p, g.choose_discard(p, 1))


def crashing_wave(g, p, c, x):
    n = 3 if wcan(g, p, 3) else (1 if wcan(g, p, 1) else 0)
    if n and waterbend(g, p, n):
        ts = sorted([y for o in p.opponents() for y in o.creatures()], key=g.threat, reverse=True)[:n]
        for y in ts:
            y.tapped = True
            y.tags["stun"] = True


def fire_nation_attacks(g, p, c, x):
    g.token(p, "Fire Nation Soldier", 2, 2, n=2)


def appa_trigger(g, p, y):
    if not needs(g, p, "air"):
        return
    own = [z for z in p.bf if z is not y and not z.card.land and not z.is_commander
           and (z.tags.get("earthbent") or (not z.token and z.card.cmc <= 3 and H.get(z.name, {}).get("etb")))]
    if own:
        z = min(own, key=lambda z: (not z.tags.get("earthbent"), z.card.cmc))
        exile_airbent(g, z)
        g.log(f"{p}: Appa airbends {z}")
        did_bend(g, p, "air")


def bitter_work_activate(g, p, y):
    if y.tags.get("exhausted") or g.active is not p or g.phase == "combat":
        return False
    if p.can_pay({"gen": 4, "X": False}) and (needs(g, p, "earth") or p.mana_available() >= 8):
        p.pay({"gen": 4, "X": False})
        y.tags["exhausted"] = True
        earthbend(g, p, 4)
        return True
    return False


def toph_teacher_spell(g, p, y, c):
    earthbend(g, p, 1)


def toph_metal_end(g, p, y):
    earthbend(g, p, 2)


def boulder_attack(g, p, y):
    earthbend(g, p, sum(1 for z in p.creatures() if z.P >= 4))


def waterbender_activate(n, payoff=None, own_turn=True, once=True):
    def act(g, p, y):
        if g.phase == "combat" or (own_turn and g.active is not p) or (once and y.tags.get("wb_used")):
            return False
        if not (needs(g, p, "water") and (g.phase == "main2" or len(bent(g, p)) == 3)) and not payoff:
            return False
        if payoff and not needs(g, p, "water") and p.mana_available() - n < 2 + g.reserve(p):
            return False
        if not wcan(g, p, n):
            return False
        if waterbend(g, p, n):
            y.tags["wb_used"] = True
            if payoff:
                payoff(g, p, y)
            return True
        return False
    return act


def patrol_payoff(g, p, y):
    y.tapped = True
    ts = sorted([z for o in p.opponents() for z in o.creatures() if not z.tapped], key=g.threat, reverse=True)
    if ts:
        ts[0].tapped = True


def katara_draw(g, p, y):
    g.draw(p, 1)


def kyoshi_etb(g, p, y):
    y.tags["lore"] = 1
    n = max((z.P for z in p.creatures()), default=0)
    g.log(f"{p} The Legend of Kyoshi I: draw {n}")
    g.draw(p, n)


def kyoshi_upkeep(g, p, y):
    y.tags["lore"] = y.tags.get("lore", 1) + 1
    if y.tags["lore"] == 2:
        earthbend(g, p, len(p.hand) + 1)  # after the draw step: one more card in hand
    elif y.tags["lore"] >= 3:
        g.leave(y, "exile")
        g.token(p, "Avatar Kyoshi", 5, 4)
        g.log(f"{p}: The Legend of Kyoshi becomes Avatar Kyoshi")


def avatar_kyoshi_upkeep(g, p, y):
    p.mana_bonus += max((z.P for z in p.creatures()), default=0)


reg("Aang, Swift Savior", etb=lambda g, p, y: airbend(g, p, creature_only=True))
reg("Aang, at the Crossroads", etb=crossroads_etb)
reg("Aang, the Last Airbender", etb=lambda g, p, y: airbend(g, p))
reg("Airbender Ascension", etb=lambda g, p, y: airbend(g, p, creature_only=True))
reg("Airbending Lesson", cast=airbending_lesson, want=want_bend("air", 4.5))
reg("Earthbending Lesson", cast=earthbending_lesson, want=want_bend("earth", 5.5))
reg("Avatar's Wrath", cast=avatars_wrath, want=wrath_want)
reg("Sandbenders' Storm", cast=sandbenders, want=want_bend("earth", 5))
reg("Waterbending Lesson", cast=waterbending_lesson, want=want_bend("water", 5.5))
reg("Crashing Wave", cast=crashing_wave, want=want_bend("water", 3.5))
reg("Fire Nation Attacks", cast=fire_nation_attacks)
reg("Fire Nation Soldier", attack=firebend_attack)
reg("Earthbent Land", attack=earthbent_attack)
reg("Appa, Loyal Sky Bison", etb=appa_trigger, attack=appa_trigger)
reg("Bitter Work", activate=bitter_work_activate)
reg("Toph, Hardheaded Teacher", spellcast=toph_teacher_spell)
reg("Toph, the First Metalbender", end=toph_metal_end)
reg("The Boulder, Ready to Rumble", attack=boulder_attack)
reg("Flexible Waterbender", activate=waterbender_activate(3))
reg("North Pole Patrol", activate=waterbender_activate(3, patrol_payoff))
reg("Katara, Water Tribe's Hope", activate=waterbender_activate(1))
reg("Katara, Bending Prodigy", activate=waterbender_activate(6, katara_draw, once=False))
reg("The Legend of Kyoshi", etb=kyoshi_etb, upkeep=kyoshi_upkeep)
reg("Avatar Kyoshi", upkeep=avatar_kyoshi_upkeep)
for n in ("Airbending Lesson", "Earthbending Lesson", "Sandbenders' Storm", "Waterbending Lesson", "Fire Nation Attacks"):
    strip(n, "cast")


# ---------------- generic bending text ----------------
def _generic():
    rows = db().cards
    for name, r in list(rows.items()):
        t = (r.get("oracle_text") or "")
        if "bend" not in t.lower():
            continue
        name = name.split(" // ")[0]
        t = t.split(" // ")[0].lower()
        m = re.search(r"when [^.]*enters,[^.]*earthbend (\d+)", t)
        if m:
            n = int(m.group(1))
            reg(name, etb=lambda g, p, y, n=n: earthbend(g, p, n))
        if re.search(r"when [^.]*enters,[^.]*airbend up to one", t):
            reg(name, etb=lambda g, p, y: airbend(g, p))
        if re.search(r"(^|\n|, )firebending", t):
            reg(name, attack=firebend_attack)


_generic()
