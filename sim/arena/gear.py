"""Equipment and Auras: parsed from Oracle text, attached by the engine, equipped by the AI.

cards.card() calls parse() on every Equipment and every "Enchant creature" Aura and stores the
result in card.gear (None when the card isn't gear). A hostile Aura (Pacifism-style: loses all
abilities, can't attack or block, doesn't untap) is read as removal instead.

The engine keeps attachments on the Perm objects:
    host.gear  list of Perms attached to it (Equipment and Auras)
    eq.on      the creature an Equipment/Aura is attached to (None = unattached)
and calls the functions at the bottom of this file at the right moments (enter, leave, combat, equip step).

card.gear keys (all optional):
    kind        'eq' | 'aura'
    pt          [p, t] flat bonus
    scale       [(what, mp, mt)] bonus per thing (artifact, artench, equipment, land, swamp, color, isgy,
                attached, cmdr_mv)
    base        (P, T) base power/toughness
    kw, kw_leg  keywords granted (kw_leg only while the host is legendary); 'unblockable' for can't be blocked
    lose_kw     keywords removed (Colossus Hammer loses flying)
    equip       [(cost dict, condition, life)]  condition: None, 'legendary', 'commander', 'hero', 'wizard',
                'worthy', 'dwarf'
    only        None | 'legendary' | 'power3'
    auto        attach on entering: 'any' | 'legendary' | 'dwarf'
    germ        (name, p, t) token made on entering and equipped (living weapon, For Mirrodin!, ...)
    hit         [('draw', n) | ('loot', d, k) | ('dmg', n) | ('art',) | ('copy',) | ('connive',)]
    atk         [('ramp',) | ('destroy',) | ('tap',) | ('spirits',) | ('gain', n) | ('mjolnir',) | ('levelup',)]
    dies_draw   n
    flags       set of: nazahn, follow, follow_leg, genji, helm, jitte, habit, banner, vorpal, return_hand,
                plate, steel_draw, double, levelup
"""
import re

KV_BASE = {"flying": 2.5, "unblockable": 3.0, "trample": 0.6, "double strike": 0, "first strike": 1.0,
           "lifelink": 0.6, "deathtouch": 1.0, "menace": 1.2, "vigilance": 0.4, "haste": 0.2,
           "hexproof": 1.5, "shroud": 1.2, "indestructible": 1.8, "ward": 0.5, "reach": 0.3}
FOR_EACH = [("artifact and/or enchantment you control", "artench"), ("artifact you control", "artifact"),
            ("equipment you control", "equipment"), ("land you control", "land"), ("swamp you control", "swamp"),
            ("color among permanents you control", "color"), ("instant and sorcery card in your graveyard", "isgy"),
            ("aura and equipment attached to it", "attached")]
HOSTILE = ("loses all abilities", "can't attack or block", "can't attack", "doesn't untap", "can't become untapped",
           "gets -5/-0", "gets -3/-0")
SIGN = r"([+\-−]\d+|[+\-−]x)"


def _n(s):
    s = s.replace("−", "-")
    return 0 if s.lower().endswith("x") else int(s)


