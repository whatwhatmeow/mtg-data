"""Transforming heroes, for every deck: "{cost}: Transform <name>. Activate only as a sorcery."

Every such card in the card data gets an activate hook (unless a deck module already wrote one, like Bruce
Banner's): the AI transforms it in a main phase when it can pay without dipping into mana held for instants.
The permanent becomes the back face (stats, keywords, parsed text, hooks keyed by the back face's name); it goes
back to its front face when it leaves the battlefield (engine.leave), and blinking it returns the front face.

Also the shared "mana only for abilities" pool (Karolina Dean, Shang-Chi), used by transforms and power-ups.
"""
import re

from engine import HOOKS
from cards import db, back_card
import gear as GEAR

H = HOOKS
TRANSFORM = {}  # front name -> cost


def _scan():
    from cards import parse_cost
    for key, r in db().cards.items():
        if " // " not in r["type_line"] or key != r["name"].split(" // ")[0]:
            continue
        front = key
        text = (r["oracle_text"] or "").split(" // ")[0]
        m = re.search(r"^((?:\{[^}]+\})+): Transform " + re.escape(front) + r"\. Activate only as a sorcery", text, re.M)
        if m:
            TRANSFORM[front] = parse_cost(m.group(1))


def act_pool(g, p):
    """Mana usable only for activated abilities this turn: Karolina Dean's WUBRG, untapped Shang-Chi's two."""
    k = p.flags.get("act_pool")
    n = k[1] if k and k[0] == (g.round, id(g.active)) else 0
    n += 2 * sum(1 for y in p.bf if y.name == "Shang-Chi, Master of Kung Fu" and not y.tapped)
    return n


def pay_act(g, p, cost, keep_reserve=True):
    """Pay an activated ability's cost, using the ability-only pool first. True if paid."""
    tot = cost.get("gen", 0) + sum(v for k, v in cost.items() if k in "WUBRG")
    pool = act_pool(g, p)
    use = min(pool, tot)
    rest = dict(cost)
    left = use
    for k in "WUBRG":  # the pool's mana is any color: cover colored pips first
        while left and rest.get(k):
            rest[k] -= 1
            left -= 1
    rest["gen"] = max(0, rest.get("gen", 0) - left)
    need = rest["gen"] + sum(v for k, v in rest.items() if k in "WUBRG")
    if not p.can_pay(rest):
        return False
    if keep_reserve and p.mana_available() - need < g.reserve(p):
        return False
    p.pay(rest)
    k = p.flags.get("act_pool")
    kar = k[1] if k and k[0] == (g.round, id(g.active)) else 0
    from_kar = min(kar, use)
    if kar:
        p.flags["act_pool"] = ((g.round, id(g.active)), kar - from_kar)
    use -= from_kar
    for y in p.bf:
        if use <= 0:
            break
        if y.name == "Shang-Chi, Master of Kung Fu" and not y.tapped:
            y.tapped = True
            use -= 2
    return True


def transform(g, p, x):
    b = back_card(x.card.name, p.ident)
    if b is None or x.tags.get("front") is not None:
        return False
    front = x.card
    for e in front.effects:
        if e.trigger == "static" and e.kind == "anthem":
            p.anthem[0] -= e.p["p"]
            p.anthem[1] -= e.p["t"]
    x.tags["front"] = front
    x.card, x.name = b, b.name
    x.power, x.tough = b.power, b.toughness
    x.kw = set(b.kw)
    x.tags["gkw"] = set()
    GEAR.refresh_kw(x)
    if "haste" in x.kw:
        x.sick = False
    for e in b.effects:
        if e.trigger == "static" and e.kind == "anthem":
            p.anthem[0] += e.p["p"]
            p.anthem[1] += e.p["t"]
    f = g.hook(b.name, "static")
    if f:
        f(g, p, x)
    f = g.hook(b.name, "transformed")
    if f:
        f(g, p, x)
    g.log(f"{p} transforms {front.name} into {b.name}")
    return True


def flip_activate(g, p, y):
    if y.tags.get("front") is not None or g.phase not in ("main1", "main2"):
        return False
    cost = TRANSFORM.get(y.card.name)
    if cost is None or back_card(y.card.name, p.ident) is None:
        return False
    if not pay_act(g, p, cost):
        return False
    return transform(g, p, y)


_scan()
for n in TRANSFORM:
    d = H.setdefault(n, {})
    d.setdefault("activate", flip_activate)
