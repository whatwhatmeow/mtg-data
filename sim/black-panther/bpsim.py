"""Black Panther (T'Challa, the Black Panther) solitaire simulator, Dec 12 2026.

Win = all three opponents (40 life) dead from combat/commander damage/Aladdin's Ring.
Opponents build blockers, remove things, wipe, hit artifacts and enchantments, counter
big spells and steal the monarch by bracket profile (sim/common.py PROFILES); they
don't race. Policy knobs (POLICY) let compare() test lines on the same shuffles.
Run:  PYTHONHASHSEED=0 python3 run_bp.py
"""
import random, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import MAX_TURN

ALIAS = {"Black Panther's Claws": "Hammer of Nazahn", "Skybreaker, Sword of Bashenga": "Sword of the Animist",
         "Vibranium Dynamo": "Thran Dynamo"}
CMDR = "T'Challa, the Black Panther"

# ---- lands: (units it taps for, enters tapped rule) ------------------------------------
# unit codes: G, W, A (G or W), C (colorless)
LANDS = {
    "Forest": ("G", "never"), "Plains": ("W", "never"), "Ancient Den": ("W", "never"),
    "Path of Ancestry": ("A", "always"), "Sunpetal Grove": ("A", "check"), "Fortified Village": ("A", "village"),
    "Sungrass Prairie": ("A", "never"), "Evolving Wilds": ("", "wilds"), "Canopy Vista": ("A", "vista"),
    "Razorverge Thicket": ("A", "fast"), "Throne of the High City": ("C", "never"), "Rogue's Passage": ("C", "never"),
    "Bountiful Promenade": ("A", "never"), "Command Tower": ("A", "never"), "Scattered Groves": ("A", "always"),
    "The Great Mound": ("C", "never"),
}
BASIC = {"Forest", "Plains"}

# ---- nonland cards -----------------------------------------------------------------------
# cost = (generic, G, W). kind: creature/artifact/equip/vehicle/rock/spell/ench/aura
def C(cost, kind, mv, p=0, t=0, kw="", art=False, legend=False, **x):
    d = dict(cost=cost, kind=kind, mv=mv, p=p, t=t, kw=set(kw.split()) if kw else set(), art=art, legend=legend)
    d.update(x)
    return d

CARDS = {
    CMDR: C((1, 1, 1), "creature", 3, 2, 2, legend=True),
    "Black Panther, Wakandan King": C((0, 1, 1), "creature", 2, 2, 2, "first", legend=True),
    "Black Panther, Most Dangerous": C((2, 0, 1), "creature", 3, 3, 3, legend=True),
    "Okoye, Mighty and Adored": C((2, 1, 1), "creature", 4, 3, 3, legend=True),
    "Okoye, Dora Milaje Leader": C((3, 0, 1), "creature", 4, 3, 2, legend=True),
    "Zuri, Warrior of Wakanda": C((1, 1, 0), "creature", 2, 2, 2, "trample", legend=True),
    "W'Kabi, Shield of the Nation": C((1, 1, 0), "creature", 2, 2, 3, "vigilance", legend=True),
    "Nakia, Wakandan Operative": C((2, 1, 0), "creature", 3, 3, 3, "reach", legend=True),
    "Shuri, the Black Panther": C((0, 1, 1), "creature", 2, 2, 3, "lifelink", legend=True),
    "T'Chaka, Venerable King": C((0, 1, 1), "creature", 2, 2, 2, legend=True),
    "Storm, Queen of Wakanda": C((3, 1, 1), "creature", 5, 4, 5, "flying", legend=True),
    "Bast, Panther Goddess": C((2, 1, 1), "creature", 4, 4, 4, "reach trample indestructible", legend=True),
    "Palace Jailer": C((2, 0, 2), "creature", 4, 2, 2),
    "Queen Mother Ramonda": C((3, 0, 2), "creature", 5, 3, 5, legend=True),
    "Puresteel Paladin": C((0, 0, 2), "creature", 2, 2, 2),
    "Solemn Simulacrum": C((4, 0, 0), "creature", 4, 2, 2, art=True),
    "Wakandan Drone Flock": C((3, 0, 1), "creature", 4, 3, 3, "flying", art=True),
    "Big Mother Mouser": C((4, 0, 0), "creature", 4, 0, 0, art=True),
    "Metalwork Colossus": C((11, 0, 0), "creature", 11, 10, 10, art=True),
    "Panther Robot": C((10, 0, 0), "creature", 10, 8, 8, "reach trample", art=True),
    "Meteor Golem": C((7, 0, 0), "creature", 7, 3, 3, art=True),
    "Steel Seraph": C((6, 0, 0), "creature", 6, 5, 4, "flying", art=True),
    # equipment: bonus p/t, equip cost
    "Adaptive Omnitool": C((2, 0, 0), "equip", 2, art=True, eq=1, ep=0, et=0),
    "Swiftfoot Boots": C((2, 0, 0), "equip", 2, art=True, eq=1, ep=0, et=0, ekw="hexproof haste"),
    "Nettlecyst": C((3, 0, 0), "equip", 3, art=True, eq=2, ep=0, et=0),
    "Helm of the Host": C((4, 0, 0), "equip", 4, art=True, eq=5, ep=0, et=0, legend=True),
    "Panther Habit": C((4, 0, 0), "equip", 4, art=True, eq=2, ep=0, et=0),
    "Sword of the Animist": C((2, 0, 0), "equip", 2, art=True, eq=2, ep=1, et=1, legend=True),
    "Hammer of Nazahn": C((4, 0, 0), "equip", 4, art=True, eq=4, ep=2, et=0, ekw="indestructible", legend=True),
    "Vibranium Strike Gauntlets": C((4, 0, 0), "equip", 4, art=True, eq=3, ep=3, et=0, ekw="trample"),
    "Captain America's Shield": C((2, 0, 0), "equip", 2, art=True, eq=2, ep=0, et=8, ekw="vigilance", legend=True),
    "Whispersilk Cloak": C((3, 0, 0), "equip", 3, art=True, eq=2, ep=0, et=0, ekw="unblockable shroud"),
    "The Spear of Bashenga": C((4, 0, 1), "equip", 5, art=True, eq=2, ep=2, et=2, ekw="vigilance", legend=True),
    "Super-Soldier Serum": C((1, 0, 1), "aura", 2),
    # vehicles
    "N'Yami-Class Mother Ship": C((6, 0, 0), "vehicle", 6, 5, 7, "flying vigilance haste", art=True, crew=3),
    "Royal Talon Fighter Jet": C((0, 0, 2), "vehicle", 2, 1, 1, "flying", art=True, crew=2),  # X added at cast
    "Vibranium Mining Mech": C((4, 0, 0), "vehicle", 4, 6, 6, "trample", art=True, crew=2),
    # rocks / other artifacts
    "Sol Ring": C((1, 0, 0), "rock", 1, art=True, make="CC"),
    "Arcane Signet": C((2, 0, 0), "rock", 2, art=True, make="A"),
    "Selesnya Signet": C((2, 0, 0), "rock", 2, art=True, make="A"),
    "Mind Stone": C((2, 0, 0), "rock", 2, art=True, make="C"),
    "Thran Dynamo": C((4, 0, 0), "rock", 4, art=True, make="CCC"),
    "Wayfarer's Bauble": C((1, 0, 0), "rock", 1, art=True, make=""),
    "Kimoyo Beads": C((4, 0, 0), "rock", 4, art=True, make=""),
    "Shuri's Fabricator": C((4, 0, 0), "rock", 4, art=True, make=""),
    "Heart-Shaped Herb": C((4, 0, 0), "rock", 4, art=True, make=""),
    "King Solomon's Frogs": C((3, 0, 1), "rock", 4, art=True, make="", legend=True),
    "Aladdin's Ring": C((8, 0, 0), "rock", 8, art=True, make=""),
    # spells / enchantments
    "Swords to Plowshares": C((0, 0, 1), "spell", 1), "Path to Exile": C((0, 0, 1), "spell", 1),
    "Beast Within": C((2, 1, 0), "spell", 3), "Generous Gift": C((2, 0, 1), "spell", 3),
    "Heroic Intervention": C((1, 1, 0), "spell", 2), "Take Up the Shield": C((1, 0, 1), "spell", 2),
    "Fight for the Throne": C((1, 1, 0), "spell", 2), "Harmonize": C((2, 2, 0), "spell", 4),
    "Nature's Lore": C((1, 1, 0), "spell", 2), "Wakanda Forever!": C((4, 2, 0), "spell", 6),
    "Overwhelming Stampede": C((3, 2, 0), "spell", 5), "Martial Coup": C((0, 0, 2), "spell", 2),
    "Don't Move": C((3, 0, 2), "spell", 5), "Divine Visitation": C((3, 0, 2), "ench", 5),
    "Court of Bounty": C((2, 2, 0), "ench", 4),
    # candidates for later tests
    "Skullclamp": C((1, 0, 0), "equip", 1, art=True, eq=1, ep=1, et=-1),
    "Inspiring Statuary": C((3, 0, 0), "rock", 3, art=True, make=""),
    "Bronze Guardian": C((4, 0, 1), "creature", 5, 0, 5, "double", art=True),
    "Jhoira's Familiar": C((4, 0, 0), "creature", 4, 2, 2, "flying", art=True),
    "Helitrooper": C((1, 0, 1), "creature", 2, 1, 2, "flying"),
    "Elena, Turk Recruit": C((2, 0, 1), "creature", 3, 1, 4, legend=True),
    "Baseball Bat": C((0, 1, 1), "equip", 2, art=True, eq=3, ep=1, et=1),
    "Explorer's Scope": C((1, 0, 0), "equip", 1, art=True, eq=1, ep=0, et=0),
    "SOLDIER Military Program": C((2, 0, 1), "ench", 3),
    "Unfinished Business": C((3, 0, 2), "spell", 5),
    "Vanquish the Horde": C((6, 0, 2), "spell", 8),
    "Rogue's Gloves": C((2, 0, 0), "equip", 2, art=True, eq=2, ep=0, et=0),
    "Cultivate": C((2, 1, 0), "spell", 3),
    "BLANK": C((99, 0, 0), "spell", 99),
}
MONARCH_CARDS = {"Okoye, Mighty and Adored", "Palace Jailer", "Queen Mother Ramonda", "Court of Bounty",
                 "The Spear of Bashenga"}