def parse(c, kws, parse_cost):
    """Fill c.gear (or make a hostile Aura removal). kws = the engine's keyword list."""
    text = c.text or ""
    tl = text.lower()
    is_eq = "Equipment" in c.subtypes
    is_aura = "Aura" in c.subtypes and re.match(r"enchant (creature|creature you control)\s*(\n|$)", tl)
    if not (is_eq or is_aura):
        return
    if is_aura and any(h in tl for h in HOSTILE):
        from cards import Effect
        c.effects = [e for e in c.effects if e.kind != "removal"]
        c.effects.append(Effect("etb", "removal", {"mode": "exile", "what": "creature"}))
        c.gear = None
        return
    G = {"kind": "eq" if is_eq else "aura", "pt": [0, 0], "scale": [], "kw": set(), "kw_leg": set(),
         "lose_kw": set(), "equip": [], "hit": [], "atk": [], "flags": set()}
    host = "equipped creature" if is_eq else "enchanted creature"
    for raw in text.split("\n"):
        line = re.sub(r"\([^)]*\)", "", raw).strip()
        l = line.lower().replace("−", "-")
        if not l:
            continue
        lh = l.replace(host, "HOST")
        # equip costs (and reconfigure, and Cranial Plating's instant re-attach)
        m = re.match(r"^(equip|reconfigure)\b(.*)$", l)
        if m:
            rest = m.group(2)
            orig = line[len(m.group(1)):]  # original case: {B}{B} stays colored
            cond = re.split(r"[{—]", rest)[0].strip().rstrip("-").strip() or None
            if cond:
                cond = {"legendary creature": "legendary", "commander": "commander", "hero": "hero",
                        "wizard": "wizard", "worthy": "worthy", "dwarf": "dwarf"}.get(cond, cond)
            body = rest.split(".")[0]
            ob = orig.split(".")[0]
            life = re.search(r"pay (\d+) life", body)
            G["equip"].append((parse_cost(ob[ob.find("{"):] if "{" in ob else ""), cond,
                               int(life.group(1)) if life else 0))
            if "less to activate for each other equipment" in l:
                G["flags"].add("plate")
            continue
        if re.match(r"^\{[^}]+\}(\{[^}]+\})*: attach this equipment to target creature you control", l):
            G["equip"].append((parse_cost(line.split(":")[0]), None, 0))
            continue
        if l.startswith("living weapon"):
            G["germ"] = ("Phyrexian Germ", 0, 0)
            continue
        if l.startswith("for mirrodin"):
            G["germ"] = ("Rebel", 2, 2)
            continue
        # stats
        for m in ([] if ("until end of turn" in l or l.startswith("•")) else re.finditer(r"HOST (?:has [^.]*? and )?gets " + SIGN + "/" + SIGN + r"( for each ([^.,]*))?", lh)):
            p_, t_ = _n(m.group(1)), _n(m.group(2))
            if m.group(3):
                what = next((k for phrase, k in FOR_EACH if m.group(4).startswith(phrase)), None)
                if what:
                    G["scale"].append((what, p_, t_))
            else:
                G["pt"][0] += p_
                G["pt"][1] += t_
        if re.search(r"HOST gets \+x/\+x, where x is the greatest mana value among your commanders", lh):
            G["scale"].append(("cmdr_mv", 1, 1))
        m = re.search(r"has base power and toughness (\d+)/(\d+)", lh)
        if m:
            G["base"] = (int(m.group(1)), int(m.group(2)))
        if lh.startswith("HOST") or lh.startswith("as long as HOST") or " and HOST" in lh:
            seg = lh.split('"')[0]
            got = set()
            for part in re.findall(r"(?:has|have) ([^.\"]*)", seg):
                for k in kws:
                    if re.search(r"\b" + k + r"\b", part):
                        got.add(k)
                if "can't be blocked" in part:
                    got.add("unblockable")
                if "landwalk" in part:
                    got.add("unblockable")
            if "can't be blocked" in seg and "can't be blocked by" not in seg:
                got.add("unblockable")
            if "loses flying" in seg:
                G["lose_kw"].add("flying")
            if lh.startswith("as long as HOST is legendary"):
                G["kw_leg"] |= got
            else:
                G["kw"] |= got
            q = lh.split('"')[1] if '"' in lh else ""
            if "deals combat damage to a player" in q:
                G["hit"].append(("loot", 1, 1) if "discard" in q else ("draw", 1))
            if "attacks, you gain" in q:
                G["atk"].append(("gain", int(re.search(r"gain (\d+)", q).group(1))))
            if "double the number of +1/+1 counters" in q:
                G["atk"].append(("levelup",))
        if lh.startswith("double all damage HOST would deal"):
            G["flags"].add("double")
        # entering
        if re.search(r"^(when|whenever) [^,]*enters", l):
            if re.search(r"create (a|an) (\d+)/(\d+) [^.]*creature token,? (then |and )?attach", l):
                m = re.search(r"create (a|an) (\d+)/(\d+) ([^.]*?)creature token", l)
                G["germ"] = (m.group(4).split()[-1].title() if m.group(4).split() else "Token", int(m.group(2)), int(m.group(3)))
            elif "amass" in l and "attach" in l:
                G["germ"] = ("Army", 1, 1)
            elif re.search(r"attach (it|this equipment|\w+) to (up to one )?target (legendary )?(creature|dwarf)", l) or \
                    re.search(r"attach \w+ to up to one target creature", l):
                G["auto"] = "legendary" if "target legendary" in l else "dwarf" if "target dwarf" in l else "any"
            elif "draw a card for each equipment you control" in l:
                G["flags"].add("steel_draw")
            m = re.search(r"deals (\d+) damage to up to one target creature", l)
            if m:
                from cards import Effect
                c.effects.append(Effect("etb", "removal", {"mode": "damage", "what": "creature", "dmg": int(m.group(1))}))
        if re.search(r"whenever .* or another equipment you control enters, you may attach that equipment", l):
            G["flags"].add("nazahn")
        if re.search(r"whenever a creature you control enters, you may attach this equipment to it", l):
            G["flags"].add("follow")
        if re.search(r"whenever a legendary creature you control enters, you may attach this equipment to it", l):
            G["flags"].add("follow_leg")
        if re.search(r"can be attached only to a legendary creature", l):
            G["only"] = "legendary"
        if re.search(r"can be attached only to a creature with power 3 or greater", l):
            G["only"] = "power3"
        # triggers
        if lh.startswith("whenever HOST deals combat damage to a player"):
            if "draw two cards" in l and "discard" in l:
                G["hit"].append(("loot", 2, 1))
            elif "connives" in l:
                G["hit"].append(("connive",))
            elif "copy of this equipment" in l:
                G["hit"].append(("copy",))
            elif "destroy up to one target planeswalker and up to one target artifact" in l:
                G["hit"].append(("art",))
            else:
                m = re.search(r"deals (\d+) damage to any target", l)
                if m:
                    G["hit"].append(("dmg", int(m.group(1))))
                if re.search(r"draw (a|one) card", l):
                    G["hit"].append(("draw", 1))
        if lh.startswith("whenever HOST deals combat damage,") and "charge counter" in l:
            G["flags"].add("jitte")
        if lh.startswith("whenever HOST attacks"):
            if "first combat phase" in l:
                G["flags"].add("genji")
            elif "search your library for a basic land" in l:
                G["atk"].append(("ramp",))
            elif "destroy target permanent" in l:
                G["atk"].append(("destroy",))
            elif "spirit creature tokens" in l:
                G["atk"].append(("spirits",))
            elif "stun counter" in l:
                G["atk"].append(("mjolnir",))
            elif "tap target creature" in l or "tap up to one target creature" in l:
                G["atk"].append(("tap",))
        if lh.startswith("whenever HOST dies"):
            m = re.search(r"draw (two|three|a) cards?", l)
            G["dies_draw"] = {"two": 2, "three": 3, "a": 1}[m.group(1)] if m else 0
        if lh.startswith("if HOST would be dealt damage, prevent that damage"):
            G["flags"].add("habit")
        if "creatures that share a color with HOST get +1/+1" in lh:
            G["flags"].add("banner")
        if "token that's a copy of HOST" in lh:
            G["flags"].add("helm")
        if "that player loses the game" in l and "deals combat damage to a player" in l:
            G["flags"].add("vorpal")
        if lh.startswith("when HOST dies, return this card to its owner's hand"):
            G["flags"].add("return_hand")
        if lh.startswith("when this aura enters, put a +1/+1 counter on HOST"):
            G["flags"].add("levelup")
    if not is_eq:
        G["equip"] = []
    # the equipment's own triggers are run by the engine through gear; drop the parser's copies
    c.effects = [e for e in c.effects if e.trigger == "etb"
                 and not (e.trigger == "etb" and e.kind == "tokens" and G.get("germ"))
                 and not (e.trigger == "etb" and e.kind == "draw" and "steel_draw" in G["flags"])]
    c.gear = G


