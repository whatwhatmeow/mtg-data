#!/usr/bin/env python3
"""Grade decks against rules/brackets.json (official Commander Brackets, plus Andrew's house calls).

    python tools/bracket_check.py                     # every deck in decks/ (a mirror, can be stale)
    python tools/bracket_check.py namor-merfolk       # one deck and its versions
    python tools/bracket_check.py --live FILE [ids]   # live vault: a db_list of "decks" saved with as_file

Prints the LOWEST bracket the card list allows. It can't judge speed or intent, and it only knows the
two-card combos listed in the rules file, so "2" means "nothing found that forces it higher".
"""
import csv, datetime, glob, gzip, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R = json.load(open(os.path.join(ROOT, "rules", "brackets.json"), encoding="utf-8"))
CAT = {n: k for k, v in R["game_changers"].items() for n in v}
MLD, EDGE = set(R["mass_land_denial"]), set(R["land_denial_judgment_calls"])


def load_cards():
    text, flagged = {}, set()
    with gzip.open(os.path.join(ROOT, "data", "cards.csv.gz"), "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            text.setdefault(r["name"], r["oracle_text"].lower())
            if r["game_changer"] == "1":
                flagged.add(r["name"])
    return text, flagged


def norm(n):
    return n.split(" // ")[0].strip().lower()


def nm(x):
    return x if isinstance(x, str) else x.get("name", "")


def grade(names, text):
    have = {norm(n) for n in names}
    hit = lambda pool: sorted(n for n in pool if norm(n) in have)
    gc, mld = hit(CAT), hit(MLD)
    fast = [n for n in gc if CAT[n] == "permanent_fast_mana"]
    by = {norm(k): v for k, v in text.items()}
    turns = sorted(n for n in names if "extra turn" in by.get(norm(n), ""))
    combos = [" + ".join(p) for p in R["two_card_combos"] if all(norm(c) in have for c in p)]
    why = []
    for b in "12345":
        q, bad = R["brackets"][b], []
        if q["max_game_changers"] is not None and len(gc) > q["max_game_changers"]: bad.append("game changers")
        if q["max_fast_mana"] is not None and len(fast) > q["max_fast_mana"]: bad.append("fast mana")
        if not q["two_card_combos"] and combos: bad.append("combo")
        if not q["multiple_extra_turns"] and len(turns) > 1: bad.append("extra turns")
        if not q["mass_land_denial"] and mld: bad.append("land denial")
        if b != "1" and not bad: break
    if gc: why.append(f"{len(gc)} GC ({', '.join(gc)})")
    if fast: why.append(f"fast mana: {', '.join(fast)}")
    if combos: why.append("combo: " + "; ".join(combos))
    for l in R["loops_needing_more_cards"]:  # shown, but never raises the bracket
        if all(norm(c) in have for c in l["cards"]): why.append(f"FYI loop: {' + '.join(l['cards'])} ({l['note']})")
    if len(turns) > 1: why.append("extra turns: " + ", ".join(turns))
    if mld: why.append("land denial: " + ", ".join(mld))
    if hit(EDGE): why.append("judgment call: " + ", ".join(hit(EDGE)))
    return int(b), why


def main():
    a, live = sys.argv[1:], None
    if "--live" in a:
        i = a.index("--live"); live = a[i + 1]; del a[i:i + 2]
    text, flagged = load_cards()
    known = {norm(n) for n in text}
    missing = [n for n in [*CAT, *MLD, *EDGE, *{c for p in R["two_card_combos"] for c in p}] if norm(n) not in known]
    if missing: print("WARNING, names not in card data:", missing)
    if {norm(n) for n in flagged} != {norm(n) for n in CAT}:
        print("NOTE: card data's Game Changer flags differ from the rules file. Only in data:",
              sorted(n for n in flagged if norm(n) not in {norm(c) for c in CAT}),
              "| only in rules:", sorted(n for n in CAT if norm(n) not in {norm(c) for c in flagged}))
    due = [d for d in R["next_updates"] if R["checked"] < d <= datetime.date.today().isoformat()]
    if due: print(f"STALE RULES: an official update was due {due[-1]}. Read it and update rules/brackets.json first.")
    if live:
        docs = {}
        for line in open(live, encoding="utf-8"):
            o = json.loads(line)
            if "id" in o: docs[o["id"]] = o["data"]
    else:
        docs = {os.path.basename(p)[:-5]: json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(ROOT, "decks", "*.json")) if not os.path.basename(p).startswith("_")}
    for i, d in sorted(docs.items()):
        if a and i not in a: continue
        cmd = d.get("commanders") or []
        cmd = [cmd] if isinstance(cmd, str) else [nm(c) for c in cmd]
        main_list = {nm(c) for c in d["cards"]} | set(cmd)
        for v in [None] + (d.get("variants") or []):
            names = set(main_list)
            if v:
                vc = v.get("commanders") or R["version_commanders"].get(v.get("id"))
                if vc:  # a version can have its own commander
                    names = (names - set(cmd)) | ({vc} if isinstance(vc, str) else {nm(c) for c in vc})
                names = (names - {nm(x) for x in v.get("out") or []}) | {nm(x) for x in v.get("in") or []}
                if vc: names |= {vc} if isinstance(vc, str) else {nm(c) for c in vc}
            b, why = grade(names, text)
            print(f"B{b}  {i}{' / ' + str(v.get('label')) if v else ''}  [vault says: {(v or d).get('bracket')}]" + ("  " + " | ".join(why) if why else ""))
        if i in R["house_calls"]: print("      house: " + R["house_calls"][i])


if __name__ == "__main__":
    main()
