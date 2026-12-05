"""Arena runner.

    python run.py one <deckA> <deckB> [<deckC> <deckD>] [seed]   one logged game (deck = vault id, or id@version)
    python run.py field <deck> [n] [--pods|--1v1]                 one deck (or deck@version) vs the rest of the vault
    python run.py compare <deck> <verA> <verB> ... [n]            versions of one deck vs the same field, same seeds
    python run.py pods [n]                                        random 4-player pods across the whole vault
    python run.py 1v1 [n]                                         every pairing, n games each
Deck ids are vault ids from decks/. A version is the label or id of a saved vault version; 'main' = the main list.
"""
import glob, json, os, random, sys

if os.environ.get("PYTHONHASHSEED") != "0":  # repeatable runs: set ordering must not vary between runs
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)
from collections import defaultdict
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import engine  # noqa: E402
from common import load_deck  # noqa: E402
from modules import load_all  # noqa: E402

load_all()
DECKS = os.path.join(HERE, "..", "..", "decks")
SKIP = set()  # decks left out of the field


def all_ids():
    return sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(DECKS, "*.json"))
                  if not os.path.basename(f).startswith("_"))


def deck(spec):
    """'jace-multiverse-reforged' or 'jace-multiverse-reforged@Top 14 swaps' -> engine deck tuple"""
    did, _, ver = spec.partition("@")
    d = json.load(open(os.path.join(DECKS, did + ".json"), encoding="utf-8"))
    d = d.get("data", d)
    cards, cmdrs = load_deck(did, ver if ver and ver != "main" else None)
    ident = "".join(c for c in "WUBRG" if c in "".join(d.get("colors") or [])) or "WUBRG"
    return (spec, cards, cmdrs, ident)


def game(args):
    specs, seed = args
    g = engine.Game([deck(s) for s in specs], seed=seed)
    try:
        w, r = g.play()
    except Exception as ex:  # a crash counts as no result, and is reported
        return None, 0, repr(ex)[:200]
    return (w.name if w else None), r, None


def run_many(jobs):
    with Pool() as p:
        return p.map(game, jobs, chunksize=8)


def field(target, n=2000, size=4, seed0=7, field_ids=None):
    """target vs random opponents from the vault; returns win rate, avg win round, crashes"""
    base = target.partition("@")[0]
    pool = [i for i in (field_ids or all_ids()) if i != base and i not in SKIP]
    rng = random.Random(seed0)
    jobs = [([target] + rng.sample(pool, size - 1), seed0 * 100003 + k) for k in range(n)]
    res = run_many(jobs)
    return summarize(target, jobs, res)


def summarize(target, jobs, res):
    wins = [r for w, r, e in res if w == target]
    crashes = [e for w, r, e in res if e]
    timeouts = sum(1 for w, r, e in res if w is None and not e)
    vs = defaultdict(lambda: [0, 0])
    for (specs, _), (w, r, e) in zip(jobs, res):
        for s in specs[1:]:
            vs[s][1] += 1
            if w == target:
                vs[s][0] += 1
    return dict(deck=target, games=len(res), win=len(wins) / len(res), avg_round=(sum(wins) / len(wins)) if wins else None,
                timeouts=timeouts, crashes=len(crashes), crash_examples=crashes[:3],
                vs={k: v[0] / v[1] for k, v in vs.items() if v[1]})


def show(s):
    fair = 1 / 4
    print(f"{s['deck']:48s} win {100*s['win']:5.1f}%  (fair share {100*fair:.0f}%)  avg win round "
          f"{s['avg_round'] and round(s['avg_round'],1)}  timeouts {s['timeouts']}  crashes {s['crashes']}")
    for e in s["crash_examples"]:
        print("   crash:", e)


if __name__ == "__main__":
    a = sys.argv[1:]
    mode = a[0] if a else "help"
    if mode == "one":
        specs = [x for x in a[1:] if not x.isdigit()]
        seed = int(next((x for x in a[1:] if x.isdigit()), 1))
        g = engine.Game([deck(s) for s in specs], seed=seed, log=True)
        w, r = g.play()
        print("\n".join(g.lines))
        print("WINNER", w, "round", r)
    elif mode == "field":
        n = int(a[2]) if len(a) > 2 else 2000
        size = 2 if "--1v1" in a else 4
        show(field(a[1], n, size))
    elif mode == "compare":
        base = a[1]
        vers = [x for x in a[2:] if not x.isdigit()] or ["main"]
        n = int(next((x for x in a[2:] if x.isdigit()), 2000))
        for v in vers:
            show(field(f"{base}@{v}" if v != "main" else base, n))
    elif mode == "pods":
        n = int(a[1]) if len(a) > 1 else 4000
        ids = [i for i in all_ids() if i not in SKIP]
        rng = random.Random(11)
        jobs = [(rng.sample(ids, 4), k) for k in range(n)]
        res = run_many(jobs)
        tally = defaultdict(lambda: [0, 0])
        for (specs, _), (w, r, e) in zip(jobs, res):
            for s in specs:
                tally[s][1] += 1
            if w:
                tally[w][0] += 1
        for k, (w, t) in sorted(tally.items(), key=lambda kv: -kv[1][0] / kv[1][1]):
            print(f"{k:34s} {100*w/t:5.1f}%  ({t} pods)")
        print("crashes", sum(1 for x in res if x[2]), "timeouts", sum(1 for x in res if not x[0] and not x[2]))
    elif mode == "1v1":
        n = int(a[1]) if len(a) > 1 else 50
        ids = [i for i in all_ids() if i not in SKIP]
        jobs = [([x, y], k) for i, x in enumerate(ids) for y in ids[i + 1:] for k in range(n)]
        res = run_many(jobs)
        tally = defaultdict(lambda: [0, 0])
        for (specs, _), (w, r, e) in zip(jobs, res):
            for s in specs:
                tally[s][1] += 1
            if w:
                tally[w][0] += 1
        for k, (w, t) in sorted(tally.items(), key=lambda kv: -kv[1][0] / kv[1][1]):
            print(f"{k:34s} {100*w/t:5.1f}%")
    else:
        print(__doc__)