# ---------------- engine side ----------------

def gear_of(x):
    return x.card.gear if getattr(x.card, "gear", None) else None


def _count(host, what):
    p = host.ctrl
    if what == "artifact":
        return sum("Artifact" in y.card.types for y in p.bf)
    if what == "artench":
        return sum(bool({"Artifact", "Enchantment"} & y.card.types) for y in p.bf)
    if what == "equipment":
        return sum("Equipment" in y.card.subtypes for y in p.bf)
    if what == "land":
        return sum(y.card.land for y in p.bf)
    if what == "swamp":
        return sum("Swamp" in y.card.subtypes for y in p.bf)
    if what == "color":
        return len({k for y in p.bf for k in "WUBRG" if y.card.cost.get(k)})
    if what == "isgy":
        return sum(bool({"Instant", "Sorcery"} & c.types) for c in p.gy)
    if what == "attached":
        return len(host.gear)
    if what == "cmdr_mv":
        return max((c.cmc for c in p.cmdrs), default=0)
    return 0


def mods(host, only=None):
    """(dp, dt, base) the attached gear gives host (or just `only`)."""
    dp = dt = 0
    base = None
    for eq in ([only] if only is not None else host.gear):
        G = gear_of(eq)
        if not G:
            continue
        dp += G["pt"][0] + eq.counters  # hone counters on Equipment are +1/+0
        dt += G["pt"][1]
        for what, mp, mt in G["scale"]:
            k = _count(host, what)
            dp += mp * k
            dt += mt * k
        if G.get("base"):
            base = G["base"]
    if only is None:
        for fn in host.ctrl.flags.get("gear_bonus", {}).values():
            a, b = fn(host)
            dp += a
            dt += b
    return dp, dt, base


