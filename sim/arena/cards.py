"""Turn Oracle text into the small set of effects the arena engine understands.

Every card becomes a Card with: cost, types, stats, keywords, how it makes mana (if it does),
and a list of Effect(trigger, kind, params). Text the parser doesn't recognise simply does
nothing; deck modules in sim/arena/modules/ hand-write the cards that matter and aren't read.
"""
import os, re, sys
from dataclasses import dataclass, field

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import CardDB  # noqa: E402

COLORS = "WUBRG"
BASIC_COLOR = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}
NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
       "seven": 7, "eight": 8, "nine": 9, "ten": 10, "x": "X", "that many": "X"}
NUMRE = r"(a|an|one|two|three|four|five|six|seven|eight|nine|ten|x|\d+)"


def num(s):
    s = s.lower()
    return NUM.get(s, int(s) if s.isdigit() else 1)


@dataclass
class Effect:
    trigger: str           # cast, etb, attack, upkeep, end, spellcast, landfall, hit, pw, act, static, dies
    kind: str              # draw, tokens, removal, wipe, counter, drain, gain, ramp, tutor, reanimate, anthem, monarch, mana, pump
    p: dict = field(default_factory=dict)


@dataclass
class Card:
    name: str
    cost: dict             # {'W':1,...,'gen':3,'X':bool}
    cmc: int
    types: set
    subtypes: set
    power: int = 0
    toughness: int = 0
    loyalty: int = 0
    kw: set = field(default_factory=set)
    text: str = ""
    produces: tuple = ()   # colors this makes when tapped ('C' = colorless); () = not a mana source
    mana_amt: int = 0
    tapped_land: int = 0   # 0 untapped, 1 tapped, 2 "tapped unless" (tapped early, untapped later)
    effects: list = field(default_factory=list)
    legendary: bool = False
    gear: dict = None      # Equipment / "Enchant creature" Aura data (gear.py), None otherwise

    def is_(self, t):
        return t in self.types

    @property
    def land(self):
        return "Land" in self.types

    @property
    def permanent(self):
        return not ({"Instant", "Sorcery"} & self.types)

    def has(self, kind, trigger=None):
        return any(e.kind == kind and (trigger is None or e.trigger == trigger) for e in self.effects)


def parse_cost(s):
    c = {"gen": 0, "X": False}
    for sym in re.findall(r"\{([^}]+)\}", s or ""):
        if sym.isdigit():
            c["gen"] += int(sym)
        elif sym == "X":
            c["X"] = True
        elif sym in COLORS:
            c[sym] = c.get(sym, 0) + 1
        elif sym in ("T", "Q", "E", "C") and sym != "C":
            continue
        else:  # hybrid / phyrexian / C: count as generic
            c["gen"] += 1
    return c


def _front(x):
    """'1 // 8' (a double-faced card's front // back) -> '1'"""
    return x.split(" // ")[0] if isinstance(x, str) else x


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


KW = ["flying", "trample", "haste", "vigilance", "deathtouch", "lifelink", "double strike", "first strike",
      "menace", "indestructible", "hexproof", "flash", "reach", "defender", "ward", "shroud", "toxic"]


def _trigger(line, types):
    l = line.lower()
    if re.match(r"^[+−-]\d+:|^[+−-]x:|^0:", l):
        return "pw"
    if l.startswith("landfall"):
        return "landfall"
    if re.match(r"^(when|whenever)[^,]*enters", l) and "another" not in l.split(",")[0]:
        return "etb"
    if re.match(r"^whenever[^,]*attacks", l):
        return "attack"
    if re.match(r"^whenever[^,]*deals combat damage to (a player|an opponent)", l):
        return "hit"
    if re.match(r"^whenever you cast (a|an|your first) (noncreature|instant|instant or sorcery)", l):
        return "spellcast"
    if re.match(r"^at the beginning of (your|each) upkeep", l):
        return "upkeep"
    if re.match(r"^at the beginning of (your|each) end step", l):
        return "end"
    if re.match(r"^when[^,]*dies", l):
        return "dies"
    if re.match(r"^(\{[^}]+\}(, )?)+[^:]*:", line) or re.match(r"^\{t\}", l):
        return "act"
    if {"Instant", "Sorcery"} & types:
        return "cast"
    return "static"


