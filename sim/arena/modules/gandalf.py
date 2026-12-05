"""Gandalf the Grey (vault: gandalf-the-grey, the middle kid's Izzet Wizards spellslinger deck).

Gandalf the Grey: each instant/sorcery you cast picks a mode not yet chosen by this Gandalf: 3 damage to each
opponent first, then copy the spell (if it does something worth copying) or untap a land (+1 mana), then the
other; the fourth trigger puts Gandalf on top of the library, which as a commander sends him to the command
zone to be recast with fresh modes.

Spellslinger payoffs for every deck (scanned from Oracle text, so any card with these words works):
prowess (+1/+1 until end of turn per noncreature spell), magecraft draw (Archmage Emeritus), Electrostatic
Infantry, Wee Dragonauts, Balmor, Ral Storm Conduit's ping, Saruman's Orc Army on the second spell, Goblin
Electromancer's discount, Azami tapping Wizards to draw, Mysidian Elder's pinging Wizard token, Archaeomancer,
Cyclone Summoner (bounces everything but Wizards, Giants and lands), Grapeshot with storm, Molten Duplication,
Uncovered Clues, Sudden Setback, Melek (instants/sorceries on top are castable: one extra card a turn, copied).
Not modelled: Glamdring, Wizard's Staff, Tomik's +1, Hex Magic, Samut's split second, Najal, Renet.
"""
import re

from engine import HOOKS
from modules.jace import strip
from cards import db, Effect

H = HOOKS


def reg(name, **kw):
    d = H.setdefault(name, {})
    for k, v in kw.items():
        d.setdefault(k, v)


def instsorc(c):
    return bool({"Instant", "Sorcery"} & c.types)


def is_wizard(y):
    return "Wizard" in y.card.subtypes or "changeling" in y.card.text.lower()


# ---------------- Gandalf the Grey ----------------
def copy_spell(g, p, c):
    """Resolve c's effect once more (a copy)."""
    f = H.get(c.name, {}).get("cast")
    n = len(p.gy)
    if f:
        f(g, p, c, 0)
        del p.gy[n:]
    else:
        for e in c.effects:
            if e.trigger == "cast":
                g.effect(p, e, None, 0)
    g.log(f"{p} copies {c.name}")


def worth_copying(c):
    kinds = {e.kind for e in c.effects if e.trigger == "cast"}
    return bool(kinds & {"draw", "removal", "drain", "tokens", "treasure", "wipe"}) or c.name in H and "cast" in H[c.name]


def gandalf_spell(g, p, y, c):
    if not instsorc(c):
        return
    used = y.tags.setdefault("modes", set())
    if "dmg" not in used:
        used.add("dmg")
        g.log(f"{p}: Gandalf deals 3 to each opponent")
        for o in p.opponents():
            g.lose_life(o, 3, y)
        g.check()
    elif "copy" not in used and worth_copying(c):
        used.add("copy")
        copy_spell(g, p, c)
    elif "untap" not in used:
        used.add("untap")
        p.mana_bonus += 1
    elif "copy" not in used:
        used.add("copy")
        copy_spell(g, p, c)
    else:
        g.log(f"{p}: Gandalf goes to the top of the library (back to the command zone)")
        g.leave(y, "library")


strip("Gandalf the Grey", "static")
reg("Gandalf the Grey", spellcast=gandalf_spell)


# ---------------- generic spellslinger payoffs ----------------
def prowess(g, p, y, c):
    y.eot_pump = (y.eot_pump[0] + 1, y.eot_pump[1] + 1)


def magecraft_draw(g, p, y, c):
    if instsorc(c):
        g.draw(p, 1)


def counter_on_is(g, p, y, c):
    if instsorc(c):
        y.counters += 1


def dragonauts(g, p, y, c):
    if instsorc(c):
        y.eot_pump = (y.eot_pump[0] + 2, y.eot_pump[1])


def balmor(g, p, y, c):
    if instsorc(c):
        for z in p.creatures():
            z.eot_pump = (z.eot_pump[0] + 1, z.eot_pump[1])
            z.kw.add("trample")


def ral_ping(g, p, y, c):
    if instsorc(c):
        o = g.leader(p) or min(p.opponents(), key=lambda o: o.life, default=None)
        if o:
            g.lose_life(o, 1, y)
            g.check()


def saruman(g, p, y, c):
    if p.spells_this_turn == 2:
        army = next((z for z in p.bf if z.name == "Orc Army"), None)
        if army:
            army.counters += 2
        else:
            g.token(p, "Orc Army", 2, 2)


def electromancer_static(g, p, y):
    p.flags.setdefault("discount", {})[f"elec{id(y)}"] = lambda g, p, c: 1 if instsorc(c) else 0


