"""Both Doom decks.

Doom's Big Wheels (vault: doctor-doom, Doctor Doom, King of Latveria): discard lands for Doom's drain,
wheel the table with payoffs out (Tinybones, Glint-Horn, Cool but Rude, Monument, Psychosis Crawler,
Waste Not, Bone Miser, Archfiend of Ifnir, Living Laser, Seismic Assault), copy Doom with Irma and
Taskmaster, and win off an empty library with Jace, Wielder of Mysteries.

Latveria Does Not Negotiate (vault: doom-unrivaled, Doctor Doom, Unrivaled): get Doom untapped, empty
the library (Tainted Pact, Demonic Consultation, Leveler cast or reanimated, Inverter of Truth on an empty
graveyard, Doomsday), then tap Doom to win. Rituals and Mana Geyser are here too.
"""
import engine
from engine import HOOKS
from modules.jace import strip
from cards import Effect

TUTOR = Effect("cast", "tutor", {})

H = HOOKS
DOOM_KL = "Doctor Doom, King of Latveria"
DOOM_UN = "Doctor Doom, Unrivaled"


def each_opp_loses(g, p, n):
    for o in p.opponents():
        g.lose_life(o, n)
    g.check()


def connive(g, p, y):
    g.draw(p)
    d = g.choose_discard(p, 1)
    if d:
        g.discard(p, d)
        if not d[0].land and y in p.bf:
            y.counters += 1


# ---------------- Doom, King of Latveria and his copies ----------------
def doomlike(y):
    return y.name == DOOM_KL or y.tags.get("doom")


def doom_static(g, p, y):
    p.flags["likes_land_discard"] = True


def doom_discard(g, q, y, who, cards):
    if who is q and doomlike(y) and any(c.land for c in cards):
        each_opp_loses(g, q, 2)


def doom_combat(g, p, y):
    if doomlike(y):
        connive(g, p, y)


strip(DOOM_KL, "static")
H[DOOM_KL] = dict(static=doom_static, discard=doom_discard, combat_start=doom_combat)


def irma_combat(g, p, y):
    y.tags["doom"] = any(z.name == DOOM_KL for z in p.bf)
    if y.tags["doom"]:
        y.counters += 1
        connive(g, p, y)


H["Irma, Part-Time Mutant"] = dict(combat_start=irma_combat, discard=doom_discard)


def taskmaster_upkeep(g, p, y):
    y.tags["doom"] = any(z.name == DOOM_KL for q in g.alive() for z in q.bf) or any(c.name == DOOM_KL for c in p.gy)


H["Taskmaster, Mercenary Mimic"] = dict(upkeep=taskmaster_upkeep, discard=doom_discard, combat_start=doom_combat)


# ---------------- discard payoffs ----------------
def tiny_etb(g, p, y):
    for o in p.opponents():
        g.discard(o, g.choose_discard(o, 1))


def tiny_discard(g, q, y, who, cards):
    each_opp_loses(g, q, 1)


strip("Tinybones, Pocket Nuisance", "static")
H["Tinybones, Pocket Nuisance"] = dict(etb=tiny_etb, discard=tiny_discard)


def glint_discard(g, q, y, who, cards):
    if who is q:
        each_opp_loses(g, q, len(cards))


strip("Glint-Horn Buccaneer", "static", "act")
H["Glint-Horn Buccaneer"] = dict(discard=glint_discard)


def cbr_activate(g, p, y):
    lv = y.tags.get("level", 1)
    if lv >= 3 or g.phase != "main1" and lv >= 2:
        return False
    if not p.can_pay({"R": 1, "gen": 1, "X": False}):
        return False
    p.pay({"R": 1, "gen": 1, "X": False})
    y.tags["level"] = lv + 1
    g.log(f"{p} Cool but Rude -> level {lv + 1}")
    if lv + 1 == 3:
        g.effect(p, TUTOR)
        if p.hand:
            g.discard(p, [g.rng.choice(p.hand)])
    return True


def cbr_combat(g, p, y):  # level 1: whenever you attack, loot (approximation: at combat if anything can attack)
    if any(not z.sick and not z.tapped for z in p.creatures()) and p.hand:
        d = g.choose_discard(p, 1)
        g.discard(p, d)
        g.draw(p)


def cbr_discard(g, q, y, who, cards):
    if who is q and y.tags.get("level", 1) >= 2:
        each_opp_loses(g, q, 2 * len(cards))