def _effects(line, trig, ident):
    l = line.lower()
    out = []
    E = lambda k, **p: out.append(Effect(trig, k, p))  # noqa: E731
    if re.search(r"counter target (\w+ |instant or sorcery )?spell", l):
        m_ = re.search(r"counter target (instant or sorcery|\w+) spell", l)
        E("counter", only=m_ and m_.group(1))
    for m in re.finditer(r"(?<!opponent )(?<!player )draws? " + NUMRE + r" cards?", l):
        if re.search(r"(each opponent|target opponent|each player) draws", l):
            continue
        E("draw", n=num(m.group(1)))
        break
    for m in re.finditer(r"create " + NUMRE + r" (tapped )?(\d+|x)/(\d+|x) ([^.]*?)creature tokens?", l):
        rest = m.group(5)
        tail = l[m.end():m.end() + 80]
        kws = {k for k in KW if k in rest or k in tail.split(".")[0]}
        E("tokens", n=num(m.group(1)), pw=m.group(3), tg=m.group(4), kw=kws, tapped=bool(m.group(2)))
    if "treasure token" in l and "create" in l:
        m = re.search(r"create " + NUMRE + r" treasure", l)
        E("treasure", n=num(m.group(1)) if m else 1)
    blink = re.search(r"exile (up to one |any number of )?(other |another )?target[^.]*?(, then return|\. return) "
                      r"(it|that card|those cards|them)( to the battlefield)?", l)
    if blink:  # Ephemerate, Conjurer's Closet, Photon...: exile your own and bring it back (Dec 5 2026: was read as removal)
        E("blink", n=3 if "any number" in l else 1, tapped="battlefield tapped" in l, counter="+1/+1 counter" in l,
          delay="beginning of the next end step" in l)
    m = re.search(r"(destroy|exile) all (other )?(creatures|nonland permanents|artifacts|enchantments|permanents)", l)
    if m or re.search(r"(each creature gets|all creatures get) -(\d+|x)/-(\d+|x)|deals \d+ damage to each creature", l):
        E("wipe", mode=m.group(1) if m else "destroy", what=m.group(3) if m else "creatures",
          x5="if x is 5 or more" in l, other=bool(m and m.group(2)))
    else:
        m = re.search(r"(destroy|exile) (up to one )?target (?:non\w+ )?(nonland permanent|permanent|creature or planeswalker|"
                      r"creature|artifact or enchantment|artifact|enchantment|planeswalker)", l)
        if m and not blink:
            mv = re.search(r"mana value (\d+) or (greater|less)", l)
            E("removal", mode=m.group(1), what=m.group(3), mv=mv and (int(mv.group(1)), mv.group(2)))
        m = re.search(r"deals (\d+|x) damage to (any target|target creature|target creature or planeswalker)", l)
        if m:
            E("removal", mode="damage", what="creature", dmg=num(m.group(1)) if m.group(1) != "x" else "X")
        if re.search(r"return (up to one )?target (creature|nonland permanent)[^.]* to its owner's hand", l):
            E("removal", mode="bounce", what="creature")
        if re.search(r"(put|puts) target (creature|nonland permanent)[^.]* (on the bottom|into its owner's library)", l):
            E("removal", mode="tuck", what="creature")
    m = re.search(r"(target player|target opponent|each opponent|each player|you)? ?mills? " + NUMRE + r" cards?", l)
    if m and not re.search(r"(cards? (are|is) put into|milled|mills? a card\)|whenever [^,]* mill)", l.split(m.group(0))[0][-40:]):
        who = {"target player": "target", "target opponent": "opps", "each opponent": "opps", "each player": "all"}.get(m.group(1), "self")
        E("mill", n=num(m.group(2)), who=who)
    m = re.search(r"each opponent loses (\d+|x) life", l)
    if m:
        E("drain", n=num(m.group(1)))
    m = re.search(r"deals (\d+) damage to each opponent", l)
    if m:
        E("drain", n=int(m.group(1)))
    m = re.search(r"you gain (\d+|x) life", l)
    if m and "for each" not in l:
        E("gain", n=num(m.group(1)))
    m = re.search(r"search your library for (up to )?" + NUMRE + r" (basic )?(land|forest|plains|island|swamp|mountain)", l)
    if m and "onto the battlefield" in l:
        E("ramp", n=num(m.group(2)), tapped="tapped" in l)
    elif re.search(r"search your library for (a|an) (card|creature card|instant|sorcery|artifact|enchantment)", l):
        E("tutor")
    elif re.search(r"search your library for (an|a) (aura or )?equipment card", l) and "onto the battlefield" not in l:
        E("tutor", what="equipment")
    if re.search(r"return target creature card from (a|your) graveyard to the battlefield", l):
        E("reanimate")
    m = re.search(r"creatures you control get \+(\d+)/\+(\d+)", l)
    if m:
        E("anthem" if "until end of turn" not in l else "pump", p=int(m.group(1)), t=int(m.group(2)))
    if re.search(r"creatures you control gain (indestructible|hexproof|protection)", l) or "phase out" in l:
        E("protect")
    if "you become the monarch" in l:
        E("monarch")
    if re.search(r"\{t\}[^:]*: add", l) or (trig in ("cast",) and re.search(r"\badd \{", l)):
        head, _, body = line.partition(": ") if ": " in line else ("", "", line)
        body_l = body.lower()
        cols = set(re.findall(r"\{([WUBRGC])\}", body.split(".")[0]))
        amt = 1
        syms = re.findall(r"\{([WUBRGC])\}", body.split(" or ")[0].split(".")[0])
        if len(syms) > 1 and " or " not in body.split(".")[0]:
            amt = len(syms)
        if "any color" in body_l or "any type" in body_l or "commander's color identity" in body_l:
            cols = set(ident) or {"C"}
        if "two mana" in body_l:
            amt = 2
        if "three mana" in body_l:
            amt = 3
        cost_paid = parse_cost(head)
        net = amt - cost_paid["gen"] - sum(v for k, v in cost_paid.items() if k in COLORS)
        if "sacrifice" in head.lower():
            pass
        elif cols:
            E("mana", colors=tuple(sorted(cols)), amt=max(1, net) if cost_paid["gen"] else amt, filt=bool(cost_paid["gen"]))
    return out