def electromancer_leaves(g, p, y, to):
    p.flags.get("discount", {}).pop(f"elec{id(y)}", None)


def azami_activate(g, p, y):
    if g.phase != "main2" or g.active is not p:
        return False
    wiz = [z for z in p.creatures() if is_wizard(z) and not z.tapped and z.P <= 2]
    if not wiz:
        return False
    for z in wiz:
        z.tapped = True
    g.draw(p, len(wiz))
    return True


def mysidian_etb(g, p, y):
    g.token(p, "Mysidian Wizard", 0, 1)


def mysidian_token(g, p, y, c):
    for o in p.opponents():
        g.lose_life(o, 1, y)
    g.check()


def archaeomancer(g, p, y):
    cs = [c for c in p.gy if instsorc(c)]
    if cs:
        c = max(cs, key=lambda c: (bool(H.get(c.name, {}).get("cast")) or any(e.kind in ("draw", "removal") for e in c.effects), c.cmc))
        p.gy.remove(c)
        p.hand.append(c)


def cyclone(g, p, y):
    for q in g.alive():
        for z in list(q.bf):
            if z.card.land or z is y or "Giant" in z.card.subtypes or is_wizard(z):
                continue
            g.leave(z, "exile" if z.token else "hand")
    g.log(f"{p}: Cyclone Summoner bounces everything but Wizards, Giants and lands")


def cyclone_want(g, p, c):
    opp = sum(g.threat(z) for o in p.opponents() for z in o.bf if not z.card.land)
    mine = sum(g.threat(z) for z in p.bf if not z.card.land and not is_wizard(z))
    return 8 if opp >= mine + 10 else 2


def grapeshot(g, p, c, x):
    n = p.spells_this_turn
    if not p.opponents():
        return
    o = min(p.opponents(), key=lambda o: o.life)
    g.log(f"{p}: Grapeshot storm {n} at {o}")
    g.lose_life(o, n, None)
    g.check()


def grapeshot_want(g, p, c):
    return 6 if p.spells_this_turn >= 3 else -1


def molten(g, p, c, x):
    cs = p.creatures()
    if cs:
        t = max(cs, key=g.threat)
        tok = g.token(p, t.name, t.power, t.tough, set(t.kw) | {"haste"})
        for z in tok:
            g.delayed.append(lambda z=z: z in z.ctrl.bf and g.leave(z, "exile"))


def uncovered(g, p, c, x):
    top = p.library[:4]
    take = [d for d in top if instsorc(d)][:2]
    for d in take:
        p.library.remove(d)
        p.hand.append(d)


def setback(g, p, c, x):
    g.do_removal(p, {"what": "nonland permanent", "mode": "tuck"})


def melek_upkeep(g, p, y):
    if p.library and instsorc(p.library[0]):
        g.draw(p, 1)  # castable from the top: about one extra spell a turn


reg("Archmage Emeritus", spellcast=magecraft_draw)
strip("Archmage Emeritus", "static")
reg("Electrostatic Infantry", spellcast=counter_on_is)
reg("Wee Dragonauts", spellcast=dragonauts)
reg("Balmor, Battlemage Captain", spellcast=balmor)
strip("Balmor, Battlemage Captain", "spellcast")
reg("Ral, Storm Conduit", spellcast=ral_ping)
reg("Saruman the White", spellcast=saruman)
reg("Goblin Electromancer", static=electromancer_static, leaves=electromancer_leaves)
reg("Azami, Lady of Scrolls", activate=azami_activate)
strip("Azami, Lady of Scrolls", "static")
reg("Mysidian Elder", etb=mysidian_etb)
strip("Mysidian Elder", "etb")
reg("Mysidian Wizard", spellcast=mysidian_token)
reg("Archaeomancer", etb=archaeomancer)
reg("Cyclone Summoner", etb=cyclone, want=cyclone_want)
reg("Grapeshot", cast=grapeshot, want=grapeshot_want)
reg("Molten Duplication", cast=molten)
reg("Uncovered Clues", cast=uncovered)
reg("Sudden Setback", cast=setback)
reg("Melek, Izzet Paragon", upkeep=melek_upkeep)


def _generic():
    for name, r in list(db().cards.items()):
        t = (r.get("oracle_text") or "").split(" // ")[0]
        if "rowess" not in t and "Magecraft" not in t:
            continue
        name = name.split(" // ")[0]
        tl = t.lower()
        if re.search(r"(^|\n)prowess|, prowess|has prowess", tl) and "equipped creature has prowess" not in tl \
                and "enchanted creature" not in tl:
            reg(name, spellcast=prowess)
        if re.search(r"magecraft — whenever you cast or copy an instant or sorcery spell, draw a card", tl):
            reg(name, spellcast=magecraft_draw)


_generic()