strip("Cool but Rude", "static")
H["Cool but Rude"] = dict(activate=cbr_activate, combat_start=cbr_combat, discard=cbr_discard)


def monument_discard(g, q, y, who, cards):
    if who is not q:
        return
    key = (g.round, id(g.active))
    used = y.tags.get("modes") if y.tags.get("modes_key") == key else set()
    y.tags["modes_key"], y.tags["modes"] = key, used
    for _ in cards:
        low = min((o.life for o in q.opponents()), default=99)
        order = ["drain", "draw", "treasure"] if low <= 12 else ["draw", "drain", "treasure"]
        m = next((m for m in order if m not in used), None)
        if not m:
            return
        used.add(m)
        if m == "drain":
            each_opp_loses(g, q, 3)
        elif m == "draw":
            g.draw(q)
        else:
            g.enter(q, engine._treasure(), token=True)


strip("Monument to Endurance", "static")
H["Monument to Endurance"] = dict(discard=monument_discard)


def miser_effect(g, q, cards):
    for c in cards:
        if "Creature" in c.types:
            g.token(q, "Zombie", 2, 2)
        elif c.land:
            if g.active is q:
                q.mana_bonus += 2
        else:
            g.draw(q)


def waste_not(g, q, y, who, cards):
    if who is not q:
        miser_effect(g, q, cards)


def bone_miser(g, q, y, who, cards):
    if who is q:
        miser_effect(g, q, cards)


strip("Waste Not", "static")
strip("Bone Miser", "static")
H["Waste Not"] = dict(discard=waste_not)
H["Bone Miser"] = dict(discard=bone_miser)


def ifnir_discard(g, q, y, who, cards):
    if who is q:
        for o in q.opponents():
            for z in o.creatures():
                z.counters -= len(cards)
        g.check()


H["Archfiend of Ifnir"] = dict(discard=ifnir_discard)


def goblin_discard(g, q, y, who, cards):
    if who is not q:
        return
    for c in cards:
        if c.land:
            g.enter(q, engine._treasure(), token=True, tapped=True)
        else:
            y.counters += 1


strip("Green Goblin, Nemesis", "static")
H["Green Goblin, Nemesis"] = dict(discard=goblin_discard)


def crawler_size(g, p, y):
    y.power = y.tough = len(p.hand)


def crawler_draw(g, p, y, n):
    crawler_size(g, p, y)
    each_opp_loses(g, p, n)


def crawler_discard(g, q, y, who, cards):
    if who is q:
        crawler_size(g, q, y)


strip("Psychosis Crawler", "static")
H["Psychosis Crawler"] = dict(static=crawler_size, draw=crawler_draw, discard=crawler_discard, upkeep=crawler_size)


def laser_attack(g, p, y):
    n = p.discarded_turn
    t = y.tags.get("atk_target")
    if not n or t is None:
        return
    made = []
    for _ in range(min(n, 12)):
        tok = g.enter(p, y.card, token=True)
        tok.tapped, tok.sick = True, False
        g.join_attack(tok, t)
        made.append(tok)
    g.log(f"{p} Living Laser: {len(made)} copies attack")

    def gone():
        for tok in made:
            g.leave(tok, "exile")
    g.delayed.append(gone)


H["Living Laser"] = dict(attack=laser_attack)


def seismic_activate(g, p, y):
    used = False
    while True:
        lands = [c for c in p.hand if c.land]
        if not lands or (len(p.lands()) < 4 and len(lands) < 2):
            return used
        kill = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= 2 and g.threat(z) >= 5
                and not z.indestructible and "hexproof" not in z.kw]
        g.discard(p, [lands[0]])
        if kill:
            t = max(kill, key=g.threat)
            t.dmg += 2
            g.log(f"{p} Seismic Assault kills {t}")
        else:
            o = min(p.opponents(), key=lambda o: o.life, default=None)
            if o is None:
                return True
            g.lose_life(o, 2)
        g.check()
        used = True
        if g.winner or p.lost:
            return True


strip("Seismic Assault", "static")
H["Seismic Assault"] = dict(activate=seismic_activate)


def leng_static(g, p, y):
    p.flags["no_max_hand"] = True


H["Library of Leng"] = dict(static=leng_static)


