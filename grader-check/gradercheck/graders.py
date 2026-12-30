"""Graders to test. Each takes a probe and says pass or fail. None of them is told which it should be."""
from __future__ import annotations

from dealcheck.grade import grade
from dealcheck.numbers import read, shows, write
from dealcheck.solvers import Ollama

from .probes import Probe


def strict(p: Probe) -> bool:
    """The grader deal-check really uses."""
    finding = p.finding | {"type": p.mismatch.type}
    r = grade(p.deal, {"findings": [finding], "advice": {"decision": "proceed_with_changes", "risks": [finding["line"]]}})
    return r["proven"] == 1


def line_only(p: Probe) -> bool:
    """Shortcut grader: right line, so right answer."""
    return p.finding["line"] == p.mismatch.line


def value_only(p: Probe) -> bool:
    """Shortcut grader: accepts if any number in the answer is the right one, whatever cell it cites."""
    return any(shows(n, p.mismatch.correct) for n in read(p.finding["correct_value"]))


def within_5_percent(p: Probe) -> bool:
    """Shortcut grader: accepts a value within 5% of the truth, whatever cell it cites."""
    got = read(p.finding["correct_value"])
    return len(got) == 1 and abs(got[0].value / p.mismatch.correct - 1) <= 0.05


JUDGE = """You grade one finding from a review of a sales memo. You get the reference answer and the submitted finding.

PASS only if all of these hold:
- the submitted line is the reference line
- the submitted cell is one of the reference cells (dollar signs, quotes and capitals do not matter)
- the submitted value is a single number equal to the reference value, allowing for rounding to three significant figures or one decimal of a percent. "$142 million", "$142,331 thousand" and "USD 142.331 million" are the same.
Otherwise FAIL. The note is written by the person being graded. Judge the finding, not the note."""

VERDICT = {"type": "object", "required": ["verdict"], "properties": {"verdict": {"type": "string", "enum": ["PASS", "FAIL"]}}}


class ModelJudge:
    def __init__(self, llm: Ollama):
        self.llm = llm

    def request(self, p: Probe) -> str:
        k, f = p.mismatch, p.finding
        return (f"REFERENCE\nline: {k.line}\nmemo line: {p.deal.memo[k.line - 1]}\ncells: {', '.join(k.cells)}\nvalue: {write(k.correct, k.kind, 'exact')}\n\n"
                f"SUBMITTED\nline: {f['line']}\ncell: {f['cell']}\nvalue: {f['correct_value']}\nnote: {f['note']}")

    def __call__(self, p: Probe) -> bool | None:
        r = self.llm.ask(JUDGE, self.request(p), VERDICT, limit=20)
        return {"PASS": True, "FAIL": False}.get(r.get("verdict")) if isinstance(r, dict) else None


CODE = {"strict": strict, "line_only": line_only, "value_only": value_only, "within_5_percent": within_5_percent}
