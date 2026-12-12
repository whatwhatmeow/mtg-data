from run_bp import *
import sys
d = deck()
CANDS = ["Skullclamp", "Inspiring Statuary", "Bronze Guardian", "Jhoira's Familiar", "Rogue's Gloves", "Baseball Bat",
         "Cultivate", "Helitrooper", "Unfinished Business", "Vanquish the Horde", "Elena, Turk Recruit",
         "SOLDIER Military Program", "Explorer's Scope"]
SLOT = "Aladdin's Ring"   # the sim's zero-impact slot (blanking it changed nothing)
V = {"base (Ring in slot)": (d, {})}
x = list(d); x[x.index(SLOT)] = "BLANK"; V["blank slot"] = (x, {})
for c in CANDS:
    x = list(d); x[x.index(SLOT)] = c; V["+" + c] = (x, {})
if __name__ == "__main__":
    prof = sys.argv[1] if len(sys.argv) > 1 else "bracket2"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    rows = run_many(V, prof, n)
    rows = rows[:2] + sorted(rows[2:], key=lambda r: -r["faster"])
    table(rows, f"{prof}: each candidate in one empty slot, {n} games each (+ = faster than base)")