def granted(host, eq):
    G = gear_of(eq)
    if not G:
        return set()
    out = set(G["kw"])
    if host.card.legendary or host.tags.get("legendary"):
        out |= G["kw_leg"]
    return out


def refresh_kw(host):
    """Recompute keywords from attachments: keep what the host had on its own."""
    old = host.tags.get("gkw", set())
    own = host.kw - old
    new, lose = set(), set()
    for eq in host.gear:
        new |= granted(host, eq)
        G = gear_of(eq)
        if G:
            lose |= G["lose_kw"]
    host.kw = (own | new) - lose
    host.tags["gkw"] = new - own
    if "haste" in host.kw:
        host.sick = False


def legal(host, eq):
    G = gear_of(eq)
    if not host.creature or host.ctrl is not eq.ctrl:
        return False
    if G.get("only") == "legendary" and not host.card.legendary:
        return False
    if G.get("only") == "power3" and host.P < 3:
        return False
    return True


def attach(g, eq, host):
    if eq.on is host:
        return
    detach(g, eq)
    eq.on = host
    host.gear.append(eq)
    G = gear_of(eq)
    if G and "banner" in G["flags"] and host.card.legendary:
        host.ctrl.anthem[0] += 1
        host.ctrl.anthem[1] += 1
        eq.tags["banner_on"] = True
    if G and "levelup" in G["flags"]:
        host.counters += 1
    refresh_kw(host)
    g.log(f"{eq.ctrl}: {eq.name} -> {host}")


def detach(g, eq):
    h = eq.on
    if h is None:
        return
    eq.on = None
    if eq in h.gear:
        h.gear.remove(eq)
    if eq.tags.pop("banner_on", False):
        h.ctrl.anthem[0] -= 1
        h.ctrl.anthem[1] -= 1
    refresh_kw(h)


def equip_cost(g, p, eq, host):
    """Cheapest (cost, life) to equip eq onto host, or None."""
    G = gear_of(eq)
    best = None
    for cost, cond, life in G["equip"]:
        if cond == "legendary" and not host.card.legendary:
            continue
        if cond == "commander" and not host.is_commander:
            continue
        if cond in ("hero", "wizard", "dwarf") and cond.title() not in host.card.subtypes:
            continue
        if cond == "worthy" and not (host.card.legendary and ({"R", "W"} & set(c for c in "RW" if host.card.cost.get(c)))):
            continue
        cost = dict(cost)
        if "plate" in G["flags"]:
            others = sum("Equipment" in y.card.subtypes for y in p.bf if y is not eq)
            cost["gen"] = max(0, cost["gen"] - others)
        for fn in p.flags.get("equip_cost", {}).values():
            cost = fn(g, p, eq, host, cost)
        tot = cost["gen"] + sum(v for k, v in cost.items() if k in "WUBRG")
        if best is None or (tot, life) < best[2]:
            best = (cost, life, (tot, life))
    return best and best[:2]