_cache = {}
_db = None
_low = None


def _lower():
    global _low
    if _low is None:
        _low = {k.lower(): v for k, v in db().cards.items()}
    return _low


def db():
    global _db
    if _db is None:
        _db = CardDB()
    return _db


def card(name, ident="WUBRG"):
    key = (name, ident)
    if key in _cache:
        return _cache[key]
    r = db().get(name)
    if r is None and "(" in name:  # Secret Lair display names: "She-Ra, Princess of Power (Sisay, Weatherlight Captain)"
        r = db().get(name[name.rfind("(") + 1:].rstrip(")").strip())
    if r is None:
        r = _lower().get(name.lower())
    if r is None:
        c = Card(name, {"gen": 0, "X": False}, 0, set(), set())
        _cache[key] = c
        return c
    c = _build(r, ident)
    _cache[key] = c
    return c


def back_card(name, ident="WUBRG"):
    """The back face of a double-faced card as its own Card (transform heroes), or None."""
    key = ("back", name, ident)
    if key in _cache:
        return _cache[key]
    r = db().get(name) or _lower().get(name.lower())
    if r is None or " // " not in r["type_line"]:
        _cache[key] = None
        return None
    sp = lambda v, i=1: (v.split(" // ") + [""])[i] if isinstance(v, str) else v  # noqa: E731
    text = r["oracle_text"] or ""
    back = text.split(" // ", 1)[1] if " // " in text else ""
    r2 = dict(r, name=sp(r["name"]), type_line=sp(r["type_line"]), oracle_text=back, mana_cost=sp(r["mana_cost"]),
              power=sp(r["power"]), toughness=sp(r["toughness"]), loyalty=sp(r["loyalty"]), keywords="")
    c = _build(r2, ident)
    _cache[key] = c
    return c