PROTECT = {"Heroic Intervention", "Take Up the Shield"}
REMOVAL = {"Swords to Plowshares", "Path to Exile", "Beast Within", "Generous Gift"}

POLICY = dict(
    cmd="asap",          # asap | protected (wait for Boots/Cloak/Heroic backup) | t4 (not before turn 4)
    art_first=True,      # with T'Challa/Zuri out, prefer 4+ MV artifacts over same-cost non-artifacts
    monarch_target=True, # attack the monarch holder first to take the crown back
    attack="smart",      # smart (no bad attacks) | all (swing with everything not crewing)
    hold_heroic=True,    # keep {1}{G} up when Heroic Intervention is in hand and the board is worth it
    stampede="lethal",   # lethal (only when it kills someone) | early (as soon as 3+ attackers)
    coup_wipe=True,      # allowed to cast Martial Coup for X>=5 (wipes our non-token creatures too)
    equip_on="cmdr",     # cmdr (stack gear on T'Challa) | best (evasive/biggest body)
    dont_move=False,     # cast Don't Move at all
    mull="normal",       # normal | strict (need 3-4 lands + a 2-3 drop)
    ring_first=False,    # cast Aladdin's Ring over creatures when 8 is available
)


class P:  # a permanent
    __slots__ = ("name", "kind", "p", "t", "kw", "art", "ctr", "token", "sick", "eq", "attached", "tapped",
                 "cmdr", "mv", "temp_p", "temp_t", "temp_kw", "x", "crewed", "indctr", "beads")

    def __init__(s, name, kind, p=0, t=0, kw=(), art=False, token=False, mv=0):
        s.name, s.kind, s.p, s.t, s.kw, s.art, s.token, s.mv = name, kind, p, t, set(kw), art, token, mv
        s.ctr, s.sick, s.eq, s.attached, s.tapped, s.cmdr = 0, True, [], None, False, name == CMDR
        s.temp_p = s.temp_t = 0; s.temp_kw = set(); s.x = 0; s.crewed = False; s.indctr = False; s.beads = 0


