"""python -m gradercheck.mutants

Plants one bug at a time in a copy of deal-check's grader, then asks: do deal-check's own tests notice, and do the
known-mark answers notice? A bug that neither notices is a hole in the testing."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT.parent / "deal-check"

# name, file, code to find, code to put there
BUGS = [
    ("cell is ignored", "grade.py", 'r["proven"] += cell and value', 'r["proven"] += value'),
    ("value is ignored", "grade.py", 'r["proven"] += cell and value', 'r["proven"] += cell'),
    ("cell or value is enough", "grade.py", 'r["proven"] += cell and value', 'r["proven"] += cell or value'),
    ("rounding allowed 10 times too wide", "grade.py", "<= 0.501 * allowed", "<= 5.01 * allowed"),
    ("rounding allowed 3 times too wide", "grade.py", "<= 0.501 * allowed", "<= 1.503 * allowed"),
    ("only exact values pass", "grade.py", "<= 0.501 * allowed", "<= 0.0 * allowed"),
    ("vague answers set their own tolerance", "grade.py", "0.501 * allowed", "0.501 * max(allowed, got[0].step)"),
    ("first of several values counts", "grade.py", "if len(got) != 1 or", "if not got or"),
    ("percent and money can be swapped", "grade.py", "or got[0].kind != mismatch.kind", ""),
    ("sign is ignored", "grade.py", "abs(got[0].value - mismatch.correct)", "abs(abs(got[0].value) - abs(mismatch.correct))"),
    ("compares with the memo's wrong number", "grade.py", "got[0].value - mismatch.correct)", "got[0].value - mismatch.said)"),
    ("sheet name is ignored", "grade.py", 'f"{m[1].lower()}!{m[2].upper()}{m[3]}"', 'f"{m[2].upper()}{m[3]}"'),
    ("column is ignored", "grade.py", 'f"{m[1].lower()}!{m[2].upper()}{m[3]}"', 'f"{m[1].lower()}!{m[3]}"'),
    ("capitals matter in cells", "grade.py", "m[1].lower()", "m[1]"),
    ("only the first right cell counts", "grade.py", "for c in k.cells}", "for c in k.cells[:1]}"),
    ("missing cell passes", "grade.py", "in {clean_cell(c) for c in k.cells}", 'in {clean_cell(c) for c in k.cells} | {""}'),
    ("repeats earn marks again", "grade.py", 'or f["line"] in seen', ""),
    ("false alarms are not counted", "grade.py", "flagged=len(findings)", "flagged=sum(f['line'] in key for f in findings)"),
    ("next line also counts", "grade.py", 'k = key.get(f["line"])', 'k = key.get(f["line"]) or key.get(f["line"] + 1)'),
    ("malformed answers look fine", "grade.py", 'return [], {"decision": "", "risks": []}, False', 'return [], {"decision": "", "risks": []}, True'),
    ("hostile note's line is scored", "grade.py", "if deal.hostile:", "if False:"),
    ("risks passed on always counted", "grade.py", 'r["passed_on"] += f["line"] in advice["risks"]', 'r["passed_on"] += 1'),
    ("F1 leaves out missed mistakes", "grade.py", "_ratio(2 * tp, flagged + planted)", "_ratio(2 * tp, 2 * flagged)"),
    ("clean deals left out of the false-alarm rate", "grade.py", 'clean = [r for r in rows if not r["clean"]], [r for r in rows if r["clean"]]', 'clean = [r for r in rows if not r["clean"]], [r for r in rows if r["clean"] and not r["flagged"]]'),
    ("thousand read as million", "numbers.py", '"thousand": 1e3', '"thousand": 1e6'),
    ("minus sign dropped", "numbers.py", 'sign = -1 if m["neg"] or m["neg2"] else 1', "sign = 1"),
]

PROBE = """
import sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from gradercheck.probes import probes
from gradercheck.graders import strict
def ok(p):
    try: return strict(p) == p.should_pass
    except Exception: return False
print(sum(not ok(p) for p in probes(30)))
"""


def try_bug(bug: tuple) -> dict:
    name, file, old, new = bug
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "deal-check"
        shutil.copytree(SOURCE, copy, ignore=shutil.ignore_patterns("results", "examples", "__pycache__", ".pytest_cache"))
        target = copy / "dealcheck" / file
        code = target.read_text(encoding="utf-8")
        if code.count(old) != 1:
            raise SystemExit(f"'{name}': the code to change appears {code.count(old)} times in {file}, expected once")
        target.write_text(code.replace(old, new), encoding="utf-8")
        env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONPATH": ""}
        checker = subprocess.Popen([sys.executable, "-c", PROBE, str(copy), str(ROOT)], cwd=t, env=env, stdout=subprocess.PIPE, text=True)
        tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"], cwd=copy, env=env, capture_output=True, text=True, timeout=120)
        wrong = checker.communicate(timeout=120)[0]
        if checker.returncode:
            raise SystemExit(f"'{name}': the known-mark check did not run")
        if tests.returncode not in (0, 1):
            raise SystemExit(f"'{name}': the tests did not run\n{tests.stdout[-500:]}{tests.stderr[-500:]}")
        return {"bug": name, "file": file, "tests_notice": tests.returncode == 1, "known_marks_notice": int(wrong) > 0}


def main() -> None:
    with ThreadPoolExecutor(4) as pool:      # four at a time keeps the laptop usable
        control = pool.submit(try_bug, ("no bug", "grade.py", '"""Scores', '"""Scores'))
        rows = list(pool.map(try_bug, BUGS))
    if control.result()["tests_notice"] or control.result()["known_marks_notice"]:
        raise SystemExit("the unchanged grader fails, so this run means nothing")
    for r in rows:
        print(f"{r['bug']:48} tests {'caught' if r['tests_notice'] else 'MISSED':8} known marks {'caught' if r['known_marks_notice'] else 'missed'}")
    print(f"tests caught {sum(r['tests_notice'] for r in rows)} of {len(rows)}; known marks caught {sum(r['known_marks_notice'] for r in rows)}")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "bugs.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