def value(g, p, eq, host):
    """How much attaching eq to host is worth this turn (AI)."""
    G = gear_of(eq)
    dp, dt, base = mods(host, only=eq)
    if base:
        dp += base[0] - host.power
        dt += base[1] - host.tough
    if "double" in G["flags"]:
        dp += host.P
    kws = granted(host, eq) - host.kw
    ready = not host.sick or "haste" in host.kw or "haste" in kws
    evasive = bool({"flying", "unblockable", "menace"} & (host.kw | kws))
    P = host.P + dp
    v = dp * (1.0 if ready else 0.4) + dt * 0.35
    for k in kws:
        w = KV_BASE.get(k, 0.3)
        if k == "flying":
            w += P * 0.3
        elif k == "unblockable":
            w += P * 0.5
        elif k == "trample":
            w += P * 0.15
        elif k == "double strike":
            w = P * 0.8
        elif k == "lifelink":
            w = P * 0.2
        elif k == "haste":
            w = 3.0 if host.sick and g.phase == "main1" else 0.2
        elif k in ("hexproof", "shroud", "indestructible") and host.is_commander:
            w += 3
        v += w
    trig = len(G["hit"]) * 2.0 + len(G["atk"]) * 1.5 + ("genji" in G["flags"]) * P * 0.6 + ("helm" in G["flags"]) * 3 \
        + ("jitte" in G["flags"]) * 3 + ("vorpal" in G["flags"]) * 2
    v += trig * (1.5 if evasive else 1.0) * (1.0 if ready else 0.3)
    if host.is_commander:
        v += 0.5
    if "defender" in host.kw or host.tags.get("cant_attack"):
        v *= 0.3
    if host.tags.get("germ"):
        v *= 0.5  # leaves a germ to die
    v += host.tags.get("gear_pref", 0)
    if G.get("dies_draw") and host.T + dt <= 0 and not host.is_commander:
        v = G["dies_draw"] * 2.0 - g.threat(host) * 0.4  # Skullclamp an X/1: draw two
    return v


def best_host(g, p, eq, hosts=None):
    cands = [h for h in (hosts if hosts is not None else p.creatures()) if legal(h, eq)]
    if not cands:
        return None
    return max(cands, key=lambda h: value(g, p, eq, h))


def on_enter(g, p, x):
    """Called by Game.enter after a non-land permanent's ETB effects."""
    G = gear_of(x)
    if G:
        if G.get("germ"):
            name, pw, tg = G["germ"]
            tok = g.token(p, name, pw, tg)[0]
            tok.tags["germ"] = pw == 0
            attach(g, x, tok)
        elif G["kind"] == "aura":
            h = best_host(g, p, x)
            if h is None:
                g.leave(x, "gy")
                return
            attach(g, x, h)
        elif G.get("auto"):
            hosts = [h for h in p.creatures() if G["auto"] == "any" or (G["auto"] == "legendary" and h.card.legendary)
                     or (G["auto"] == "dwarf" and "Dwarf" in h.card.subtypes)]
            h = best_host(g, p, x, hosts)
            if h:
                attach(g, x, h)
        elif any("nazahn" in (gear_of(y) or {}).get("flags", ()) for y in p.bf):
            h = best_host(g, p, x)
            if h:
                attach(g, x, h)
        if "steel_draw" in G["flags"]:
            g.draw(p, sum("Equipment" in y.card.subtypes for y in p.bf))
        if G["kind"] == "eq":
            for y in list(p.bf):
                f = g.hook(y.name, "gear_enter")
                if f and y in p.bf:
                    f(g, p, y, x)
    if x.creature:
        for y in list(p.bf):
            Gy = gear_of(y)
            if not Gy or Gy["kind"] != "eq" or y.on is x:
                continue
            fl = Gy["flags"]
            if ("follow" in fl or ("follow_leg" in fl and x.card.legendary)) and legal(x, y):
                cur = y.on
                if cur is None or value(g, p, y, x) > value(g, p, y, cur) + 0.5:
                    attach(g, y, x)


