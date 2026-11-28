"""Ark Nova turn math: action-card order, strengths and the break track.

Card-order arithmetic is where coaching went wrong most often, so do it here
instead of in your head. Pure stdlib; run with python3.

Card codes: An=Animals, As=Association, Bu=Build, Ca=Cards, Sp=Sponsors.
An order is written slot 1 to slot 5, comma-separated, e.g. "As,An,Sp,Bu,Ca".

  python3 boardgames/arknova.py plan "As,An,Sp,Bu,Ca" Sp Bu An
      -> each step: action used at what strength, order afterwards
  python3 boardgames/arknova.py plan "As,An,Sp,Bu,Ca" Sp+1 Ca --break 4 --hand 5 --limit 3
      -> "+1" spends an X-token; --break tracks the break track (Cards +2,
         cash Sponsors +strength via "Sp$"), warns when the break triggers
         and when your hand is over the limit at that moment.

Step syntax:  Code[+X][$]
  +X  spend X X-tokens on this action (strength capped at 5)
  $   Sponsors taken as cash (break +strength, money +strength, x2 if --sp2)
  Ca  always moves the break +2 (Cards side I and II)
  X   "Xt:Code" takes an X-token using that card (card goes to slot 1)
"""
import argparse
import sys

NAMES = {"An": "Animals", "As": "Association", "Bu": "Build", "Ca": "Cards", "Sp": "Sponsors"}


def parse_order(s):
    order = [c.strip() for c in s.split(",")]
    if sorted(order) != sorted(NAMES) or len(order) != 5:
        sys.exit(f"order must list each of {', '.join(NAMES)} once, slot 1 to 5; got {s!r}")
    return order


def use(order, code):
    """Return (strength, new_order). Used card -> slot 1; cards left of it shift right."""
    i = order.index(code)
    return i + 1, [code] + order[:i] + order[i + 1:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("order")
    p.add_argument("steps", nargs="+")
    p.add_argument("--break", dest="brk", type=int, help="current break-track position")
    p.add_argument("--max", type=int, default=9, help="break track length (2p BGA shows /9)")
    p.add_argument("--money", type=int)
    p.add_argument("--x", type=int, default=0, help="X-tokens held")
    p.add_argument("--hand", type=int, help="cards in hand now")
    p.add_argument("--limit", type=int, default=3, help="hand limit (5 with the university)")
    p.add_argument("--sp2", action="store_true", help="Sponsors upgraded: cash pays 2x strength")
    a = ap.parse_args()

    order = parse_order(a.order)
    brk, money, x, hand = a.brk, a.money, a.x, a.hand
    print(f"start  {' | '.join(f'{i+1}:{c}' for i, c in enumerate(order))}"
          + (f"   break {brk}/{a.max}" if brk is not None else "")
          + (f"   money {money}" if money is not None else "") + f"   X {x}")
    for n, step in enumerate(a.steps, 1):
        take_x = step.startswith("Xt:")
        s = step[3:] if take_x else step
        cash = s.endswith("$")
        s = s.rstrip("$")
        boost = 0
        if "+" in s:
            s, b = s.split("+")
            boost = int(b)
        if s not in NAMES:
            sys.exit(f"bad step {step!r}")
        slot, order = use(order, s)
        note = []
        if take_x:
            x = min(5, x + 1)
            note.append("took 1 X-token (strength irrelevant)")
            strength = slot
        else:
            if boost > x:
                note.append(f"!! only {x} X-tokens held")
            x -= min(boost, x)
            strength = min(5, slot + boost)
            if s == "Ca":
                if brk is not None:
                    brk += 2
                if hand is not None:
                    note.append("hand changes: check the Cards table")
            if s == "Sp" and cash:
                gain = strength * (2 if a.sp2 else 1)
                if brk is not None:
                    brk += strength
                if money is not None:
                    money += gain
                note.append(f"cash +{gain}")
        line = (f"{n}. {NAMES[s]:<11} slot {slot}"
                + (f" +{boost}X" if boost else "") + f" = strength {strength}"
                + f"  ->  {' | '.join(f'{i+1}:{c}' for i, c in enumerate(order))}")
        if brk is not None:
            line += f"   break {min(brk, a.max)}/{a.max}"
        if money is not None:
            line += f"   money {money}"
        print(line + (f"   [{'; '.join(note)}]" if note else ""))
        if brk is not None and brk >= a.max:
            msg = "   ** BREAK TRIGGERS after this turn (you get 1 X-token)."
            if hand is not None:
                msg += (f" Hand {hand} vs limit {a.limit}: "
                        + (f"DISCARD {hand - a.limit}" if hand > a.limit else "no discard"))
            print(msg)
            brk = 0
            x = min(5, x + 1)


if __name__ == "__main__":
    main()