def tectonic_activate(g, p, y):
    used = False
    for _ in range(10):  # Dec 5 2026: capped; with Library of Leng the land comes straight back and this looped forever
        lands = [c for c in p.hand if c.land]
        keep = 0 if len(p.lands()) >= 5 else 1
        if len(lands) <= keep or not p.can_pay({"R": 1, "gen": 0, "X": False}) or g.phase != "main2":
            return used
        if not p.pay({"R": 1, "gen": 0, "X": False}):
            return used
        g.discard(p, [lands[0]])
        g.draw(p)
        used = True
    return used


H["Tectonic Reformation"] = dict(activate=tectonic_activate)


# ---------------- draw engines ----------------
def flag_piece(flag):
    def static(g, p, y):
        p.flags[flag] = p.flags.get(flag, 0) + 1

    def leaves(g, p, y, to):
        p.flags[flag] = p.flags.get(flag, 1) - 1
        if p.flags[flag] <= 0:
            p.flags.pop(flag, None)
    return static, leaves


s_, l_ = flag_piece("notion_thief")
strip("Notion Thief", "static")
H["Notion Thief"] = dict(static=s_, leaves=l_)
s_, l_ = flag_piece("ageless")
strip("Teferi's Ageless Insight", "static")
H["Teferi's Ageless Insight"] = dict(static=s_, leaves=l_)


def howling_each_upkeep(g, q, y):
    if not y.tapped and g.active is not None:
        g.draw(g.active)


H["Howling Mine"] = dict(each_upkeep=howling_each_upkeep)


def jace_wm_static(g, p, y):
    p.flags["labman"] = p.flags.get("labman", 0) + 1
    y.tags["threat"] = 4


def jace_wm_leaves(g, p, y, to):
    p.flags["labman"] = p.flags.get("labman", 1) - 1
    if p.flags["labman"] <= 0:
        p.flags.pop("labman", None)


def jace_wm_pw(g, p, y):
    if y.loyalty >= 9 or (y.loyalty >= 8 and len(p.library) <= 7):
        y.loyalty -= 8
        g.draw(p, 7)
        if not p.library:
            g.win(p, "Jace, Wielder of Mysteries")
        return
    y.loyalty += 1
    for _ in range(2):  # mill yourself: the library is the win condition
        if p.library:
            p.gy.append(p.library.pop())
    g.draw(p)


strip("Jace, Wielder of Mysteries", "static", "pw")
H["Jace, Wielder of Mysteries"] = dict(static=jace_wm_static, leaves=jace_wm_leaves, pw=jace_wm_pw)


# ---------------- wheels ----------------
def payoff_damage(g, p, hand_n):
    """Rough damage to each opponent if p discards hand_n cards and draws 7 (for the AI only)."""
    names = [y.name for y in p.bf]
    dooms = sum(1 for y in p.bf if doomlike(y))
    lands = any(c.land for c in p.hand)
    others = sum(1 for o in g.alive() if o.hand)
    d = dooms * 2 * lands + names.count("Tinybones, Pocket Nuisance") * others
    d += names.count("Glint-Horn Buccaneer") * hand_n
    d += 2 * hand_n * sum(1 for y in p.bf if y.name == "Cool but Rude" and y.tags.get("level", 1) >= 2)
    d += 3 * names.count("Monument to Endurance") * (hand_n > 0)
    d += 7 * names.count("Psychosis Crawler") * (1 + bool(p.flags.get("ageless")))
    laser = [y for y in p.bf if y.name == "Living Laser" and not y.sick and not y.tapped]
    if laser and g.phase == "main1":
        d += 2 * hand_n
    return d


def wheel_safe(g, p, n=7):
    return p.flags.get("labman") or len(p.library) > n * (1 + bool(p.flags.get("ageless"))) + 2


def wheel_want(g, p, c):
    if not wheel_safe(g, p):
        return 40 if p.flags.get("labman") else -1
    hand_n = len(p.hand) - 1
    d = payoff_damage(g, p, hand_n)
    if any(o.life <= d for o in p.opponents()):
        return 20
    if hand_n >= 4 and d < 6:
        return -1
    return 3 + d * 0.6 + (4 if hand_n <= 1 else 0)


def _wheel(g, p, draw_fn):
    order = [p] + [o for o in g.players if o is not p and not o.lost]
    counts = {}
    for q in order:
        counts[q] = len(q.hand)
        g.discard(q, list(q.hand))
        if g.winner:
            return
    for q in order:
        if not q.lost:
            g.draw(q, draw_fn(counts, q))
        if g.winner:
            return
    g.check()