def _build(r, ident):
    face = r["type_line"].split(" // ")[0]
    main, _, sub = face.partition(" — ")
    types = set(main.split()) - {"Legendary", "Basic", "Snow", "World", "Tribal", "Kindred"}
    text = r["oracle_text"] or ""
    if " // " in r["type_line"]:  # front face only: the back face's text joins with " // " (Dec 5 fix)
        text = text.split(" // ")[0].split("\n//\n")[0]
    cost = parse_cost(r["mana_cost"].split(" // ")[0])
    c = Card(name=r["name"].split(" // ")[0], cost=cost, cmc=int(float(r["cmc"] or 0)), types=types,
             subtypes=set(sub.split()), power=_int(_front(r["power"])), toughness=_int(_front(r["toughness"])),
             loyalty=_int(_front(r["loyalty"])), text=text, legendary="Legendary" in main)
    two_faced = " // " in r["type_line"]  # keyword column mixes both faces: read the front face's text only
    c.kw = {k.lower() for k in r["keywords"].split(",") if k} if r.get("keywords") and not two_faced else set()
    for k in KW:
        if re.search(r"(^|\n|, )" + k + r"($|\n|,| \()", text.lower()):
            c.kw.add(k)
    for line in text.split("\n"):
        line = re.sub(r"\([^)]*\)", "", line).strip()
        if not line:
            continue
        trig = _trigger(line, types)
        effs = _effects(line, trig, ident)
        if trig == "etb" and re.match(r"^whenever[^,]*enters or attacks", line.lower()):
            effs += _effects(line, "attack", ident)
        if trig == "pw":
            m = re.match(r"^([+−-])(\d+|X):", line)
            d = (1 if m.group(1) == "+" else -1) * (int(m.group(2)) if m.group(2).isdigit() else 0) if m else 0
            for e in effs:
                e.p["loy"] = d
            if not effs:
                out = Effect("pw", "none", {"loy": d})
                effs = [out]
        if trig == "act":
            head = line.split(":")[0]
            pc = parse_cost(head)
            for e in effs:
                e.p["cost"] = pc
                e.p["tap"] = "{T}" in head
                e.p["sac"] = "sacrifice" in head.lower()
        c.effects += effs
    if {"Equipment", "Aura"} & c.subtypes:
        from gear import parse as gear_parse
        gear_parse(c, KW, parse_cost)
    if c.land:
        cols = set()
        for st in c.subtypes:
            if st in BASIC_COLOR:
                cols.add(BASIC_COLOR[st])
        for e in c.effects:
            if e.kind == "mana":
                cols |= set(e.colors if hasattr(e, "colors") else e.p["colors"])
        tl = text.lower()
        if "search your library for" in tl and "land" in tl:  # fetches: treat as any color we need
            cols |= set(ident)
            c.effects = [e for e in c.effects if e.kind != "ramp"]
        c.produces = tuple(sorted(cols or {"C"}))
        c.mana_amt = 1
        c.effects = [e for e in c.effects if e.kind != "mana"]
        if "enters tapped" in tl or "enters the battlefield tapped" in tl:
            c.tapped_land = 2 if "unless" in tl else 1
            if "search your library" in tl and "tapped" not in tl.split("search your library")[1][:80]:
                c.tapped_land = 0
    else:
        cols, amt = set(), 0
        for e in c.effects:
            if e.kind == "mana" and e.trigger in ("act", "static") and c.is_("Artifact") or (
                    e.kind == "mana" and e.trigger == "act" and c.is_("Creature")):
                cols |= set(e.p["colors"])
                amt = max(amt, e.p["amt"])
        if cols:
            c.produces = tuple(sorted(cols - {"C"} or {"C"}))
            c.mana_amt = amt
    return c

