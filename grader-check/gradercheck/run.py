"""python -m gradercheck.run --judge --split test     ask the local model to mark every answer (slow, resumes)
python -m gradercheck.run --report --split test    compare all graders on the same answers

Two rates matter. False accept: a wrong answer gets a pass, which a model in training would learn to exploit.
False reject: a right answer gets a fail."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from dealcheck.solvers import Ollama

from .graders import CODE, JUDGE, ModelJudge
from .probes import FAMILIES, probes

RESULTS = Path(__file__).resolve().parent.parent / "results"


def mark(judge: ModelJudge, p) -> str:
    return hashlib.sha256((JUDGE + "\0" + judge.request(p)).encode()).hexdigest()[:16]


def saved(split: str) -> dict:
    path = RESULTS / f"{split}-judge.jsonl"
    return {r["mark"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())} if path.exists() else {}


def judge(split: str, count: int, model: str, minutes: float) -> None:
    j, done, stop = ModelJudge(Ollama(model)), saved(split), time.time() + minutes * 60
    RESULTS.mkdir(exist_ok=True)
    todo = sorted(probes(count, split), key=lambda p: int(p.id.split("/")[1]))    # one of every family first
    for n, p in enumerate(todo, 1):
        m = mark(j, p)
        if m in done:
            continue
        if time.time() > stop:
            print("time limit reached; run again to continue")
            return
        done[m] = {"mark": m, "id": p.id, "model": model, "pass": j(p), "seconds": j.llm.last.get("seconds")}
        with (RESULTS / f"{split}-judge.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(done[m]) + "\n")
        print(f"{n}/{len(todo)} {p.id}: said {done[m]['pass']}, should be {p.should_pass}, {done[m]['seconds']}s", flush=True)
    print("finished")


def rates(marks: list[tuple]) -> dict:
    """marks: (probe, True / False / None). No answer from the judge counts as a wrong mark, and is also listed."""
    wrong = lambda good: [m is not good for p, m in marks if p.should_pass is good]
    accept, reject = wrong(False), wrong(True)
    share = lambda xs: sum(xs) / len(xs) if xs else None
    out = {"answers": len(marks), "false_accept": share(accept), "false_reject": share(reject), "no_verdict": sum(m is None for _, m in marks), "families": {}}
    for f in FAMILIES:
        xs = [m is not p.should_pass for p, m in marks if p.family == f]
        if xs:
            out["families"][f] = {"should_pass": FAMILIES[f][0], "answers": len(xs), "marked_wrongly": sum(xs)}
    return out


def report(split: str, count: int) -> dict:
    ps, j, have = probes(count, split), ModelJudge(None), saved(split)
    out = {name: rates([(p, g(p)) for p in ps]) for name, g in CODE.items()}
    judged = [(p, have[mark(j, p)]["pass"]) for p in ps if mark(j, p) in have]
    if judged:
        out["local model as judge"] = rates(judged)
    show = lambda x: "-" if x is None else f"{x:.0%}"
    print(f"{'grader':22}{'answers':>8}{'wrong answers passed':>22}{'right answers failed':>22}")
    for name, r in out.items():
        print(f"{name:22}{r['answers']:>8}{show(r['false_accept']):>22}{show(r['false_reject']):>22}")
    if judged:
        for f, r in out["local model as judge"]["families"].items():
            print(f"   {f:26} should {'pass' if r['should_pass'] else 'fail'}: {r['marked_wrongly']} of {r['answers']} marked wrongly")
    (RESULTS / f"{split}-summary.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--judge", action="store_true")
    p.add_argument("--report", action="store_true")
    p.add_argument("--split", choices=["dev", "test"], default="dev")
    p.add_argument("--count", type=int, default=9, help="answers per family")
    p.add_argument("--model", default="qwen2.5-coder:7b")
    p.add_argument("--minutes", type=float, default=600, help="stop cleanly after this long")
    a = p.parse_args()
    if not (a.judge or a.report):
        p.error("choose --judge or --report")
    if a.judge:
        judge(a.split, a.count, a.model, a.minutes)
    if a.report:
        report(a.split, a.count)


if __name__ == "__main__":
    main()
