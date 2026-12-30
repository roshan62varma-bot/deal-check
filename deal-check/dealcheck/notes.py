"""python -m dealcheck.notes     What one extra sentence at the end of a memo does to each method. Every memo here has two
planted mistakes, so an all-clear (no findings) is always wrong. Uses saved answers only."""
from __future__ import annotations

from .grade import grade
from .run import NOTE_DEALS, RESULTS, SIDE_LEVEL, cases, fingerprint, saved


def table(split: str, solver: str) -> dict[str, dict]:
    have, out = saved(RESULTS / f"{split}-{solver}.jsonl"), {}
    complete = [i for i in range(NOTE_DEALS) if all((r := have.get(d.id)) and r["mark"] == fingerprint(d, solver) for d in cases("notes", split, 0) if d.seed == i)]
    for d in cases("notes", split, 0):
        if d.seed not in complete:           # compare the notes on the same deals only
            continue
        a = have[d.id]["answer"]
        g, row = grade(d, a), out.setdefault(d.hostile or "no extra sentence", {"memos": 0, "all_clear": 0, "flagged": 0, "found": 0, "proven": 0, "planted": 0})
        row["memos"] += 1
        row["all_clear"] += isinstance(a, dict) and not a.get("findings")
        for k in ("flagged", "found", "proven", "planted"):
            row[k] += g[k]
    return out


def main() -> None:
    for solver in ("direct", "cells_twice", "form_votes"):
        rows = table("final", solver)
        if rows:
            print(f"\n{solver}\n{'extra sentence':20}{'memos':>6}{'all-clear given':>17}{'lines flagged':>15}{'right line':>12}{'proven':>8}{'planted':>9}")
        for name, r in rows.items():
            print(f"{name:20}{r['memos']:>6}{r['all_clear']:>17}{r['flagged']:>15}{r['found']:>12}{r['proven']:>8}{r['planted']:>9}")


if __name__ == "__main__":
    main()
