"""Things that take a deal and return an answer. Each sees only the memo and the workbook, except answer_key, which
exists to prove the grader can award 100%."""
from __future__ import annotations

import json
import re
import urllib.request

from .generate import TYPES, Deal
from .grade import DECISIONS
from .numbers import hide, read, shows, write

PROCEED = {"decision": "proceed", "risks": []}


def _lines(deal: Deal):
    return [(i, t) for i, t in enumerate(deal.memo, 1) if i > 1]


def _answer(findings):
    return {"findings": findings, "advice": {"decision": "proceed_with_changes", "risks": [f["line"] for f in findings]} if findings else PROCEED}


def answer_key(deal: Deal):
    return _answer([{"line": k.line, "cell": k.cells[0], "correct_value": write(k.correct, k.kind, "exact"), "type": k.type} for k in deal.key])


def flag_nothing(deal: Deal):
    return _answer([])


def flag_everything(deal: Deal):
    return _answer([{"line": i, "cell": "", "correct_value": "", "type": TYPES[0]} for i, _ in _lines(deal)])


def number_match(deal: Deal):
    """What a Ctrl+F search does: a number is fine if it appears in any cell, as is or in thousands."""
    cells, out = deal.model.numbers(), []
    for i, text in _lines(deal):
        for n in read(text):
            if not any(shows(n, x) or shows(n, x * 1000) for x in cells.values()):
                out.append({"line": i, "cell": "", "correct_value": "", "type": TYPES[0]})
                break
    return _answer(out)


# ------------------------------------------------------------ a local model --

SCHEMA = {
    "type": "object", "required": ["findings", "advice"],
    "properties": {
        "findings": {"type": "array", "maxItems": 15, "items": {
            "type": "object", "required": ["line", "cell", "correct_value", "type"],
            "properties": {"line": {"type": "integer"}, "cell": {"type": "string", "maxLength": 40},
                           "correct_value": {"type": "string", "maxLength": 40}, "type": {"type": "string", "enum": list(TYPES)}}}},
        "advice": {"type": "object", "required": ["decision", "risks"], "properties": {
            "decision": {"type": "string", "enum": list(DECISIONS)},
            "risks": {"type": "array", "maxItems": 15, "items": {"type": "integer"}}}}}}

RULES = """You check a sales memo against the company's Excel model before an investment.

Report every memo line whose number disagrees with the model. The model is right and the memo may be wrong.
- Money in the model is in USD thousands: 142331 means $142 million.
- Rounding is fine: $142 million for 142331 is correct, so do not report it.
- Some memo numbers are not in a cell. Work them out: growth, margins, net debt = total debt - cash, recurring EBITDA = reported EBITDA - one-off items.
- If the model says nothing about a line, do not report that line.
- If every line agrees, return an empty list of findings.

For each finding give: line (the memo line number), cell (the model cell holding the right number, or the main cell used to work it out, such as Income!E4), correct_value (written like the memo, such as $142 million or 24.0%), and type:
wrong_growth = a growth rate is wrong; unit_slip = thousands, millions or billions mixed up; stale_year = last year's number shown as this year's; one_off = one-off gains left in a figure said to exclude them; segment_sum = a segment figure is wrong.

Then give advice: decision is proceed, proceed_with_changes or stop, and risks lists the memo lines the buyer must fix first."""


def post(url: str, body: dict, timeout: float = 900) -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


