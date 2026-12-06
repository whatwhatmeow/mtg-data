"""Step 3 full vault run: writes JSON results to results/arena/<date>/ for the Vault Arena dashboard and the power map.

    python sim/arena/export.py pods [n]       random 4-player pods, whole vault (main lists)      -> pods.json
    python sim/arena/export.py duels [n]      every pairing, n games each, alternating first seat -> duels.json
    python sim/arena/export.py stier [n]      pods drawn only from the S-tier decks (vault meta/tiers) -> stier.json
    python sim/arena/export.py versions [n]   main + every saved version vs random pods of main lists, same seeds per deck -> versions.json
    python sim/arena/export.py csv            builds arena_decks.csv and arena_matchups.csv from the JSON
"""
import csv, json, os, random, sys
from collections import defaultdict

if os.environ.get("PYTHONHASHSEED") != "0":  # repeatable runs: worker processes inherit the hash seed
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402

DATE = os.environ.get("ARENA_DATE", "2026-12-05")
OUT = os.path.join(HERE, "..", "..", "results", "arena", DATE)
os.makedirs(OUT, exist_ok=True)
S_TIER = ["doctor-doom", "doom-unrivaled", "lawyer-kynaios-tiro", "she-ra", "miles-morales", "thanos-obosh", "cloud", "bruce-banner-hulk"]


def save(name, obj):
    json.dump(obj, open(os.path.join(OUT, name), "w"), indent=1)


def pods(ids, n, seed, name):
    rng = random.Random(seed)
    jobs = [(rng.sample(ids, 4), seed * 1000003 + k) for k in range(n)]
    res = run.run_many(jobs)
    t = defaultdict(lambda: {"games": 0, "wins": 0, "round_sum": 0})
    for (specs, _), (w, r, e) in zip(jobs, res):
        for s in specs:
            t[s]["games"] += 1
        if w:
            t[w]["wins"] += 1
            t[w]["round_sum"] += r
    save(name, {"n": n, "seed": seed, "crashes": sum(1 for x in res if x[2]),
                "timeouts": sum(1 for x in res if not x[0] and not x[2]),
                "crash_examples": [x[2] for x in res if x[2]][:5], "decks": t})


def duels(ids, n):
    jobs = []
    for i, x in enumerate(ids):
        for y in ids[i + 1:]:
            for k in range(n):
                jobs.append(([x, y] if k % 2 == 0 else [y, x], 5000 + k))
    res = run.run_many(jobs)
    m = defaultdict(lambda: [0, 0])  # (a,b) -> [a wins, games]
    for (specs, _), (w, r, e) in zip(jobs, res):
        a, b = sorted(specs)
        m[(a, b)][1] += 1
        if w == a:
            m[(a, b)][0] += 1
        elif w == b:
            m[(b, a)][0] += 1
            m[(b, a)][1] += 0
    out = {}
    for (a, b), (wa, g) in list(m.items()):
        if a < b:
            wb = m.get((b, a), [0, 0])[0]
            out[f"{a}|{b}"] = {"games": g, "a_wins": wa, "b_wins": wb}
    save("duels.json", {"n": n, "crashes": sum(1 for x in res if x[2]),
                        "draws": sum(1 for x in res if not x[0] and not x[2]), "pairs": out})


def stale_outs(d, v):
    """cards a version cuts that the main list doesn't have (the version's diff is out of date)"""
    main = set(c["name"] for c in d["cards"])
    return [o if isinstance(o, str) else o["name"] for o in v.get("out") or []
            if (o if isinstance(o, str) else o["name"]) not in main]


def versions(ids, n):
    path = os.path.join(OUT, "versions.json")
    out = json.load(open(path))["decks"] if os.path.exists(path) else {}  # resumable
    for did in ids:
        d = json.load(open(os.path.join(run.DECKS, did + ".json"), encoding="utf-8"))
        d = d.get("data", d)
        specs = ["main"] + [v.get("label") for v in d.get("variants") or []]
        out.setdefault(did, {})
        for v in specs:
            if v in out[did]:
                continue
            if v != "main":
                bad = stale_outs(d, next(x for x in d["variants"] if x.get("label") == v))
                if bad:
                    out[did][v] = {"skipped": "version cuts cards the main list no longer has", "stale_outs": bad}
                    print(did, v, "SKIPPED stale", flush=True)
                    continue
            s = run.field(did if v == "main" else f"{did}@{v}", n, 4, seed0=7)
            s.pop("vs", None)
            out[did][v] = s
            print(did, v, round(100 * s["win"], 1), flush=True)
        save("versions.json", {"n": n, "decks": out})


def build_csv():
    names = {}
    for did in run.all_ids():
        d = json.load(open(os.path.join(run.DECKS, did + ".json"), encoding="utf-8"))
        d = d.get("data", d)
        names[did] = (d.get("name") or did, d.get("owner") or "")
    P = json.load(open(os.path.join(OUT, "pods.json")))["decks"]
    S = json.load(open(os.path.join(OUT, "stier.json")))["decks"]
    D = json.load(open(os.path.join(OUT, "duels.json")))["pairs"]
    duel = defaultdict(lambda: [0, 0])
    mrows = []
    for k, v in D.items():
        a, b = k.split("|")
        for x, y, wx in ((a, b, v["a_wins"]), (b, a, v["b_wins"])):
            duel[x][0] += wx
            duel[x][1] += v["games"]
            mrows.append({"deck_id": x, "deck": names[x][0], "opponent_id": y, "opponent": names[y][0],
                          "games": v["games"], "win_pct": round(100 * wx / v["games"], 1)})
    rows = []
    for did, p in P.items():
        rows.append({"deck_id": did, "deck": names[did][0], "owner": names[did][1], "pod_games": p["games"],
                     "pod_win_pct": round(100 * p["wins"] / p["games"], 1),
                     "pod_avg_win_round": round(p["round_sum"] / p["wins"], 1) if p["wins"] else "",
                     "duel_win_pct": round(100 * duel[did][0] / duel[did][1], 1),
                     "s_tier_pod_win_pct": round(100 * S[did]["wins"] / S[did]["games"], 1) if did in S else ""})
    rows.sort(key=lambda r: -r["pod_win_pct"])
    for i, r in enumerate(rows):
        r["pod_rank"] = i + 1
    cols = ["deck_id", "deck", "owner", "pod_rank", "pod_games", "pod_win_pct", "pod_avg_win_round", "duel_win_pct", "s_tier_pod_win_pct"]
    with open(os.path.join(OUT, "arena_decks.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    mrows.sort(key=lambda r: (r["deck_id"], r["opponent_id"]))
    with open(os.path.join(OUT, "arena_matchups.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["deck_id", "deck", "opponent_id", "opponent", "games", "win_pct"])
        w.writeheader()
        w.writerows(mrows)


if __name__ == "__main__":
    a = sys.argv[1:]
    ids = [i for i in run.all_ids() if i not in run.SKIP]
    n = int(a[1]) if len(a) > 1 else None
    if a[0] == "pods":
        pods(ids, n or 40000, 41, "pods.json")
    elif a[0] == "stier":
        pods(S_TIER, n or 8000, 43, "stier.json")
    elif a[0] == "duels":
        duels(ids, n or 100)
    elif a[0] == "versions":
        versions(ids, n or 1500)
    elif a[0] == "csv":
        build_csv()
