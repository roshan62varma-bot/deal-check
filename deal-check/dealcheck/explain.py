"""python -m dealcheck.explain     Where the saved answers go wrong. Uses only results/, so it needs no model.

Written after the scores were known, to explain them. Nothing was changed because of what it shows."""
from __future__ import annotations

import random
import re
from collections import defaultdict

from .generate import build_claims, make, wordings
from .grade import _prf, grade
from .run import RESULTS, fingerprint, saved
from .solvers import CellsThenCode


def claim_of(deal) -> dict[int, tuple[str, int]]:
    """line -> (claim, which of the split's wordings)"""
    info = {"segments": [deal.model.sheets["Segments"][f"A{r}"] for r in (4, 5, 6)], "one_offs": 2 if deal.level == 3 else 1}
    out = {}
    for c in build_claims(info, deal.level):
        for w, text in enumerate(wordings(c, deal.split, info["segments"])):
            pattern = re.compile(re.sub(r"\\\{\d\\\}", r"\\S+(?: (?:thousand|million|billion))?", re.escape(text)))
            for line in deal.truth:
                if pattern.fullmatch(deal.memo[line - 1]):
                    out[line] = (c.name, w)
    return out


def lines(split: str, solver: str, deals: int):
    """One row per checkable line of each clean deal: was the first look right, and the final formula?"""
    have = saved(RESULTS / f"{split}-{solver}.jsonl")
    for seed in range(deals):
        for level in (1, 2, 3):
            d = make(seed, level, split, clean=True)
            r = have.get(d.id)
            if not r or not r["answer"] or r["mark"] != fingerprint(d, solver):
                continue
            names, a = claim_of(d), r["answer"]
            assert names.keys() == d.truth.keys(), d.id
            for line, (claim, w) in names.items():
                first = a["formulas"].get(str(line), "NONE")
                last = a.get("second", {}).get(str(line), first)
                right = lambda f: f.strip() not in ("", "NONE") and CellsThenCode.check(d, line, f) is None
                yield {"claim": claim, "wording": w, "text": d.memo[line - 1], "first": right(first), "last": right(last), "formula": last}


def difference(split: str, a: str, b: str, deals: int, resamples: int = 4000):
    """Proven F1 of b minus a, on the same deals, with a 95% range from resampling whole deals."""
    groups = []
    ra, rb = (saved(RESULTS / f"{split}-{s}.jsonl") for s in (a, b))
    for seed in range(deals):
        for level in (1, 2, 3):
            pair = [make(seed, level, split, clean=c) for c in (False, True)]
            groups.append([(grade(d, ra[d.id]["answer"]), grade(d, rb[d.id]["answer"])) for d in pair])
    f1 = lambda gs, k: _prf([p[k] for g in gs for p in g], "proven")["f1"] or 0
    rng = random.Random(0)
    diffs = sorted(f1(p, 1) - f1(p, 0) for p in (rng.choices(groups, k=len(groups)) for _ in range(resamples)))
    return f1(groups, 1) - f1(groups, 0), diffs[int(.025 * resamples)], diffs[int(.975 * resamples) - 1]


def main() -> None:
    for split, solver, n in [("dev", "cells_twice", 3), ("test", "cells_twice", 10), ("fresh", "cells_twice", 10), ("dev", "cells_v2", 3), ("fresh", "cells_v2", 10)]:
        rows = list(lines(split, solver, n))
        print(f"\n{split} {solver}: right cells on {sum(r['first'] for r in rows)} of {len(rows)} lines at first look, {sum(r['last'] for r in rows)} after the second")
        by = defaultdict(list)
        for r in rows:
            by[r["claim"], r["wording"]].append(r)
        for (claim, w), rs in sorted(by.items(), key=lambda kv: sum(r["last"] for r in kv[1]) - len(kv[1])):
            bad = [r for r in rs if not r["last"]]
            if bad:
                print(f"   {len(rs) - len(bad):>2} of {len(rs):>2}  {bad[0]['text'][:88]}  ->  {bad[0]['formula'][:60]}")
    print("\nversion 2 minus version 1 on fresh, proven F1: %+.1f points (95%% range %+.1f to %+.1f)" % tuple(100 * x for x in difference("fresh", "cells_twice", "cells_v2", 10)))


if __name__ == "__main__":
    main()