def wheel_of_fortune(g, p, c, x):
    _wheel(g, p, lambda counts, q: 7)


def windfall(g, p, c, x):
    _wheel(g, p, lambda counts, q: max(counts.values()))


def dark_deal(g, p, c, x):
    _wheel(g, p, lambda counts, q: max(0, counts[q] - 1))


def burning_inquiry(g, p, c, x):
    for q in [p] + p.opponents():
        g.draw(q, 3)
        g.discard(q, g.rng.sample(q.hand, min(3, len(q.hand))))


def looting(n_draw, n_disc, untap=0):
    def cast(g, p, c, x):
        g.draw(p, n_draw)
        g.discard(p, g.choose_discard(p, n_disc))
        for y in [y for y in p.lands() if y.tapped][:untap]:
            y.tapped = False
    return cast


for n, fn in (("Wheel of Fortune", wheel_of_fortune), ("Reforge the Soul", wheel_of_fortune),
              ("Windfall", windfall), ("Whispering Madness", windfall), ("Dark Deal", dark_deal)):
    strip(n, "cast")
    H[n] = dict(cast=fn, want=wheel_want)
H["Burning Inquiry"] = dict(cast=burning_inquiry, want=lambda g, p, c: 4 + payoff_damage(g, p, 3) * 0.6 if wheel_safe(g, p, 3) else -1)
strip("Faithless Looting", "cast")
strip("Frantic Search", "cast")
H["Faithless Looting"] = dict(cast=looting(2, 2))
H["Frantic Search"] = dict(cast=looting(2, 2, untap=3))


def archivist_activate(g, p, y):
    if y.sick or y.tapped or not p.can_pay({"U": 1, "gen": 0, "X": False}):
        return False
    if wheel_want(g, p, y.card) < 6:
        return False
    p.pay({"U": 1, "gen": 0, "X": False})
    y.tapped = True
    windfall(g, p, None, 0)
    return True


H["Jace's Archivist"] = dict(activate=archivist_activate)


# ---------------- rituals ----------------
def ritual(n, threshold=None):
    def cast(g, p, c, x):
        p.mana_bonus += threshold if threshold and len(p.gy) >= 7 else n
    return cast


def ritual_want(g, p, c):
    """Cast a ritual only when it lets something else in hand be cast this turn."""
    have = p.mana_available() - c.cmc + (5 if c.name == "Cabal Ritual" and len(p.gy) >= 7 else 3)
    for k in p.hand:
        if k is c or k.land or k.name in RITUALS:
            continue
        if not p.can_pay(p.total_cost(k)) and k.cmc <= have and g.want(p, k) > 2:
            return 12
    return -1


RITUALS = ("Dark Ritual", "Cabal Ritual", "Mana Geyser", "Seething Song", "Rite of Flame")
H["Dark Ritual"] = dict(cast=ritual(3), want=ritual_want)
H["Cabal Ritual"] = dict(cast=ritual(3, 5), want=ritual_want)


def geyser(g, p, c, x):
    p.mana_bonus += sum(1 for o in p.opponents() for y in o.lands() if y.tapped)


def geyser_want(g, p, c):
    gain = sum(1 for o in p.opponents() for y in o.lands() if y.tapped) - c.cmc
    if gain < 3:
        return -1
    return ritual_want(g, p, c)


H["Mana Geyser"] = dict(cast=geyser, want=geyser_want)


# ================= Latveria Does Not Negotiate (Doctor Doom, Unrivaled) =================
EMPTIERS = ("Demonic Consultation", "Tainted Pact", "Leveler", "Doomsday")


def doom_ready(g, p):
    """A Doom, Unrivaled that can tap this turn."""
    return any(y.name == DOOM_UN and not y.tapped and can_tap(p, y) for y in p.bf)


def can_tap(p, y):
    return not y.sick or "haste" in y.kw or (y.is_commander and p.flags.get("haste_cmdr"))