def on_leave(g, x, to):
    """Called by Game.leave right after x left the battlefield."""
    p = x.ctrl
    if x.on is not None:
        detach(g, x)
    for eq in list(x.gear):
        G = gear_of(eq)
        detach(g, eq)
        if G and G["kind"] == "aura":
            g.leave(eq, "hand" if ("return_hand" in G["flags"] and to == "gy") else "gy")
        elif G and to == "gy" and x.creature and G.get("dies_draw"):
            g.draw(p, G["dies_draw"])
    x.gear = []


def equip_phase(g, p):
    """Sorcery-speed equips before combat: best value per unattached Equipment, cheapest first when tied."""
    for _ in range(10):
        if p.lost or g.winner:
            return
        budget = p.mana_available() - g.reserve(p)
        best = None
        for eq in p.bf:
            G = gear_of(eq)
            if not G or G["kind"] != "eq" or eq.creature or not G["equip"]:
                continue
            if eq.on is not None and eq.on in p.bf and not (eq.on.sick and "haste" not in eq.on.kw):
                continue
            for h in p.creatures():
                if h is eq.on or not legal(h, eq):
                    continue
                ec = equip_cost(g, p, eq, h)
                if not ec:
                    continue
                cost, life = ec
                tot = cost["gen"] + sum(v for k, v in cost.items() if k in "WUBRG")
                if tot > budget or (life and p.life - life < 12) or not p.can_pay(cost):
                    continue
                v = value(g, p, eq, h) - (value(g, p, eq, eq.on) if eq.on is not None else 0)
                v -= tot * 0.15
                if v >= 1.5 and (best is None or v > best[0]):
                    best = (v, eq, h, cost, life)
        if not best:
            return
        _, eq, h, cost, life = best
        p.pay(cost)
        if life:
            g.lose_life(p, life)
        for fn in list(p.flags.get("on_equip", {}).values()):
            fn(g, p, eq, h)
        attach(g, eq, h)
        g.check()


def combat_start(g, p):
    for h in list(p.creatures()):
        for eq in list(h.gear):
            G = gear_of(eq)
            if G and "helm" in G["flags"] and h in p.bf:
                t = g.enter(p, h.card, token=True)
                t.sick = False
                t.kw.add("haste")
                t.tags["legendary"] = False
                g.log(f"{p}: Helm of the Host copies {h}")


def _tap_best_blocker(g, p, y):
    t = y.tags.get("atk_target")
    o = t if t is not None and not hasattr(t, "card") else (t.ctrl if t is not None else None)
    if o is None:
        return None
    bl = [b for b in o.creatures() if not b.tapped]
    if not bl:
        return None
    b = max(bl, key=lambda b: b.P + b.T * 0.5)
    b.tapped = True
    return b


def on_attack(g, p, y):
    for eq in list(y.gear):
        G = gear_of(eq)
        if not G:
            continue
        for a in G["atk"]:
            k = a[0]
            if k == "ramp":
                from cards import Effect
                g.effect(p, Effect("attack", "ramp", {"n": 1, "tapped": True}), eq)
            elif k == "destroy":
                g.do_removal(p, {"mode": "destroy", "what": "nonland permanent"})
            elif k == "tap":
                _tap_best_blocker(g, p, y)
            elif k == "mjolnir":
                b = _tap_best_blocker(g, p, y)
                if b is not None:
                    b.tags["stun"] = True
                for o in p.opponents():
                    n = sum(z.tapped for z in o.creatures())
                    if n:
                        g.lose_life(o, n)
            elif k == "spirits":
                toks = g.token(p, "Spirit", 1, 1, {"flying"}, 2, tapped=True)
                if y.card.legendary and y.tags.get("atk_target") is not None:
                    for t in toks:
                        g.join_attack(t, y.tags["atk_target"])
            elif k == "gain":
                g.gain(p, a[1])
            elif k == "levelup":
                y.counters *= 2
                if y.P >= 10:
                    g.draw(p)
        if "genji" in G["flags"] and not p.flags.get("_genji") == g.round:
            p.flags["_genji"] = g.round
            y.tapped = False
            g.extra_combats += 1
        if p.lost or g.winner:
            return