class Game:
    def __init__(s, deck, prof, rng, pol, log=False):
        s.rng, s.prof, s.pol, s.dolog = rng, prof, pol, log
        s.lib = [ALIAS.get(c, c) for c in deck if ALIAS.get(c, c) != CMDR]
        rng.shuffle(s.lib)
        s.hand, s.gy, s.bf, s.lands = [], [], [], []   # lands: dict(name, units, tapped, ctr)
        s.opp = [40, 40, 40]; s.cdmg = [0, 0, 0]
        s.blk = [[], [], []]   # opponent creatures: [p, t, flying]
        s.monarch = None        # None, 'me', or opponent index
        s.tax = 0; s.cmdr_zone = True; s.turn = 0; s.life = 40
        s.land_ctr = 0          # Survey the Realm counters (all on one land)
        s.reserve_ok = True; s.pool = {}
        s.stats = dict(monarch_draws=0, cmdr_casts=0, cmdr_died=0, vib=0)
        s.vis = False  # Divine Visitation out

    def log(s, m):
        if s.dolog: print(f"T{s.turn}: {m}")

    # ---------------- setup / mulligan ----------------
    def mulligan(s):
        rng = s.rng
        for n in range(4):
            if n:
                s.lib += s.hand; s.hand = []; rng.shuffle(s.lib)
            s.hand = [s.lib.pop() for _ in range(7)]
            lands = sum(c in LANDS for c in s.hand)
            ramp = sum(c in ("Sol Ring", "Arcane Signet", "Selesnya Signet", "Mind Stone", "Nature's Lore",
                             "Wayfarer's Bauble") for c in s.hand)
            cheap = sum(c in CARDS and CARDS[c]["mv"] <= 3 and c not in LANDS for c in s.hand)
            if s.pol["mull"] == "strict":
                ok = 3 <= lands <= 4 and cheap >= 1 or (lands == 2 and ramp >= 1 and cheap >= 2)
            else:
                ok = 3 <= lands <= 5 or (lands == 2 and ramp >= 1)
            if ok or n == 3:
                bottom = max(0, n - 1)  # first mulligan free
                for _ in range(bottom):
                    # bottom the most expensive spell (or an extra land if 5+)
                    l = [c for c in s.hand if c in LANDS]
                    if len(l) > 4:
                        c = l[0]
                    else:
                        c = max((c for c in s.hand if c not in LANDS), key=lambda c: CARDS[c]["mv"], default=s.hand[0])
                    s.hand.remove(c); s.lib.insert(0, c)
                return

    def draw(s, n=1):
        for _ in range(n):
            if s.lib:
                s.hand.append(s.lib.pop())

    # ---------------- helpers ----------------
    def creatures(s, include_vehicles=True):
        return [p for p in s.bf if p.kind == "creature" or (include_vehicles and p.kind == "vehicle" and p.crewed)]

    def arts(s):
        return sum(1 for p in s.bf if p.art) + sum(1 for l in s.lands if l["name"] == "Ancient Den")

    def ench_count(s):
        return sum(1 for p in s.bf if p.kind in ("ench", "aura"))

    def cmdr(s):
        return next((p for p in s.bf if p.cmdr), None)

    def has(s, name):
        return any(p.name == name for p in s.bf)

    def power(s, c):
        p = c.p + c.ctr + c.temp_p
        t = c.t + c.ctr + c.temp_t
        for e in c.eq:
            d = CARDS.get(e.name, {})
            p += d.get("ep", 0); t += d.get("et", 0)
            if e.name == "Adaptive Omnitool": p += s.arts(); t += s.arts()
            if e.name == "Nettlecyst": p += s.arts() + s.ench_count(); t += s.arts() + s.ench_count()
        if any(a.name == "Super-Soldier Serum" and a.attached is c for a in s.bf):
            p += 2; t += 2
        if c.name == "Bronze Guardian": p += s.arts()
        return p, t

    def kw(s, c):
        k = set(c.kw) | c.temp_kw
        for e in c.eq:
            k |= CARDS.get(e.name, {}).get("ekw", set()) if isinstance(CARDS.get(e.name, {}).get("ekw"), set) else set(CARDS.get(e.name, {}).get("ekw", "").split())
        if c.indctr: k.add("indestructible")
        if any(a.name == "Super-Soldier Serum" and a.attached is c for a in s.bf): k |= {"first", "vigilance"}
        return k

    # ---------------- mana ----------------
    def refresh_pool(s):
        pool = dict(G=0, W=0, A=0, C=0, V=0, I=0)
        for l in s.lands:
            if not l["tapped"] and l["u"]:
                pool[l["u"]] += 1
        for p in s.bf:
            if p.kind == "rock" and not p.tapped and CARDS[p.name]["make"]:
                for u in CARDS[p.name]["make"]:
                    pool[u] += 1
            if p.name == "Vibranium" and not p.tapped:
                pool["V"] += 1
        pool["I"] = 0
        if s.has("Inspiring Statuary"):
            pool["I"] = sum(1 for p in s.bf if p.art and not p.tapped and p.name != "Vibranium"
                            and not (p.kind == "rock" and CARDS[p.name]["make"]) and p.kind != "creature")
        s.pool = pool

    def total(s, pool=None):
        return sum((pool or s.pool).values())

    def can_pay(s, cost, artifact=False, ability=False, pool=None, reserve=None):
        q = dict(pool or s.pool)
        if not s._pay(q, cost, artifact, ability):
            return False
        if reserve:
            return s._pay(dict(q), reserve, False, False)
        return True

    def _pay(s, q, cost, artifact, ability):
        g, G, W = cost
        for col, need in (("G", G), ("W", W)):
            a = min(q[col], need); q[col] -= a; need -= a
            if need:
                if q["A"] < need: return False
                q["A"] -= need
        imp = not artifact and not ability and s.has("Inspiring Statuary")
        order = (["V"] if (artifact or ability or imp) else []) + ["C", "G", "W", "A"] + (["I"] if imp else [])
        for u in order:
            a = min(q[u], g); q[u] -= a; g -= a
        return g == 0

    def pay(s, cost, artifact=False, ability=False):
        q = dict(s.pool)
        if not s._pay(q, cost, artifact, ability):
            return False
        s.pool = q
        return True

    def reserve_cost(s):
        """Mana to keep up on opponents' turns."""
        if s.pol["hold_heroic"] and "Heroic Intervention" in s.hand and len(s.creatures()) >= 3:
            return (1, 1, 0)
        return None

    # ---------------- land play ----------------
    def play_land(s):
        ls = [c for c in s.hand if c in LANDS]
        if not ls:
            return
        def rank(c):
            u, rule = LANDS[c]
            tapped = s.enters_tapped(c)
            return (tapped, c in BASIC and s.need_basic(), c == "The Great Mound")
        # prefer untapped; on turns where we can't use the mana anyway, play a tapped land
        ls.sort(key=rank)
        c = ls[0]
        if any(s.enters_tapped(x) for x in ls) and s.turn == 1:
            c = next(x for x in ls if s.enters_tapped(x))
        s.hand.remove(c)
        s.put_land(c, s.enters_tapped(c))

    def need_basic(s):
        return False

    def enters_tapped(s, c):
        u, rule = LANDS[c]
        n = len(s.lands)
        basics = sum(1 for l in s.lands if l["name"] in BASIC)
        if rule == "always": return True
        if rule == "check": return not any(l["name"] in BASIC or l["name"] in ("Canopy Vista", "Scattered Groves") for l in s.lands)
        if rule == "village": return not any(x in BASIC or x in ("Canopy Vista", "Scattered Groves") for x in s.hand if x != c)
        if rule == "vista": return basics < 2
        if rule == "fast": return n > 2
        return False

    def put_land(s, c, tapped):
        if c == "Evolving Wilds":
            s.gy.append(c); s.fetch_basic(True); return
        s.lands.append(dict(name=c, u=LANDS[c][0], tapped=tapped))
        if not tapped and LANDS[c][0]:
            s.pool[LANDS[c][0]] += 1

    def fetch_basic(s, tapped=True, to_hand=False):
        g = sum(1 for l in s.lands if l["u"] in ("G", "A"))
        w = sum(1 for l in s.lands if l["u"] in ("W", "A"))
        want = ["Forest", "Plains"] if g <= w else ["Plains", "Forest"]
        for b in want:
            if b in s.lib:
                s.lib.remove(b); s.rng.shuffle(s.lib)
                if to_hand: s.hand.append(b)
                else: s.lands.append(dict(name=b, u=LANDS[b][0], tapped=tapped))
                return True
        return False

    # ---------------- entering ----------------
    def make_token(s, name, p, t, kw=(), art=False, kind="creature"):
        if s.vis and kind == "creature":
            name, p, t, kw, art = "Angel", 4, 4, ("flying", "vigilance"), False
        tok = P(name, kind, p, t, kw, art, token=True)
        s.bf.append(tok)
        s.creature_enters(tok)
        return tok

    def vibranium(s, n=1):
        for _ in range(n):
            v = P("Vibranium", "vib", art=True, token=True); v.kw = {"indestructible"}; v.tapped = True
            s.bf.append(v); s.stats["vib"] += 1

    def creature_enters(s, c):
        if c.kind != "creature":
            return
        if s.has("Black Panther, Wakandan King"):
            s.land_ctr += 1

    def become_monarch(s):
        if s.monarch != "me":
            s.log("becomes the monarch")
        s.monarch = "me"

    def cast(s, name, x=0):
        d = CARDS[name]
        s.hand.remove(name) if name in s.hand else None
        mv = d["mv"] + (x if name in ("Royal Talon Fighter Jet", "Martial Coup") else 0)
        if d["art"] and mv >= 4:
            if s.cmdr(): s.cmdr().ctr += 2
            if s.has("Zuri, Warrior of Wakanda"):
                for c in s.creatures(False): c.ctr += 1
        if d["art"] or d.get("legend"):
            for e in s.bf:
                if e.name == "Elena, Turk Recruit": e.ctr += 1
        if mv >= 4 and s.rng.random() < s.prof["counter"] * 3:
            s.log(f"{name} countered"); s.gy.append(name); return
        s.resolve(name, x)

    def resolve(s, name, x=0, from_bf=False):
        d = CARDS[name]
        k = d["kind"]
        s.log(f"cast {name}" + (f" X={x}" if x else ""))
        if k == "creature":
            c = P(name, "creature", d["p"], d["t"], d["kw"], d["art"], mv=d["mv"])
            if name == CMDR: c.cmdr = True
            s.bf.append(c); s.creature_enters(c)
            s.etb(c)
        elif k in ("equip", "rock", "vehicle", "ench", "aura"):
            p = P(name, k, d["p"], d["t"], d["kw"], d["art"], mv=d["mv"]); s.bf.append(p)
            s.etb(p, x)
        else:
            s.spell(name, x)
            s.gy.append(name)

    def etb(s, c, x=0):
        n = c.name
        if n == CMDR:
            s.vibranium()
            if s.has("Nakia, Wakandan Operative"): s.become_monarch()
        elif n == "Okoye, Mighty and Adored" or n == "Palace Jailer" or n == "Queen Mother Ramonda":
            s.become_monarch()
            if n == "Palace Jailer": s.kill_blocker(best=True)
        elif n == "Okoye, Dora Milaje Leader":
            s.make_token("Soldier", 1, 1); s.make_token("Soldier", 1, 1)
        elif n == "T'Chaka, Venerable King":
            top = [s.lib.pop() for _ in range(min(3, len(s.lib)))]
            pick = next((c for c in top if c in LANDS), None) if len([l for l in s.lands]) < 6 else None
            pick = pick or next((c for c in top if CARDS.get(c, {}).get("art")), None) or next((c for c in top if c in LANDS), None)
            for y in top:
                if y == pick: s.hand.append(y)
                else: s.gy.append(y)
        elif n == "Solemn Simulacrum":
            s.fetch_basic(True)
        elif n == "Wakandan Drone Flock":
            s.scry(2)
        elif n == "Big Mother Mouser":
            c.ctr = 2
        elif n == "Meteor Golem":
            s.kill_blocker(best=True)
        elif n == "Shuri's Fabricator":
            s.vibranium(2)
        elif n == "King Solomon's Frogs":
            for i in range(3):
                big = [b for b in s.blk[i] if b[0] + b[1] >= 6]
                if big: s.blk[i].remove(max(big))
        elif n == "Court of Bounty":
            s.become_monarch()
        elif n == "The Spear of Bashenga":
            if s.monarch is None: s.become_monarch()
        elif n == "Divine Visitation":
            s.vis = True
        elif n == "Vibranium Mining Mech":
            s.vibranium()
        elif n == "Royal Talon Fighter Jet":
            c.ctr = x
            for _ in range(x): s.make_token("Soldier", 1, 1)
        elif n == "Elena, Turk Recruit":
            h = [x for x in s.gy if x in CARDS and (CARDS[x]["art"] or CARDS[x].get("legend"))]
            if h:
                b = max(h, key=lambda x: CARDS[x]["mv"]); s.gy.remove(b); s.hand.append(b)
        elif n == "Baseball Bat":
            t = s.best_holder()
            if t: s.attach(c, t)
        elif n == "Nettlecyst":
            g = s.make_token("Germ", 0, 0)
            s.attach(c, g)
        elif n == "Super-Soldier Serum":
            tgt = s.best_holder()
            c.attached = tgt
        if c.kind == "equip":
            if s.has("Puresteel Paladin"): s.draw()
            if n == "Vibranium Strike Gauntlets" or s.has("Hammer of Nazahn"):
                t = s.best_holder()
                if t: s.attach(c, t)

    def scry(s, n):
        top = [s.lib.pop() for _ in range(min(n, len(s.lib)))]
        need_land = len(s.lands) < 6
        keep = [c for c in top if (c in LANDS) == need_land or (c not in LANDS and CARDS[c]["mv"] <= len(s.lands) + 2)]
        for c in top:
            if c not in keep: s.lib.insert(0, c)
        s.lib += keep

    def spell(s, n, x=0):
        if n == "Harmonize": s.draw(3)
        elif n == "Nature's Lore":
            if "Forest" in s.lib:
                s.lib.remove("Forest"); s.lands.append(dict(name="Forest", u="G", tapped=False)); s.pool["G"] += 1
        elif n in ("Swords to Plowshares", "Path to Exile", "Beast Within", "Generous Gift"):
            s.kill_blocker(best=True)
        elif n == "Fight for the Throne":
            c = max(s.creatures(False), key=lambda c: s.power(c)[0], default=None)
            if c:
                c.ctr += 1
                i = s.focus()
                kill = [b for b in s.blk[i] if b[1] <= s.power(c)[0]]
                if kill:
                    b = max(kill); s.blk[i].remove(b)
                    if b[0] >= s.power(c)[1] and "indestructible" not in s.kw(c): s.die(c)
                    if s.cmdr(): s.become_monarch()
        elif n == "Wakanda Forever!":
            top = [s.lib.pop() for _ in range(min(6, len(s.lib)))]
            perms = [c for c in top if c in LANDS or CARDS[c]["kind"] != "spell"]
            best = max((c for c in perms if c not in LANDS), key=lambda c: CARDS[c]["mv"], default=None)
            if best:
                top.remove(best)
                before = len(s.bf)
                s.resolve(best, 0)
                for p in s.bf[before:before + 1]: p.indctr = True
            nxt = max((c for c in top if c not in LANDS), key=lambda c: CARDS[c]["mv"], default=None) or \
                  next((c for c in top if c in LANDS), None)
            if nxt: top.remove(nxt); s.hand.append(nxt)
            s.gy += top
        elif n == "Overwhelming Stampede":
            mx = max((s.power(c)[0] for c in s.creatures()), default=0)
            for c in s.creatures(): c.temp_p += mx; c.temp_t += mx; c.temp_kw.add("trample")
        elif n == "Martial Coup":
            if x >= 5:
                for c in list(s.creatures(False)):
                    if "indestructible" not in s.kw(c): s.die(c)
                for i in range(3): s.blk[i] = []
            for _ in range(x): s.make_token("Soldier", 1, 1)
        elif n == "Cultivate":
            s.fetch_basic(True); s.fetch_basic(to_hand=True)
        elif n == "Unfinished Business":
            cr = [x for x in s.gy if x in CARDS and CARDS[x]["kind"] == "creature"]
            if cr:
                b = max(cr, key=lambda x: CARDS[x]["mv"]); s.gy.remove(b)
                before = len(s.bf); s.resolve(b); body = s.bf[before] if len(s.bf) > before else None
                eqs = sorted([x for x in s.gy if x in CARDS and CARDS[x]["kind"] == "equip"], key=lambda x: -CARDS[x]["mv"])[:2]
                for e in eqs:
                    s.gy.remove(e); before = len(s.bf); s.resolve(e)
                    if body and body in s.bf: s.attach(s.bf[before], body)
        elif n == "Vanquish the Horde":
            for c in list(s.creatures(False)):
                if "indestructible" not in s.kw(c): s.die(c)
            for i in range(3): s.blk[i] = []
        elif n == "Don't Move":
            s.dontmove = True

    # ---------------- removal of blockers ----------------
    def focus(s):
        alive = [i for i in range(3) if s.opp[i] > 0 and s.cdmg[i] < 21]
        if not alive: return 0
        low = [i for i in alive if s.opp[i] <= 12 or s.cdmg[i] >= 12]
        if low:
            return min(low, key=lambda i: min(s.opp[i], 21 - s.cdmg[i]))
        if s.pol["monarch_target"] and isinstance(s.monarch, int) and s.monarch in alive:
            return s.monarch
        return min(alive, key=lambda i: (s.opp[i], -len(s.blk[i])))

    def kill_blocker(s, best=True, i=None):
        i = s.focus() if i is None else i
        if s.blk[i]:
            b = max(s.blk[i], key=lambda b: (b[2], b[0] + b[1]))
            s.blk[i].remove(b)
            return True
        return False

    # ---------------- equipment ----------------
    def serum_holder(s):
        a = next((a for a in s.bf if a.name == "Super-Soldier Serum" and a.attached in s.bf), None)
        return a.attached if a else None

    def best_holder(s):
        cs = [c for c in s.creatures(False) if not c.token or s.pol["equip_on"] == "best" or True]
        if not cs: return None
        cm = s.cmdr()
        if s.pol["equip_on"] == "cmdr" and cm: return cm
        return max(cs, key=lambda c: (("flying" in s.kw(c)) * 3 + s.power(c)[0] + ("unblockable" in s.kw(c)) * 5))

    def attach(s, e, c):
        if e.attached: e.attached.eq.remove(e)
        e.attached = c; c.eq.append(e)

    def equip_cost(s, e, tgt=None):
        if s.has("Puresteel Paladin") and s.arts() >= 3: return 0
        return CARDS[e.name]["eq"]

    def do_equips(s):
        cm = s.cmdr()
        gear = [e for e in s.bf if e.kind == "equip"]
        if not gear: return
        cs = s.creatures(False)
        if not cs: return
        order = ["Swiftfoot Boots", "Whispersilk Cloak", "Vibranium Strike Gauntlets", "Adaptive Omnitool",
                 "Nettlecyst", "Hammer of Nazahn", "The Spear of Bashenga", "Sword of the Animist", "Panther Habit",
                 "Captain America's Shield", "Helm of the Host", "Skullclamp", "Rogue's Gloves"]
        gear.sort(key=lambda e: order.index(e.name) if e.name in order else 99)
        res = s.reserve_cost()
        for e in gear:
            if e.name == "Skullclamp":
                continue  # handled separately
            if e.attached and e.attached in s.bf and e.attached.kind in ("creature",):
                if e.attached is cm or s.pol["equip_on"] == "best" and e.name not in ("Helm of the Host",):
                    continue
            if e.name == "Helm of the Host":
                tgt = max(cs, key=lambda c: (c.name != CMDR and not c.token, s.power(c)[0] + 2 * c.ctr), default=None)
                # Helm wants the best nonlegendary-safe body; copies of legends aren't legendary
                tgt = cm if cm and s.pol["equip_on"] == "cmdr" else tgt
            elif e.name == "Nettlecyst" and e.attached and e.attached in s.bf:
                continue
            else:
                tgt = s.best_holder()
            if not tgt or e.attached is tgt: continue
            # don't stack Cloak and Boots both
            if e.name == "Whispersilk Cloak" and any(x.name == "Swiftfoot Boots" for x in tgt.eq) is False:
                pass
            sh = s.serum_holder()
            if sh is tgt and (not sh.sick or "haste" in s.kw(sh)) and s.equip_cost(e) > 0:
                continue
            cost = s.equip_cost(e)
            if s.can_pay((cost, 0, 0), ability=True, reserve=res):
                s.pay((cost, 0, 0), ability=True); s.attach(e, tgt)
        # Skullclamp: clamp X/1 tokens/creatures for 2 cards
        cl = next((e for e in s.bf if e.name == "Skullclamp"), None)
        if cl:
            smart = s.pol.get("clamp") == "smart"
            for _ in range(2 if smart else 4):
                fodder = [c for c in s.creatures(False) if not c.cmdr and s.power(c)[1] <= 1 and c.name not in ("Puresteel Paladin",)]
                if smart:
                    need = max((CARDS[v.name]["crew"] for v in s.bf if v.kind == "vehicle"), default=0)
                    spare = len(fodder) - need
                    if len(s.hand) > 4 or spare <= 0: break
                    fodder = [c for c in fodder if c.sick] + [c for c in fodder if not c.sick]
                if not fodder: break
                cost = s.equip_cost(cl)
                if not s.can_pay((cost, 0, 0), ability=True, reserve=res): break
                s.pay((cost, 0, 0), ability=True)
                f = fodder[0]; s.attach(cl, f)
                if s.power(f)[1] <= 0:
                    s.die(f)

    # ---------------- main-phase decisions ----------------
    def castable(s, name, res):
        d = CARDS[name]
        cost = d["cost"]
        if name == "Metalwork Colossus":
            red = sum(p.mv for p in s.bf if p.art and p.kind != "creature" and p.name != "Vibranium")
            cost = (max(0, 11 - red), 0, 0)
        if name == "Panther Robot":
            cost = (max(0, 10 - s.arts()), 0, 0)
        if name == "Vanquish the Horde":
            cost = (max(0, 6 - len(s.creatures(False)) - sum(len(b) for b in s.blk)), 0, 2)
        if name == "Steel Seraph" and not s.can_pay(cost, True, reserve=res):
            return ("proto", (1, 0, 2)) if s.can_pay((1, 0, 2), True, reserve=res) else None
        if name == "Inspiring Statuary":
            pass
        if d.get("legend") and s.has(name):
            return None
        if s.has("Jhoira's Familiar") and (d["art"] or d.get("legend")) and cost[0] > 0:
            cost = (cost[0] - 1, cost[1], cost[2])
        return ("full", cost) if s.can_pay(cost, d["art"], reserve=res) else None

    def score(s, name):
        d = CARDS[name]; k = d["kind"]; t = s.turn; pol = s.pol
        sc = d["mv"] * 10
        if k == "rock" and d["make"]:
            sc += 60 if t <= 5 else -20
        if name == "Nature's Lore" or name == "Cultivate": sc += 55 if t <= 5 else -10
        if name in MONARCH_CARDS and s.monarch != "me": sc += 25
        if d["art"] and d["mv"] >= 4 and pol["art_first"] and (s.cmdr() or s.has("Zuri, Warrior of Wakanda")): sc += 15
        if name == "Puresteel Paladin": sc += 20
        if name in ("Inspiring Statuary", "Jhoira's Familiar"): sc += 25 if t <= 6 else 0
        if name == "SOLDIER Military Program": sc += 15
        if name in ("Shuri, the Black Panther", "Black Panther, Wakandan King", "W'Kabi, Shield of the Nation", "Zuri, Warrior of Wakanda"): sc += 8
        if name == "Divine Visitation": sc += 10 + (200 if pol.get("vis_early") else 0)
        if name == "Aladdin's Ring": sc += 30 if pol["ring_first"] else -40
        if name in ("Harmonize",) and len(s.hand) <= 2: sc += 20
        return sc

    def want_cast(s, name):
        d = CARDS[name]; pol = s.pol
        if name in PROTECT or name == "BLANK": return False
        if name in REMOVAL:
            i = s.focus()
            return bool(s.blk[i]) and max(b[0] + b[1] for b in s.blk[i]) >= 6
        if name == "Fight for the Throne":
            return bool(s.creatures(False)) and bool(s.blk[s.focus()]) and (s.monarch != "me" or max(b[0] for b in s.blk[s.focus()]) >= 3)
        if name == "Overwhelming Stampede":
            return False  # handled in combat
        if name == "Don't Move":
            return pol["dont_move"] and sum(len(b) for b in s.blk) >= 4 and not any(c for c in s.creatures(False) if not c.token)
        if name == "Martial Coup":
            return False  # handled separately
        if name == "Unfinished Business":
            return any(x in CARDS and CARDS[x]["kind"] == "creature" and CARDS[x]["mv"] >= 3 for x in s.gy)
        if name == "Vanquish the Horde":
            mine = sum(s.power(c)[0] for c in s.creatures(False) if "indestructible" not in s.kw(c))
            return sum(b[0] for bl in s.blk for b in bl) > mine + 8
        if name == "Royal Talon Fighter Jet":
            return False  # X handled separately
        if name == "Super-Soldier Serum":
            return s.best_holder() is not None
        return True

    def main(s, post=False):
        # commander
        cm_ok = s.cmdr_zone
        pol = s.pol
        res = s.reserve_cost()
        if cm_ok and not post:
            cost = (1 + s.tax - (1 if s.has("Jhoira's Familiar") else 0), 1, 1)
            go = True
            if pol["cmd"] == "protected":
                prot = any(e.name in ("Swiftfoot Boots", "Whispersilk Cloak") for e in s.bf) or "Heroic Intervention" in s.hand
                go = prot or s.turn >= 6
                if any(e.name in ("Swiftfoot Boots", "Whispersilk Cloak") for e in s.bf):
                    go = True
            if pol["cmd"] == "t4": go = s.turn >= 4
            if go and s.can_pay(cost, reserve=res if s.tax else None):
                s.pay(cost); s.cmdr_zone = False; s.stats["cmdr_casts"] += 1
                s.resolve(CMDR)
        for _ in range(20):
            res = s.reserve_cost()
            opts = []
            for n in set(s.hand):
                if n in LANDS or not s.want_cast(n): continue
                r = s.castable(n, res)
                if r: opts.append((s.score(n), n, r))
            if not opts: break
            opts.sort(reverse=True)
            _, n, (mode, cost) = opts[0]
            s.pay(cost, CARDS[n]["art"])
            if mode == "proto":
                s.hand.remove(n); s.log("cast Steel Seraph (prototype)")
                c = P(n, "creature", 3, 3, ("flying",), True, mv=3); s.bf.append(c); s.creature_enters(c)
                if s.has("Zuri, Warrior of Wakanda"): pass
            else:
                s.cast(n)
        # X spells with what's left
        res = s.reserve_cost()
        if "Royal Talon Fighter Jet" in s.hand:
            x = s.max_x((0, 0, 2), True, res)
            if x >= 2: s.pay((x, 0, 2), True); s.cast("Royal Talon Fighter Jet", x)
        if "Martial Coup" in s.hand:
            x = s.max_x((0, 0, 2), False, res)
            mine = sum(s.power(c)[0] for c in s.creatures(False) if not c.token and "indestructible" not in s.kw(c))
            theirs = sum(b[0] for bl in s.blk for b in bl)
            if x >= 5 and pol["coup_wipe"] and (theirs > mine + 6 or s.vis):
                s.pay((x, 0, 2)); s.cast("Martial Coup", x)
            elif x >= 3 and (x < 5) and len(s.hand) <= 3 and s.turn >= 6:
                s.pay((x, 0, 2)); s.cast("Martial Coup", x)
        if not post:
            s.activations(res)
            s.do_equips()

    def max_x(s, base, art, res):
        x = 0
        while s.can_pay((base[0] + x + 1, base[1], base[2]), art, reserve=res): x += 1
        return x

    def activations(s, res):
        # Black Panther, Wakandan King: mine vibranium
        if s.has("Black Panther, Wakandan King") and s.land_ctr >= 2 and s.can_pay((3, 0, 0), ability=True, reserve=res):
            tgt = s.best_holder()
            if tgt:
                s.pay((3, 0, 0), ability=True); tgt.ctr += s.land_ctr; s.life += s.land_ctr; s.land_ctr = 0; s.draw()
        # Nakia: +2 counters
        nk = next((c for c in s.bf if c.name == "Nakia, Wakandan Operative" and not c.sick), None)
        if nk and s.can_pay((2, 0, 0), ability=True, reserve=res):
            tgt = s.best_holder()
            if tgt and tgt is not nk:
                s.pay((2, 0, 0), ability=True); tgt.ctr += 2; nk.tapped = True
        # Monarch buttons when we're not monarch
        if s.monarch != "me":
            if "Heart-Shaped Herb" in [p.name for p in s.bf] and s.can_pay((2, 0, 0), ability=True, reserve=res):
                h = next(p for p in s.bf if p.name == "Heart-Shaped Herb")
                c = next((c for c in s.creatures(False) if not c.token and not c.cmdr), None) or next((c for c in s.creatures(False) if c.token), None)
                if c:
                    s.pay((2, 0, 0), ability=True); s.bf.remove(h); s.gy.append(h.name)
                    if not c.token: c.ctr += 3; c.sick = True
                    else: s.bf.remove(c)
                    s.become_monarch()
            if s.monarch != "me" and s.turn >= 5:
                fr = next((p for p in s.bf if p.name == "King Solomon's Frogs"), None)
                if fr and s.can_pay((3, 0, 0), ability=True, reserve=res):
                    s.pay((3, 0, 0), ability=True); s.bf.remove(fr); s.become_monarch()
            if s.monarch != "me" and s.cmdr() and "T'Chaka, Venerable King" in s.gy and s.can_pay((3, 0, 0), reserve=res):
                s.pay((3, 0, 0)); s.gy.remove("T'Chaka, Venerable King"); s.become_monarch()
            th = next((l for l in s.lands if l["name"] == "Throne of the High City" and not l["tapped"]), None)
            if s.monarch != "me" and th and s.turn >= 5 and s.can_pay((5, 0, 0), ability=True, reserve=res):
                s.pay((5, 0, 0), ability=True); s.lands.remove(th); s.become_monarch()
        # Wayfarer's Bauble
        wb = next((p for p in s.bf if p.name == "Wayfarer's Bauble"), None)
        if wb and s.can_pay((2, 0, 0), ability=True, reserve=res):
            s.pay((2, 0, 0), ability=True); s.bf.remove(wb); s.fetch_basic(True)

    def late_activations(s):
        res = s.reserve_cost()
        # Aladdin's Ring
        for r in [p for p in s.bf if p.name == "Aladdin's Ring" and not p.tapped]:
            if s.can_pay((8, 0, 0), ability=True, reserve=res):
                s.pay((8, 0, 0), ability=True); r.tapped = True
                i = s.focus(); s.opp[i] -= 4
        # Great Mound
        gm = next((l for l in s.lands if l["name"] == "The Great Mound" and not l["tapped"]), None)
        if gm:
            q = dict(s.pool); q["C"] -= 1 if q["C"] else 0
            if s.total() >= 7 and s.can_pay((7, 0, 0), ability=True, reserve=res):
                s.pay((7, 0, 0), ability=True); gm["tapped"] = True; s.draw()
            elif s.can_pay((4, 0, 0), ability=True, reserve=res):
                s.pay((4, 0, 0), ability=True); gm["tapped"] = True; s.vibranium()
        # Shuri's Fabricator
        fb = next((p for p in s.bf if p.name == "Shuri's Fabricator"), None)
        if fb and s.can_pay((6, 0, 0), ability=True, reserve=res):
            arts = [c for c in s.gy if CARDS.get(c, {}).get("art")]
            if arts:
                b = max(arts, key=lambda c: CARDS[c]["mv"])
                s.pay((6, 0, 0), ability=True); s.gy.remove(b); s.resolve(b)
        # Mind Stone crack late
        ms = next((p for p in s.bf if p.name == "Mind Stone"), None)
        if ms and s.turn >= 8 and s.can_pay((1, 0, 0), reserve=res):
            s.pay((1, 0, 0)); s.bf.remove(ms); s.draw()

    # ---------------- combat ----------------
    def crew(s, attackers_planned):
        vs = [v for v in s.bf if v.kind == "vehicle" and not v.crewed]
        if not vs: return
        vs.sort(key=lambda v: -CARDS[v.name]["p"] - v.ctr)
        for v in vs:
            need = CARDS[v.name]["crew"]
            if v.name == "N'Yami-Class Mother Ship": pass
            pool = [c for c in s.creatures(False) if not c.tapped and (c.sick or c not in attackers_planned) and not c.cmdr]
            pool.sort(key=lambda c: s.power(c)[0])
            got, used = 0, []
            for c in pool:
                if got >= need: break
                got += max(0, s.power(c)[0]); used.append(c)
            vp = s.power(v)[0]
            if got >= need and vp > sum(s.power(c)[0] for c in used if not c.sick):
                for c in used: c.tapped = True
                v.crewed = True
                if v.name == "N'Yami-Class Mother Ship": v.sick = False

    def combat(s):
        cm = s.cmdr()
        cs = s.creatures(False)
        # beginning of combat
        for p in list(s.bf):
            if p.name == "SOLDIER Military Program":
                s.make_token("Soldier", 1, 1)
                if s.cmdr():
                    sol = sorted([c for c in s.creatures(False) if c.name in ("Soldier", "Palace Jailer")], key=lambda c: c.sick)[:2]
                    for c in sol: c.ctr += 1
            if p.name == "Okoye, Mighty and Adored":
                t = s.best_holder()
                if t: t.ctr += 1
            if p.name == "Steel Seraph" and p in s.bf:
                t = s.best_holder()
                if t and "flying" not in s.kw(t): t.temp_kw.add("flying")
        for h in [e for e in s.bf if e.name == "Helm of the Host" and e.attached in s.bf]:
            src = h.attached
            tok = s.make_token(src.name + " (copy)", src.p, src.t, src.kw, src.art)
            if not s.vis:
                tok.sick = False
                if src.name == "Big Mother Mouser": tok.ctr = 2
        i = s.focus()
        if s.opp[i] <= 0: return
        s.crew([])
        att = []
        bl = sorted(s.blk[i], key=lambda b: -b[0])
        fly_block = [b for b in bl if b[2]]
        for c in s.creatures():
            k = s.kw(c)
            if c.tapped: continue
            if c.sick and "haste" not in k and c.kind != "vehicle": continue
            if c.kind == "vehicle" and c.sick and "haste" not in k: continue
            if c.name == "Bast, Panther Goddess" and len(s.creatures()) < 3: continue
            p, t = s.power(c)
            if p <= 0 and not c.cmdr: continue
            evasive = "unblockable" in k or ("flying" in k and not fly_block)
            safe = evasive or "indestructible" in k or any(e.name == "Panther Habit" for e in c.eq) or \
                   not any(b[0] >= t and b[1] > p for b in bl) and not any(b[0] >= t for b in bl[:1] if p < 3)
            if s.pol["attack"] == "all" or safe or c.token:
                att.append(c)
            elif c.cmdr and not any(b[0] >= t for b in bl):
                att.append(c)
        if not att: return
        sh = s.serum_holder()
        if sh in att:
            for e in [e for e in s.bf if e.kind == "equip" and e.attached is not sh]:
                if e.name == "Nettlecyst" and e.attached is not None and e.attached.name == "Germ": continue
                if e.attached is not None and e.attached in att and e.name in ("Whispersilk Cloak",): continue
                s.attach(e, sh)
        # attack triggers
        wk = s.has("W'Kabi, Shield of the Nation") and cm in att and any(p.art and p.mv >= 4 for p in s.bf)
        for c in att:
            if "vigilance" not in s.kw(c): c.tapped = True
        if cm in att: s.vibranium()
        if wk:
            r = s.make_token("Rhino", 4, 4, ("trample",))
        for c in att:
            if c.name == "Shuri, the Black Panther":
                if s.arts() >= 3: s.draw()
                if s.arts() >= 6:
                    for x in s.creatures(): x.temp_p += 2; x.temp_t += 2
            if c.name == "Storm, Queen of Wakanda":
                o = max((a for a in att if a is not c), key=lambda a: s.power(a)[0], default=None)
                if o: o.temp_kw.add("flying"); o.temp_p += s.power(c)[0]
            if c.name == "Big Mother Mouser": c.ctr *= 2
            if c.name == "Helitrooper":
                o = max((a for a in att if a is not c and "flying" not in s.kw(a)), key=lambda a: s.power(a)[0], default=None)
                if o: o.temp_kw.add("flying")
            if c.name == "Vibranium Mining Mech": s.vibranium()
            if c.name == "Royal Talon Fighter Jet":
                for _ in range(c.ctr): s.make_token("Soldier", 1, 1)
            for e in c.eq:
                if e.name == "Sword of the Animist": s.fetch_basic(True)
                if e.name == "Adaptive Omnitool":
                    top = s.lib[-6:]
                    a = next((x for x in reversed(top) if CARDS.get(x, {}).get("art") and x not in LANDS), None)
                    if a: s.lib.remove(a); s.hand.append(a)
                if e.name in ("Captain America's Shield", "Baseball Bat") and bl:
                    bl.pop(0)
                if e.name == "Explorer's Scope" and s.lib and s.lib[-1] in LANDS:
                    x = s.lib.pop(); s.lands.append(dict(name=x, u=LANDS[x][0], tapped=True))
                if e.name == "The Spear of Bashenga" and s.monarch == i and bl:
                    pass
        if s.has("Bast, Panther Goddess"):
            t = max(att, key=lambda a: (("flying" in s.kw(a)) or ("unblockable" in s.kw(a)) or ("trample" in s.kw(a)), s.power(a)[0]))
            t.temp_p += len(s.creatures()); t.temp_t += len(s.creatures())
        # Black Panther, Most Dangerous power-up
        bp = next((c for c in s.bf if c.name == "Black Panther, Most Dangerous" and not c.x), None)
        if bp and len(att) >= 3 and s.can_pay((5, 0, 2), reserve=None):
            s.pay((5, 0, 2)); bp.x = 1; bp.ctr += 2
            for x in s.creatures():
                if x is not bp: x.temp_p += 2; x.temp_t += 2
        # Stampede
        if "Overwhelming Stampede" in s.hand and s.can_pay((3, 2, 0)):
            mx = max(s.power(a)[0] for a in att)
            est = sum(s.power(a)[0] + mx for a in att)
            if s.pol["stampede"] == "early" and len(att) >= 3 or est >= s.opp[i] + 4 * len(bl):
                s.pay((3, 2, 0)); s.hand.remove("Overwhelming Stampede"); s.gy.append("Overwhelming Stampede")
                for a in s.creatures(): a.temp_p += mx; a.temp_t += mx; a.temp_kw.add("trample")
        # Rogue's Passage
        rp = next((l for l in s.lands if l["name"] == "Rogue's Passage" and not l["tapped"]), None)
        if rp and s.can_pay((4, 0, 0), ability=True) and bl:
            big = max(att, key=lambda a: s.power(a)[0])
            if "unblockable" not in s.kw(big) and s.power(big)[0] >= 6:
                s.pay((4, 0, 0), ability=True); rp["tapped"] = True; big.temp_kw.add("unblockable")
        # split the attack: enough to kill the focus target, the rest at the next opponent
        order = [i] + sorted([j for j in range(3) if j != i and s.opp[j] > 0 and s.cdmg[j] < 21], key=lambda j: s.opp[j])
        groups = {j: [] for j in order}
        pool = sorted(att, key=lambda a: -s.power(a)[0])
        for j in order:
            need = s.opp[j] * 1.25 + 3 * len(s.blk[j] if j != i else bl)
            got = 0
            while pool and (got < need or j == order[-1]):
                a = pool.pop(0); groups[j].append(a); got += s.power(a)[0]
        for j in order:
            if groups[j]:
                s.resolve_combat(j, groups[j], bl if j == i else sorted(s.blk[j], key=lambda b: -b[0]))

    def resolve_combat(s, i, att, bl):
        dmg_total = 0
        # opponent blocks
        info = []
        for a in att:
            p, t = s.power(a); k = s.kw(a)
            info.append([a, p, t, k, None])
        incoming = sum(x[1] for x in info)
        lethal = incoming >= s.opp[i] or any(x[0].cmdr and s.cdmg[i] + x[1] >= 21 for x in info)
        avail = list(bl)
        for x in sorted(info, key=lambda x: -x[1]):
            a, p, t, k, _ = x
            if "unblockable" in k: continue
            can = [b for b in avail if not ("flying" in k and not b[2])]
            if not can: continue
            good = [b for b in can if b[0] >= t and "indestructible" not in k and not any(e.name == "Panther Habit" for e in a.eq)
                    and (b[1] > p or (p >= 4 and b[0] + b[1] < p + t))]
            if "first" in k: good = [b for b in good if b[1] > p]
            if good:
                b = min(good, key=lambda b: b[0] + b[1])
            elif lethal or (a.cmdr and s.cdmg[i] + p >= 15) or p >= 7:
                b = min(can, key=lambda b: b[0] + b[1])
            else:
                continue
            avail.remove(b); x[4] = b
        for a, p, t, k, b in info:
            if b is None:
                dmg = p * (2 if "double" in k else 1)
            else:
                bp_, bt, _ = b
                first = "first" in k or "double" in k
                kills = p >= bt
                dmg = max(0, p - bt) if "trample" in k else 0
                if kills: s.blk[i].remove(b) if b in s.blk[i] else None
                dies = bp_ >= t and not (first and kills) and "indestructible" not in k
                if any(e.name == "Panther Habit" for e in a.eq):
                    a.ctr += bp_; dies = False
                if a.name == "Black Panther, Most Dangerous":
                    s.opp[i] -= bp_
                if dies:
                    s.die(a); continue
            if dmg > 0:
                s.opp[i] -= dmg; dmg_total += dmg
                if a.cmdr: s.cdmg[i] += dmg
                if "lifelink" in k: s.life += dmg
                if s.monarch == i: s.become_monarch()
                for e in list(a.eq):
                    if e.name == "Vibranium Strike Gauntlets" or e.name == "Rogue's Gloves": s.draw()
                if a.name == "N'Yami-Class Mother Ship" and s.lib:
                    top = s.lib.pop()
                    if top in LANDS: s.lands.append(dict(name=top, u=LANDS[top][0], tapped=True))
                    elif CARDS[top]["kind"] not in ("spell",): s.resolve(top)
                    else: s.hand.append(top)
        s.log(f"attacks opp{i} with {len(att)} for {dmg_total}; opp life {s.opp}")

    def die(s, c):
        if c not in s.bf: return
        s.bf.remove(c)
        for e in c.eq: e.attached = None
        c.eq = []
        for a in s.bf:
            if a.name == "Super-Soldier Serum" and a.attached is c:
                s.bf.remove(a); s.gy.append(a.name)
        if c.name == "Big Mother Mouser":
            for _ in range(c.ctr): s.make_token("Robot", 1, 1, art=True)
        if c.name == "Solemn Simulacrum": s.draw()
        if c.cmdr:
            s.cmdr_zone = True; s.tax += 2; s.stats["cmdr_died"] += 1
        elif not c.token:
            s.gy.append(c.name)
        cl = next((e for e in s.bf if e.name == "Skullclamp"), None)
        if cl and cl.attached is c:
            s.draw(2); cl.attached = None

    # ---------------- opponents ----------------
    def opp_turns(s):
        pr = s.prof
        rng = s.rng
        res = s.reserve_cost()
        q = dict(s.pool)
        heroic_up = "Heroic Intervention" in s.hand and s._pay(dict(q), (1, 1, 0), False, False)
        shield_up = "Take Up the Shield" in s.hand and s._pay(dict(q), (1, 0, 1), False, False)
        for i in range(3):
            if s.opp[i] <= 0 or s.cdmg[i] >= 21: continue
            if rng.random() < pr["creature_rate"] and len(s.blk[i]) < 7:
                sz = rng.choice([(1, 1), (2, 2), (2, 3), (3, 3), (3, 3), (4, 4), (4, 5), (5, 5), (6, 6)])
                s.blk[i].append((sz[0], sz[1], rng.random() < 0.25))
            # wipe
            if rng.random() < pr["wipe"] and s.creatures(False):
                if heroic_up and sum(1 for c in s.creatures(False) if not c.token) >= 2:
                    s.hand.remove("Heroic Intervention"); s.gy.append("Heroic Intervention"); heroic_up = False
                    s.log("Heroic Intervention saves the board"); continue
                ex = rng.random() < 0.25
                for c in list(s.creatures(False)):
                    if ex or "indestructible" not in s.kw(c): s.die(c)
                for j in range(3):
                    if rng.random() < 0.7: s.blk[j] = []
                s.log("board wipe")
            # spot removal
            if rng.random() < pr["removal"]:
                tg = [c for c in s.creatures(False) if not ({"hexproof", "shroud"} & s.kw(c))]
                if tg:
                    c = max(tg, key=lambda c: s.power(c)[0] + 6 * c.cmdr + 3 * len(c.eq))
                    exile = rng.random() < 0.5
                    if (exile or "indestructible" not in s.kw(c)) and (c.cmdr or s.power(c)[0] >= 5):
                        if heroic_up:
                            s.hand.remove("Heroic Intervention"); heroic_up = False; s.gy.append("Heroic Intervention"); continue
                        if shield_up and not exile:
                            s.hand.remove("Take Up the Shield"); shield_up = False; c.ctr += 1; s.gy.append("Take Up the Shield"); continue
                    if c.art and s.has("Bronze Guardian") and rng.random() < 0.35:
                        continue
                    if exile or "indestructible" not in s.kw(c):
                        s.die(c)
            # artifact / enchantment removal
            if rng.random() < pr["art"]:
                tg = [p for p in s.bf if p.art and p.name != "Vibranium" and p.kind != "creature" and not p.indctr
                      and p.name != "Captain America's Shield"]
                if tg and not (s.has("Bronze Guardian") and rng.random() < 0.35):
                    p = max(tg, key=lambda p: p.mv + 5 * (p.kind == "equip" and p.attached is not None))
                    s.bf.remove(p); s.gy.append(p.name)
                    if p.attached: p.attached.eq.remove(p); p.attached = None
            if rng.random() < pr["ench"]:
                tg = [p for p in s.bf if p.kind in ("ench", "aura")]
                if tg:
                    p = max(tg, key=lambda p: p.mv); s.bf.remove(p); s.gy.append(p.name)
                    if p.name == "Divine Visitation": s.vis = False
            # monarch steal
            if s.monarch == "me":
                guards = sum(1 for c in s.creatures(False) if not c.tapped or "vigilance" in s.kw(c))
                p = 0.12 * pr["creature_rate"] / 0.55
                p /= (1 + 0.4 * guards)
                if s.has("Queen Mother Ramonda"): p *= 0.4
                if getattr(s, "dontmove", False): p = 0
                if rng.random() < p:
                    s.monarch = i; s.log(f"opp{i} steals the monarch")
            elif s.monarch is None and rng.random() < 0.02:
                s.monarch = i
        s.dontmove = False

    # ---------------- turn loop ----------------
    def upkeep(s):
        for p in s.bf:
            p.tapped = False; p.sick = False if p.kind != "vib" else p.sick
            p.temp_p = p.temp_t = 0; p.temp_kw = set(); p.crewed = False
        for l in s.lands: l["tapped"] = False
        if s.has("Court of Bounty"):
            if s.monarch == "me":
                cr = [c for c in s.hand if c in CARDS and CARDS[c]["kind"] == "creature"]
                if cr:
                    c = max(cr, key=lambda c: CARDS[c]["mv"]); s.hand.remove(c); s.resolve(c)
                    return
            ls = [c for c in s.hand if c in LANDS]
            if ls: s.hand.remove(ls[0]); s.put_land(ls[0], s.enters_tapped(ls[0]))

    def end_step(s):
        if s.monarch == "me":
            s.draw(); s.stats["monarch_draws"] += 1
        for b in [p for p in s.bf if p.name == "Kimoyo Beads"]:
            m = b.beads % 3
            if m == 0: s.draw()
            elif m == 1: s.make_token("Soldier", 1, 1)
            else: s.life += 3
            b.beads += 1
        for p in s.bf:
            p.temp_p = p.temp_t = 0; p.temp_kw = set()
        while len(s.hand) > 7:
            c = max(s.hand, key=lambda c: (c in LANDS and len(s.lands) >= 7, 0))
            s.hand.remove(c); s.gy.append(c)

    def won(s):
        return all(s.opp[i] <= 0 or s.cdmg[i] >= 21 for i in range(3))

    def run(s):
        s.mulligan()
        for t in range(1, MAX_TURN + 1):
            s.turn = t
            s.upkeep()
            s.draw()
            s.refresh_pool()
            s.play_land()
            s.main()
            s.combat()
            if s.won(): return t
            s.refresh_extra()
            s.main(post=True)
            s.late_activations()
            s.end_step()
            s.opp_turns()
        return None

    def refresh_extra(s):
        # Vibranium tokens made tapped this turn stay tapped; nothing else to refresh mid-turn.
        pass


def play(deck, profile, rng, pol=None, log=False):
    p = dict(POLICY); p.update(pol or {})
    return Game(deck, profile, rng, p, log).run()


def make_play(pol):
    """Returns a top-level-picklable callable for common.compare via functools.partial."""
    import functools
    return functools.partial(play, pol=pol)