def doomun_activate(g, p, y):
    if y.tapped or not can_tap(p, y):
        return False
    if p.library and g.phase != "main2":
        return False  # hold Doom up in case the library gets emptied this turn
    if p.library and any(c.name in EMPTIERS and g.want(p, c) > 0 for c in p.hand) and g.phase != "main2":
        return False
    if p.library and p.life <= 5:
        return False
    y.tapped = True
    g.log(f"{p} taps Doom, Unrivaled ({len(p.library)} cards left)")
    if p.library:
        p.hand.append(p.library.pop())
    g.lose_life(p, 1)
    if not p.library:
        g.win(p, "Doctor Doom, Unrivaled")
        return True
    g.check()
    return True


def doomun_static(g, p, y):
    p.flags["tutor_pick"] = doomun_tutor
    y.tags["gear_pref"] = 2  # Boots/Greaves/Helm/Cloak belong on Doom (equipped by gear.py)


def doomun_tutor(g, p):
    lib = {c.name: c for c in p.library}
    if doom_ready(g, p) or any(c.name == DOOM_UN for c in p.cmd_zone if p.can_pay(p.total_cost(c))):
        for n in ("Demonic Consultation", "Tainted Pact", "Leveler"):
            if n in lib:
                return lib[n]
    for n in ("Swiftfoot Boots", "Lightning Greaves", "Champion's Helm", "Whispersilk Cloak"):
        if n in lib and not any(y.name == n for y in p.bf):
            return lib[n]
    return None


strip(DOOM_UN, "act")
H[DOOM_UN] = dict(activate=doomun_activate, static=doomun_static)


def emptier_want(g, p, c):
    c.imp = 9  # worth a counterspell
    return 50 if doom_ready(g, p) and p.mana_available() >= c.cmc else -1


def answer_doom(g, p):
    """Opponents holding instant removal kill Doom in response to the combo."""
    return any(g.instant_answer(y) for y in [y for y in p.bf if y.name == DOOM_UN])


def exile_library(g, p, keep=0):
    n = len(p.library) - keep
    if n > 0:
        p.exile += p.library[:n]
        del p.library[:n]
    g.log(f"{p} exiles their library ({len(p.library)} left)")


def consultation(g, p, c, x):
    answer_doom(g, p)
    exile_library(g, p)  # name a card that isn't in the deck


H["Demonic Consultation"] = dict(cast=consultation, want=emptier_want)
H["Tainted Pact"] = dict(cast=consultation, want=emptier_want)  # all-unique-name deck: decline every card


