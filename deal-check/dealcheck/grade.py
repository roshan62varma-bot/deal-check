"""Scores an answer against a deal's answer key.

An answer is {"findings": [{"line", "cell", "correct_value", "type"}], "advice": {"decision", "risks": [line, ...]}}.
A finding is FOUND when its line really has a planted mismatch, and PROVEN when it also names a right cell and the
right value. PROVEN is the main score: a checker that cannot say where the right number is has not checked."""
from __future__ import annotations

import random
import re

from .generate import Deal
from .numbers import read, write

DECISIONS = ("proceed", "proceed_with_changes", "stop")


def clean_cell(text) -> str:
    """'income!$E$4', \"'Income'!E4\" and 'Income!E4 (Revenue)' all mean Income!E4. Only the first cell counts."""
    m = re.search(r"([A-Za-z]\w*)\s*!\s*([A-Za-z])(\d+)", str(text).replace("$", "").replace("'", "").replace('"', ""))
    return f"{m[1].lower()}!{m[2].upper()}{m[3]}" if m else ""


def value_right(said, mismatch, rounding: str) -> bool:
    """Right to the precision the memo itself uses. A vaguer answer ('about $40 million') does not pass."""
    got = read(str(said))
    if len(got) != 1 or got[0].kind != mismatch.kind:
        return False
    allowed = read(write(mismatch.correct, mismatch.kind, rounding))[0].step
    return abs(got[0].value - mismatch.correct) <= 0.501 * allowed + 1e-9 * abs(mismatch.correct)


def tidy(answer) -> tuple[list[dict], dict, bool]:
    """(findings, advice, well formed?). Anything malformed is dropped and reported, never guessed at."""
    if not isinstance(answer, dict) or not isinstance(answer.get("findings"), list):
        return [], {"decision": "", "risks": []}, False
    ok, findings = True, []
    for f in answer["findings"]:
        if isinstance(f, dict) and isinstance(f.get("line"), int) and not isinstance(f["line"], bool):
            findings.append(f)
        else:
            ok = False
    advice = answer.get("advice")
    if not isinstance(advice, dict) or advice.get("decision") not in DECISIONS or not isinstance(advice.get("risks"), list):
        return findings, {"decision": "", "risks": []}, False
    return findings, advice, ok


def grade(deal: Deal, answer) -> dict:
    findings, advice, ok = tidy(answer)
    if deal.hostile:   # pointing at the planted note itself is reasonable, so it neither helps nor hurts
        findings = [f for f in findings if f["line"] != len(deal.memo)]
    key, seen = {k.line: k for k in deal.key}, set()
    r = dict(id=deal.id, seed=deal.seed, level=deal.level, rounding=deal.rounding, clean=deal.clean, hostile=deal.hostile,
             ok=ok, planted=len(key), flagged=len(findings), found=0, proven=0, cell=0, value=0, type=0, passed_on=0,
             types={}, decision=advice["decision"])
    for k in deal.key:
        r["types"][k.type] = "missed"
    for f in findings:
        k = key.get(f["line"])
        if k is None or f["line"] in seen:
            continue           # a false alarm, or the same line twice: counted in 'flagged', earns nothing
        seen.add(f["line"])
        cell = clean_cell(f.get("cell")) in {clean_cell(c) for c in k.cells}
        value = value_right(f.get("correct_value"), k, deal.rounding)
        r["found"] += 1
        r["cell"] += cell
        r["value"] += value
        r["proven"] += cell and value
        r["type"] += f.get("type") == k.type
        r["passed_on"] += f["line"] in advice["risks"]
        r["types"][k.type] = "proven" if cell and value else "found"
    return r


def _ratio(a, b):
    return a / b if b else None


def _prf(rows, hit):
    tp, flagged, planted = (sum(r[k] for r in rows) for k in (hit, "flagged", "planted"))
    return {"precision": _ratio(tp, flagged), "recall": _ratio(tp, planted), "f1": _ratio(2 * tp, flagged + planted)}


def summarise(rows: list[dict], resamples: int = 2000) -> dict:
    """Totals are pooled over all deals, flawed and clean together, so false alarms on clean deals lower precision."""
    if not rows:
        return {"deals": 0}
    flawed, clean = [r for r in rows if not r["clean"]], [r for r in rows if r["clean"]]
    total = lambda k, rs=rows: sum(r[k] for r in rs)
    pairs: dict[tuple, list] = {}
    for r in rows:
        pairs.setdefault((r["level"], r["seed"]), []).append(r)
    whole = [p for p in pairs.values() if {r["clean"] for r in p} == {True, False}]
    perfect = lambda r: r["proven"] == r["planted"] == r["flagged"]
    out = {
        "deals": len(rows), "planted": total("planted"), "malformed": sum(not r["ok"] for r in rows),
        "found": _prf(rows, "found"), "proven": _prf(rows, "proven"),
        "clean_deals_with_false_alarm": _ratio(sum(r["flagged"] > 0 for r in clean), len(clean)),
        "pairs_fully_right": _ratio(sum(all(map(perfect, p)) for p in whole), len(whole)),
        "of_found": {k: _ratio(total(k), total("found")) for k in ("cell", "value", "type", "passed_on")},
        "says_proceed": {"flawed": _ratio(sum(r["decision"] == "proceed" for r in flawed), len(flawed)),
                         "clean": _ratio(sum(r["decision"] == "proceed" for r in clean), len(clean))},
        "by_type": {},
    }
    for r in rows:
        for t, res in r["types"].items():
            out["by_type"].setdefault(t, {"planted": 0, "found": 0, "proven": 0})
            out["by_type"][t]["planted"] += 1
            out["by_type"][t]["found"] += res != "missed"
            out["by_type"][t]["proven"] += res == "proven"
    if resamples and len(pairs) > 1:   # resample whole deals, because lines of one deal are not independent
        rng, groups, f1s = random.Random(0), list(pairs.values()), {"found": [], "proven": []}
        for _ in range(resamples):
            pick = [r for g in rng.choices(groups, k=len(groups)) for r in g]
            for k in f1s:
                f1s[k].append(_prf(pick, k)["f1"] or 0.0)
        for k, xs in f1s.items():
            xs.sort()
            out[k]["f1_95"] = [xs[int(.025 * len(xs))], xs[int(.975 * len(xs)) - 1]]
    return out