def on_hit(g, p, y, o, n):
    for eq in list(y.gear):
        G = gear_of(eq)
        if not G:
            continue
        if "vorpal" in G["flags"] and eq.tags.get("vorpal_on") == g.round:
            g.lose(o, f"Vorpal Sword ({p})")
            g.check()
            return
        for h in G["hit"]:
            k = h[0]
            if k == "draw":
                g.draw(p, h[1])
            elif k == "loot":
                g.draw(p, h[1])
                g.discard(p, g.choose_discard(p, h[2]))
            elif k == "connive":
                g.draw(p, n)
                d = g.choose_discard(p, n)
                y.counters += sum(not c.land for c in d)
                g.discard(p, d)
            elif k == "dmg":
                cand = [z for z in o.creatures() if z.T - z.dmg <= h[1] and "hexproof" not in z.kw and "shroud" not in z.kw]
                if cand:
                    z = max(cand, key=g.threat)
                    g.damage(z, h[1])
                else:
                    g.lose_life(o, h[1])
            elif k == "art":
                g.do_removal(p, {"mode": "destroy", "what": "artifact"})
            elif k == "copy":
                g.enter(p, eq.card, token=True)
        if p.lost or g.winner:
            return


def on_deal(g, src, dst, n):
    if n <= 0 or g.phase != "combat":
        return
    for eq in src.gear:
        G = gear_of(eq)
        if G and "jitte" in G["flags"]:
            eq.counters_j = getattr(eq, "counters_j", 0) + 2


def jitte_main(g, p):
    """Spend Jitte counters to kill small creatures (the -1/-1 mode)."""
    for eq in p.bf:
        n = getattr(eq, "counters_j", 0)
        while n > 0:
            cands = [z for o in p.opponents() for z in o.creatures() if 0 < z.T - z.dmg <= n and not z.indestructible]
            if not cands:
                break
            z = max(cands, key=g.threat)
            if g.threat(z) < 2.5:
                break
            need = z.T - z.dmg
            n -= need
            z.eot_pump = (z.eot_pump[0] - need, z.eot_pump[1] - need)
            g.log(f"{p}: Jitte kills {z}")
            g.check()
        eq.counters_j = n


def prevent(g, y, n):
    """Panther Habit: damage becomes +1/+1 counters. Returns the damage that still gets through."""
    for eq in y.gear:
        G = gear_of(eq)
        if G and "habit" in G["flags"]:
            y.counters += n
            return 0
    return n


def want(g, p, c):
    G = getattr(c, "gear", None)
    if not G:
        return None
    if G["kind"] == "aura" and not p.creatures():
        return -1
    if G["kind"] == "eq" and not G.get("germ") and not p.creatures() and not G.get("auto"):
        return 2.0 + c.cmc * 0.3
    return None


def card_value(c):
    """Rough worth of a gear card in a library (what a tutor fetches)."""
    G = getattr(c, "gear", None)
    if not G:
        return 0
    v = G["pt"][0] + G["pt"][1] * 0.4 + sum(KV_BASE.get(k, 0.3) for k in G["kw"] | G["kw_leg"])
    v += 3 * len(G["scale"]) + 2 * len(G["hit"]) + 1.5 * len(G["atk"]) + 3 * len(G["flags"] & {"genji", "helm", "jitte", "vorpal"})
    v += 3 if G.get("base") else 0
    v += 1.5 if G.get("germ") or G.get("auto") else 0
    cheapest = min((e[0]["gen"] + sum(n for k, n in e[0].items() if k in "WUBRG") for e in G["equip"]), default=0)
    return v - 0.3 * (c.cmc + cheapest)