def doomsday(g, p, c, x):
    g.rng.shuffle(p.library)
    exile_library(g, p, keep=5)
    g.lose_life(p, (p.life + 1) // 2)


H["Doomsday"] = dict(cast=doomsday, want=lambda g, p, c: 45 if doom_ready(g, p) and p.life >= 12 and any(
    k.name in ("Night's Whisper", "Sign in Blood", "Read the Bones", "Syphon Mind", "Risky Research") for k in p.hand) else -1)


def leveler_etb(g, p, y):
    answer_doom(g, p)
    exile_library(g, p)


H["Leveler"] = dict(etb=leveler_etb, want=emptier_want)


def inverter_etb(g, p, y):
    exile_library(g, p)
    p.library = list(p.gy)
    p.gy.clear()
    g.rng.shuffle(p.library)


H["Inverter of Truth"] = dict(etb=inverter_etb, want=lambda g, p, c: (50 if doom_ready(g, p) and len(p.gy) <= 1
                                                                      else 4 if len(p.gy) >= 12 else -1))


def bargain(g, p, c, x):
    exile_library(g, p, keep=max(0, len(p.library) - 13))
    g.effect(p, TUTOR)


strip("Demonic Bargain", "cast")
H["Demonic Bargain"] = dict(cast=bargain)


def buried_alive(g, p, c, x):
    cr = sorted((k for k in p.library if "Creature" in k.types), key=lambda k: (k.name != "Leveler", -k.cmc))[:3]
    for k in cr:
        p.library.remove(k)
        p.gy.append(k)
    g.rng.shuffle(p.library)


H["Buried Alive"] = dict(cast=buried_alive)


def reanimate_pick(g, p):
    cr = [c for c in p.gy if "Creature" in c.types]
    if not cr:
        return None
    if doom_ready(g, p) and any(c.name == "Leveler" for c in cr):
        return next(c for c in cr if c.name == "Leveler")
    safe = [c for c in cr if c.name not in ("Leveler",) and not (c.name == "Inverter of Truth" and len(p.gy) > 1)]
    return max(safe, key=lambda c: c.cmc) if safe else None


def reanimator(life_cost=False):
    def cast(g, p, c, x):
        t = reanimate_pick(g, p)
        if t:
            p.gy.remove(t)
            if life_cost:
                g.lose_life(p, t.cmc)
            g.enter(p, t)
        return None if not c.permanent else False

    def want(g, p, c):
        t = reanimate_pick(g, p)
        if not t:
            return -1
        return 48 if t.name == "Leveler" else 4 + t.cmc * 0.5
    return dict(cast=cast, want=want)


for n in ("Reanimate", "Animate Dead", "Persist", "Zombify", "Victimize", "Dread Return", "Necromancy"):
    strip(n, "cast")
    H[n] = reanimator(life_cost=(n == "Reanimate"))


# Swiftfoot Boots, Lightning Greaves, Champion's Helm and Whispersilk Cloak used to be faked here (free,
# always on the commander, in every deck that ran them). Dec 5 2026: real equip costs and attaching in gear.py.


# ---------------- Doom's Big Wheels, Dec 8 2026 rebuild: cards the sim used to read as blanks ----------------
def bmc_main(g, p, y):
    """Black Market Connections at the first main phase: Treasure (1 life), card (2 life), 3/2 (3 life)."""
    if g.phase != "main1" or y.tags.get("bmc") == (g.round, id(g.active)):
        return
    y.tags["bmc"] = (g.round, id(g.active))
    if p.life > 6:
        g.enter(p, engine._treasure(), token=True)
        g.lose_life(p, 1)
    if p.life > 8:
        g.draw(p)
        g.lose_life(p, 2)
    if p.life > 20:
        g.token(p, "Mercenary", 3, 2)
        g.lose_life(p, 3)


strip("Black Market Connections", "static")
H["Black Market Connections"] = dict(activate_first=bmc_main)


def orc_army(g, p, n=1):
    a = next((z for z in p.bf if z.name == "Orc Army" and z.token), None)
    if a is None:
        a = g.token(p, "Orc Army", 0, 0)[0]
    a.counters += n


def bowmasters_ping(g, p, y, n=1):
    """n pings: kill an x/1 that matters, else the drawing player's face (lowest life breaks ties)."""
    for _ in range(n):
        if p.lost or g.winner:
            return
        small = [z for o in p.opponents() for z in o.creatures() if z.T - z.dmg <= 1 and g.threat(z) >= 4
                 and "hexproof" not in z.kw]
        if small:
            g.damage(max(small, key=g.threat), 1)
        else:
            o = min(p.opponents(), key=lambda o: o.life, default=None)
            if o:
                g.lose_life(o, 1, y)
        orc_army(g, p, 1)
    g.check()


strip("Orcish Bowmasters", "etb")
H["Orcish Bowmasters"] = dict(etb=lambda g, p, y: bowmasters_ping(g, p, y, 1))

_draw = engine.Game.draw


def _draw_bow(self, p, n=1, stolen=False):
    """Orcish Bowmasters: every draw an opponent makes except the first in their draw step."""
    before = p.drawn_turn
    first = self.in_draw_step and p is self.active and not p.flags.get("_step_drawn")
    _draw(self, p, n, stolen)
    k = p.drawn_turn - before - (1 if first else 0)
    if k <= 0 or self.winner:
        return
    for q in p.opponents():
        for y in [y for y in q.bf if y.name == "Orcish Bowmasters"]:
            bowmasters_ping(self, q, y, k)


engine.Game.draw = _draw_bow


def discard_outlet_worth(g, p):
    """Does discarding a land do something right now (Doom, Cool but Rude level 2, Monument, Waste Not...)?"""
    pay = {DOOM_KL, "Irma, Part-Time Mutant", "Taskmaster, Mercenary Mimic", "Monument to Endurance", "Waste Not",
           "Bone Miser", "Archfiend of Ifnir", "Glint-Horn Buccaneer", "Tinybones, Pocket Nuisance", "Green Goblin, Nemesis",
           "Psychosis Crawler"}
    return any(z.name in pay or z.tags.get("doom") or (z.name == "Cool but Rude" and z.tags.get("level", 1) >= 2)
               for z in p.bf)


def spare_lands(g, p):
    lands = [c for c in p.hand if c.land]
    keep = 0 if p.land_played else 1
    return lands[keep:]


def frog_activate(g, p, y):
    if g.phase != "main2" or not discard_outlet_worth(g, p):
        return False
    extra = spare_lands(g, p)
    if not extra:
        return False
    for c in extra:
        if c in p.hand:
            g.discard(p, [c])
            if y in p.bf:
                y.counters += 1
        if p.lost or g.winner:
            break
    return True


H["Psychic Frog"] = dict(activate=frog_activate)


def trade_routes_activate(g, p, y):
    """{1}, discard a land: draw. {1}: return a land you control to hand (only with lands to spare)."""
    if g.phase != "main2":
        return False
    used = False
    for _ in range(6):
        if p.lost or g.winner:
            break
        spare = p.mana_available() - g.reserve(p)
        extra = spare_lands(g, p)
        if extra and spare >= 1:
            p.pay({"gen": 1, "X": False})
            g.discard(p, [extra[0]])
            g.draw(p)
            used = True
            continue
        if spare >= 2 and len(p.lands()) >= 7 and discard_outlet_worth(g, p):
            t = [z for z in p.lands() if z.tapped and not z.card.effects]
            if not t:
                break
            p.pay({"gen": 1, "X": False})
            g.leave(t[0], "hand")
            used = True
            continue
        break
    return used


strip("Trade Routes", "act")
H["Trade Routes"] = dict(activate=trade_routes_activate)


def shred_transmute(g, p):
    """Shred Memory's transmute (mana value 2) fetches Cool but Rude."""
    k = next((c for c in p.hand if c.name == "Shred Memory"), None)
    if not k or any(z.name == "Cool but Rude" for z in p.bf) or any(c.name == "Cool but Rude" for c in p.hand):
        return
    t = next((c for c in p.library if c.name == "Cool but Rude"), None)
    cost = {"gen": 1, "X": False, "B": 2}
    if t and p.can_pay(cost) and p.mana_available() >= 5:
        p.pay(cost)
        p.hand.remove(k)
        p.gy.append(k)
        p.library.remove(t)
        p.hand.append(t)
        g.rng.shuffle(p.library)
        g.log(f"{p}: Shred Memory transmutes for Cool but Rude")


def shredder_spellcast(self, p, c):
    if p.spells_this_turn == 2 and p is self.active:
        for q in self.alive():
            for y in [y for y in q.bf if y.name == "Ledger Shredder"]:
                connive(self, q, y)


_spellcast_d = engine.Game.spellcast


def _spellcast_shredder(self, p, c):
    _spellcast_d(self, p, c)
    if not (p.lost or self.winner):
        shredder_spellcast(self, p, c)


engine.Game.spellcast = _spellcast_shredder

_main_d = engine.Game.main_phase


def _main_doom(self, p):
    if self.phase == "main1" and self.active is p and any(c.name == DOOM_KL for c in p.cmdrs):
        shred_transmute(self, p)
    return _main_d(self, p)


engine.Game.main_phase = _main_doom


def norman_static(g, p, y):
    y.kw.add("unblockable")


for _n in ("Norman Osborn // Green Goblin", "Norman Osborn"):
    H.setdefault(_n, {}).update(static=norman_static, hit=lambda g, p, y, o: connive(g, p, y))


def ten_rings_end(g, p, y):
    n = 10 - len(p.hand)
    if n > 0:
        g.draw(p, n)


H["The Ten Rings"] = dict(static=lambda g, p, y: p.flags.__setitem__("max_hand", 10), end=ten_rings_end,
                          leaves=lambda g, p, y, to: p.flags.pop("max_hand", None))


# Roaming Throne (the "Doom Variant" slot in Doom's Big Wheels), naming Human: Doom, Irma and Taskmaster's
# triggers happen one more time per Throne (land-discard drain, combat connive, Irma's counter).
def thrones(p, y):
    if "Human" not in y.card.subtypes and not doomlike(y):
        return 0
    return sum(1 for z in p.bf if z.name == "Roaming Throne" and z is not y)


def doubled(fn):
    def f(g, p, y, *a):
        for _ in range(1 + thrones(y.ctrl, y)):
            if y not in y.ctrl.bf or g.winner:
                return
            fn(g, p, y, *a)
    return f


for _n in (DOOM_KL, "Irma, Part-Time Mutant", "Taskmaster, Mercenary Mimic"):
    for _k in ("discard", "combat_start"):
        if _k in H.get(_n, {}):
            H[_n][_k] = doubled(H[_n][_k])