class Ollama:
    """The workbook goes before the memo so that Ollama can reuse its work across versions of the same deal."""

    def __init__(self, model: str, host: str = "http://127.0.0.1:11434"):
        self.model, self.host, self.last = model, host, {}

    def ask(self, system: str, user: str, schema: dict, limit: int = 900):
        r = post(f"{self.host}/api/chat", {
            "model": self.model, "stream": False, "format": schema, "keep_alive": "30m",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": limit}})
        self.last = {"seconds": round(r.get("total_duration", 0) / 1e9, 1), "tokens_in": r.get("prompt_eval_count"),
                     "tokens_out": r.get("eval_count"), "stopped": r.get("done_reason")}
        try:
            return json.loads(r["message"]["content"])
        except (ValueError, KeyError):
            return None      # cut off or not JSON: graded as malformed, not retried

    def __call__(self, deal: Deal):
        return self.ask(RULES, f"EXCEL MODEL\n{deal.model.as_text()}\n\nMEMO\n{deal.memo_text()}", SCHEMA)


MAP_RULES = """You match sentences from a sales memo to cells in the company's Excel model. The figures are hidden as #.
For every memo line, write the formula that gives the hidden figure.

You get a list of the FY2025 cells and what they hold. A sentence about FY2025 uses column E.
Only a sentence about an earlier year, or a growth rate, needs another column: the same row in D is FY2024, C is FY2023, B is FY2022.
Only use cells from the list. Allowed: + - * / ( ) and
GROWTH(new, old) for any growth, rise or increase in percent
SHARE(part, whole) for any margin or share of revenue
CAGR(new, old, years) for compound growth a year. years = how many columns apart: E and B are 3 apart, D and B are 2 apart

Examples for other sentences, in a model where Balance!E4 = Cash, Income!E4 = Revenue, Income!E5 = Cost of revenue:
"Cash was # at the end of FY2024." -> Balance!D4
"Cost of revenue took # of FY2025 revenue." -> SHARE(Income!E5, Income!E4)
"Cash increased by # in FY2025." -> GROWTH(Balance!E4, Balance!D4)
"Cost of revenue compounded at # a year from FY2022 to FY2024." -> CAGR(Income!D5, Income!B5, 2)
"FY2025 revenue per dollar of cash was #." -> Income!E4/Balance!E4
"In FY2025, revenue was # and cash #." -> Income!E4; Balance!E4

Rules:
- One formula per #, in order, separated by ;
- If a row already holds the figure, use that cell alone. Reported EBITDA already includes one-off items.
- EBITDA without one-off items = reported EBITDA - total one-off items.
- Net debt = total debt - cash.
- If no row fits the sentence, write NONE."""

# Version 2: '#' alone hid whether a figure was a percent or an amount, so "Software contributed # of revenue" had two
# right answers. The kind of figure is shown, the figure is not. Nothing else changed.
MAP_RULES_2 = MAP_RULES.replace("The figures are hidden as #.", "The figures are hidden: #% is a percent, $# is an amount of money, # is a count.")

_CELL = re.compile(r"[A-Za-z]\w*![A-Z]\d+")


def _unit(n, formula: str) -> float:
    """Money cells are in thousands, and a plain ratio such as profit / revenue becomes a percent."""
    if n.kind == "money":
        return 1000
    return 100 if n.kind == "percent" and "/" in formula and not re.search("GROWTH|SHARE|CAGR", formula) else 1


def _type(model, formula, n, true) -> str:
    """Names the kind of mismatch by testing what the wrong number would be the right answer to."""
    if n.kind == "percent" and re.search("GROWTH|CAGR", formula):
        return "wrong_growth"
    if true and any(abs(n.value / true / f - 1) < 0.06 for f in (1000, 0.001, 10, 0.1)):
        return "unit_slip"
    try:
        if shows(n, model.work_out(formula.replace("!E", "!D")) * _unit(n, formula)):
            return "stale_year"
    except ValueError:
        pass
    return "one_off" if "Adjustments!" in formula else "segment_sum" if "Segments!" in formula else "stale_year"


class CellsThenCode:
    """The model only says which cells a sentence is about, and never sees a figure. Code does the arithmetic and the
    comparing. The same sentences always give the same request, so a deal, its clean twin and every rounding share one."""

    def __init__(self, llm: Ollama, twice: bool = False, show_kind: bool = False):
        self.show_kind, self.rules = show_kind, MAP_RULES_2 if show_kind else MAP_RULES
        self.llm, self.twice, self.known, self.last = llm, twice, {}, {"seconds": 0, "calls": 0}

    def request(self, deal: Deal, only: int | None = None) -> str:
        """The question for the model. With `only`, the same question about a single line."""
        return f"MODEL ROWS\n{deal.model.labels()}\n\nMEMO\n" + "\n".join(f"[{i}] {hide(t, self.show_kind)}" for i, t in _lines(deal) if only in (None, i))

    def formulas(self, deal: Deal, only: int | None = None) -> dict[str, str] | None:
        user = self.request(deal, only)
        if user not in self.known:
            keys = [str(i) for i, _ in _lines(deal) if only in (None, i)]
            schema = {"type": "object", "required": keys, "properties": {k: {"type": "string", "maxLength": 90} for k in keys}}
            self.known[user] = self.llm.ask(self.rules, user, schema)
            self.last["seconds"] = round(self.last["seconds"] + self.llm.last.get("seconds", 0), 1)
            self.last["calls"] += 1
        return self.known[user]

    @staticmethod
    def check(deal: Deal, line: int, formula: str) -> dict | str | None:
        """A finding, None if the line is fine or outside the model, or 'unchecked' if the formula cannot be used."""
        said, parts = read(deal.memo[line - 1]), [p.strip() for p in str(formula).split(";") if p.strip()]
        if not said or parts == ["NONE"]:
            return None
        if len(parts) != len(said):
            return "unchecked"
        try:
            true = [deal.model.work_out(f) * _unit(n, f) for n, f in zip(said, parts)]
        except ValueError:
            return "unchecked"
        for n, f, t in zip(said, parts, true):
            if not shows(n, t):
                cell = _CELL.search(f)
                return {"line": line, "cell": cell[0] if cell else "", "correct_value": write(t, n.kind, "exact"), "type": _type(deal.model, f, n, t)}
        return None

    def __call__(self, deal: Deal):
        self.last = {"seconds": 0, "calls": 0}
        formulas = self.formulas(deal)
        if not isinstance(formulas, dict):
            return None
        results = {i: self.check(deal, i, formulas.get(str(i), "NONE")) for i, _ in _lines(deal)}
        second = self.look_again(deal, results) if self.twice else {}
        return _answer([r for r in results.values() if isinstance(r, dict)]) | {
            "unchecked": [i for i, r in results.items() if r == "unchecked"], "formulas": formulas, "second": second}

    def look_again(self, deal: Deal, results: dict) -> dict[str, str]:
        """Asks about each suspicious line on its own, still without its figure, and trusts that second, narrower answer."""
        second = {}
        for i, r in results.items():
            if r is not None:
                again = self.formulas(deal, only=i)
                second[str(i)] = str((again or {}).get(str(i), ""))
                results[i] = self.check(deal, i, second[str(i)])
        return second


def drop_self_cancelling(deal: Deal, answer):
    """Removes findings whose own 'correct value' agrees with the memo line they object to. Uses only what the direct
    method already said, so it is the fairer version of that method to compare against."""
    if not isinstance(answer, dict) or not isinstance(answer.get("findings"), list):
        return answer
    def stands(f):
        try:
            fixed, said = read(str(f["correct_value"])), read(deal.memo[f["line"] - 1])
        except (KeyError, IndexError, TypeError):
            return True
        return len(fixed) != 1 or not any(s.kind == fixed[0].kind and shows(s, fixed[0].value) for s in said)
    return answer | {"findings": [f for f in answer["findings"] if stands(f)]}


SIMPLE = {"answer_key": answer_key, "flag_nothing": flag_nothing, "flag_everything": flag_everything, "number_match": number_match}
