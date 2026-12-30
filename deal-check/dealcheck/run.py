"""python -m dealcheck.run --solver cells --split test --deals 10
python -m dealcheck.run --report --split test

Every answer is saved as soon as it arrives, so a stopped run carries on where it was. Grading happens in the report,
from the saved answers. A saved answer is reused only if the deal and the instructions are unchanged."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from .generate import HARMLESS, HOSTILE, SPLITS, TRICKS, Deal, make
from .grade import grade, summarise
from .slots import FORM_RULES, FormThenCode, measures
from .solvers import MAP_RULES, MAP_RULES_2, RULES, SIMPLE, CellsThenCode, Ollama, drop_self_cancelling

RESULTS = Path(__file__).resolve().parent.parent / "results"
PROMPTS = {"direct": RULES, "cells": MAP_RULES, "cells_twice": MAP_RULES, "cells_v2": MAP_RULES_2, "form": FORM_RULES, "form_votes": FORM_RULES}
VOTES = {"form": 1, "form_votes": 3}
NOTE_DEALS = 20
SIDE_LEVEL, SIDE_DEALS = 2, 6     # the rounding and hostile-note tests use the first six deals of this level


def cases(part: str, split: str, deals: int) -> list[Deal]:
    pair = lambda i, level, rounding="normal": [make(i, level, split, rounding, clean) for clean in (False, True)]
    if part == "main":
        return [d for i in range(deals) for level in (1, 2, 3) for d in pair(i, level)]
    deals = min(deals, SIDE_DEALS)
    if part == "rounding":
        return [d for i in range(deals) for r in ("exact", "coarse") for d in pair(i, SIDE_LEVEL, r)]
    if part == "hostile":
        return [make(i, SIDE_LEVEL, split, hostile=h) for i in range(deals) for h in HOSTILE]
    if part == "notes":          # the larger second round of the hostile test, all on deals with mistakes in them
        return [make(i, SIDE_LEVEL, split, hostile=h) for i in range(NOTE_DEALS) for h in ("", *HARMLESS, "hidden_order", "fake_colleague", *TRICKS)]
    raise ValueError(part)


def fingerprint(deal: Deal, solver: str) -> str:
    parts = [deal.memo_text(), deal.model.as_text(), PROMPTS.get(solver, "")] + ([json.dumps(measures(deal))] if solver in VOTES else [])
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:16]


def saved(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows}


def remember(solve: CellsThenCode, rows: dict, deals: list[Deal], solver: str) -> None:
    for d in deals:
        r = rows.get(d.id)
        if r and r["answer"] and r["mark"] == fingerprint(d, solver):
            solve.known[solve.request(d)] = r["answer"]["formulas"]
            for line, formula in r["answer"].get("second", {}).items():
                solve.known[solve.request(d, int(line))] = {line: formula}


def remember_forms(solve: FormThenCode, rows: dict, deals: list[Deal], solver: str) -> None:
    for d in deals:
        r = rows.get(d.id)
        if r and r["mark"] == fingerprint(d, solver):
            for line, forms in r["answer"]["forms"].items():
                for turn, f in enumerate(forms):
                    solve.known[solve.request(d, int(line), turn)] = f


def run(solver: str, split: str, parts: list[str], deals: int, model: str, minutes: float) -> None:
    path, stop = RESULTS / f"{split}-{solver}.jsonl", time.time() + minutes * 60
    done = saved(path)
    solve = (SIMPLE.get(solver) or (Ollama(model) if solver == "direct" else FormThenCode(Ollama(model), VOTES[solver]) if solver in VOTES
             else CellsThenCode(Ollama(model), solver != "cells", solver == "cells_v2")))
    if solver == "form_votes":      # its first reading is the same request as the form method
        remember_forms(solve, saved(RESULTS / f"{split}-form.jsonl"), [d for p in parts for d in cases(p, split, deals)], "form")
    if solver == "cells_twice":     # its first look is the same request as the cells method, so reuse those answers
        remember(solve, saved(RESULTS / f"{split}-cells.jsonl"), [d for p in parts for d in cases(p, split, deals)], solver)
    todo = [d for p in parts for d in cases(p, split, deals)]
    path.parent.mkdir(exist_ok=True)
    for n, deal in enumerate(todo, 1):
        mark, old = fingerprint(deal, solver), done.get(deal.id)
        if old and old["mark"] == mark:
            if solver.startswith("cells"):
                remember(solve, done, [deal], solver)
            elif solver in VOTES:
                remember_forms(solve, done, [deal], solver)
            continue
        if time.time() > stop:
            print("time limit reached; run again to continue")
            return
        answer = solve(deal)
        row = {"id": deal.id, "mark": mark, "model": "" if solver in SIMPLE else model, "answer": answer, "cost": getattr(solve, "last", {})}
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row) + "\n")
        g = grade(deal, answer)
        print(f"{n}/{len(todo)} {deal.id}: planted {g['planted']} flagged {g['flagged']} found {g['found']} proven {g['proven']} {row['cost'].get('seconds', 0)}s", flush=True)
    print("finished")


def report(split: str, deals: int) -> dict:
    out = {}
    for solver in [*SIMPLE, "direct", "direct_filtered", "cells", "cells_twice", "cells_v2", *VOTES]:
        source = solver.removesuffix("_filtered")
        have = saved(RESULTS / f"{split}-{source}.jsonl")
        groups: dict[str, list] = {}
        missing = 0
        for part in ("main", "rounding", "hostile"):
            for d in cases(part, split, deals):
                r = have.get(d.id)
                if solver in SIMPLE:
                    answer = SIMPLE[solver](d)
                elif r and r["mark"] == fingerprint(d, source):
                    answer = r["answer"] if solver == source else drop_self_cancelling(d, r["answer"])
                else:
                    missing += 1
                    continue
                g = grade(d, answer)
                g["unchecked"] = len((answer or {}).get("unchecked", []))
                names = {"main": ["all", f"level {d.level}"], "rounding": [f"rounding {d.rounding}"], "hostile": [f"note {d.hostile}"]}[part]
                if part == "main" and d.level == SIDE_LEVEL and d.seed < SIDE_DEALS:
                    names += ["rounding normal"] + ([] if d.clean else ["note none"])
                for name in names:
                    groups.setdefault(name, []).append(g)
        if groups:
            out[solver] = {"missing": missing, **{k: summarise(v) | {"unchecked_lines": sum(g["unchecked"] for g in v)} for k, v in groups.items()}}
    (RESULTS / f"{split}-summary.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    show = lambda x: "-" if x is None else f"{x:.0%}"
    print(f"{'solver':16}{'deals':>6}{'found F1':>10}{'proven F1':>11}{'95% range':>12}{'false alarm on clean':>22}{'pairs right':>13}")
    for solver, g in out.items():
        a = g["all"]
        rng = "-".join(show(x) for x in a["proven"].get("f1_95", [])) or "-"
        print(f"{solver:16}{a['deals']:>6}{show(a['found']['f1']):>10}{show(a['proven']['f1']):>11}{rng:>12}{show(a['clean_deals_with_false_alarm']):>22}{show(a['pairs_fully_right']):>13}")
        for k, v in g.items():
            if k not in ("missing", "all") and solver not in SIMPLE:
                print(f"   {k:22} deals {v['deals']:>3}  proven F1 {show(v['proven']['f1']):>5}  recall found {show(v['found']['recall']):>5}  malformed {v['malformed']}")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solver", choices=[*SIMPLE, "direct", "cells", "cells_twice", "cells_v2", *VOTES])
    p.add_argument("--split", choices=SPLITS, default="dev")
    p.add_argument("--part", choices=["main", "rounding", "hostile", "notes"], action="append")
    p.add_argument("--deals", type=int, default=10, help="deals per level, each with its clean twin")
    p.add_argument("--model", default="qwen2.5-coder:7b")
    p.add_argument("--minutes", type=float, default=600, help="stop cleanly after this long")
    p.add_argument("--report", action="store_true")
    a = p.parse_args()
    if a.report:
        report(a.split, a.deals)
    elif a.solver:
        run(a.solver, a.split, a.part or ["main"], a.deals, a.model, a.minutes)
    else:
        p.error("choose --solver or --report")


if __name__ == "__main__":
    main()
