"""Version 3. The model fills in a small form about one sentence instead of writing a formula: what is measured, how it is
expressed, and for which year. Code turns the form into a formula, refuses forms that cannot fit the kind of figure, and
does the arithmetic. As before, the model never sees a figure from the memo.

A line that looks wrong is read again in other ways before it is reported (see `votes`)."""
from __future__ import annotations

import re

from .generate import Deal
from .numbers import hide, read
from .solvers import CellsThenCode, Ollama, _answer, _lines

YEARS = {"FY2022": "B", "FY2023": "C", "FY2024": "D", "FY2025": "E"}
NONE = "none"
HOW = ("amount", "growth", "compound growth per year", "share of", "divided by")

FORM_RULES = """You read one sentence from a sales memo and say what each hidden figure in it measures. The figures are hidden:
#% is a percent, $# is an amount of money, # is a count. Fill in one form per hidden figure, in the order they appear.

measure: the item from the list that the figure is about
how: amount = the item itself. growth = how much the item rose since an earlier year, in percent. compound growth per year = average yearly growth over several years.
     share of = the item as a percent of another item, such as any margin. divided by = the item per unit of another item, such as per customer.
year: the year the figure describes
other: the second item. Only for "share of" and "divided by"
since: the earlier year. Only for growth. Growth in FY2025 is since FY2024 unless the sentence says otherwise

Words that mean the same:
- Sales, turnover, top line = Revenue. "Sales and marketing" is a cost.
- Reported, headline or unadjusted EBITDA, or EBITDA that includes or contains one-off items = Reported EBITDA.
- Recurring, underlying or normalised EBITDA, or EBITDA with one-off items taken out = Recurring EBITDA (one-off items taken out).
- Net borrowings, or debt after cash is taken off = Net debt.
- A margin is a share of revenue. It is not growth.
- Revenue of one business line or region = that line or region's own item, not Revenue.

If nothing in the list is what the figure measures, choose "not in the list".

Examples:
"Cash was $# at the end of FY2024." -> measure Cash, how amount, year FY2024
"Marketing took #% of FY2025 revenue." -> measure Sales and marketing, how share of, year FY2025, other Revenue
"Staff costs per employee were $# in FY2025." -> measure not in the list
"Cash went up #% in FY2025." -> measure Cash, how growth, year FY2025, since FY2024
"Cost of revenue compounded at #% a year from FY2022 to FY2024." -> measure Cost of revenue, how compound growth per year, year FY2024, since FY2022"""


def measures(deal: Deal) -> dict[str, str]:
    """Name -> formula with {c} for the column. Every row of the workbook, and a short glossary: five standard finance
    terms defined from rows, for workbooks that have no row for them."""
    rows, seen = {}, {}
    for sheet, cells in deal.model.sheets.items():
        if "E3" not in cells:
            continue                      # no yearly columns, so no sentence about a year can mean it
        for c, label in cells.items():
            if c[0] == "A" and int(c[1:]) > 3:
                name = label if label != "Total" else f"Total, {cells['A1'].lower()}"
                rows[name] = f"{sheet}!{{c}}{c[1:]}"
                seen[label] = rows[name]
    out = dict(rows)
    glossary = {"Net debt": f"{seen['Total debt']}-{seen['Cash']}",
                "Gross margin (%)": f"SHARE({seen['Gross profit']}, {seen['Revenue']})",
                "EBITDA margin (%)": f"SHARE({seen['Reported EBITDA']}, {seen['Revenue']})",
                "Revenue per customer": f"{seen['Revenue']}/{seen['Customers']}"}
    have = {k.split(" (USD")[0] for k in out}
    out |= {k: v for k, v in glossary.items() if k not in have}
    if "Recurring EBITDA" in out:
        out = {("Recurring EBITDA (one-off items taken out)" if k == "Recurring EBITDA" else k): v for k, v in out.items()}
    else:
        out["Recurring EBITDA (one-off items taken out)"] = f"{seen['Reported EBITDA']}-{seen['Total one-off items']}"
    return out


def form(names: list[str], figures: int) -> dict:
    one = {"type": "object", "required": ["measure", "how", "year"], "properties": {
        "measure": {"type": "string", "enum": [*names, "not in the list"]}, "how": {"type": "string", "enum": list(HOW)},
        "year": {"type": "string", "enum": list(YEARS)}, "other": {"type": "string", "enum": [NONE, *names]},
        "since": {"type": "string", "enum": [NONE, *YEARS]}}}
    return {"type": "object", "required": ["figures"], "properties": {"figures": {"type": "array", "minItems": figures, "maxItems": figures, "items": one}}}


def unit(name: str) -> str:
    return "percent" if "(%)" in name else "count" if name in ("Customers", "Employees") else "money"


def formula(f: dict, kind: str, known: dict[str, str]) -> str | None:
    """The form as a formula, NONE if it is outside the workbook, or None if it cannot describe a figure of this kind."""
    if f["measure"] == "not in the list":
        return "NONE"
    at = lambda name, year: known[name].format(c=YEARS[year])
    a, how, year, since, other = f["measure"], f["how"], f["year"], f.get("since", NONE), f.get("other", NONE)
    x = at(a, year)
    if how == "amount" or unit(a) == "percent":      # 'growth' of a row that is already a growth rate means the row
        inside = unit(a) == "money" and other in known and known[other].startswith("Segments!")
        return at(other, year) if inside and kind == "money" else x if unit(a) == kind else None     # "Revenue, in Europe" means Europe's row
    if how in ("growth", "compound growth per year"):
        since = since if since != NONE else f"FY{int(year[2:]) - 1}"
        gap = int(year[2:]) - int(since[2:])
        if kind != "percent" or gap < 1 or since not in YEARS:
            return None
        return f"GROWTH({x}, {at(a, since)})" if gap == 1 or how == "growth" else f"CAGR({x}, {at(a, since)}, {gap})"
    if other in (NONE, a):
        return None
    y = at(other, year)
    if kind == "percent":                            # one thing divided by another, shown as a percent, is a share
        return y if unit(other) == "percent" else f"SHARE({x}, {y})" if unit(other) == unit(a) else None
    return f"({x})/({y})" if how == "divided by" and unit(a) == "money" and unit(other) == "count" else None


def turn_over(deal: Deal, text: str) -> str:
    """A part cannot be larger than its whole, so SHARE(Revenue, Gross profit) must mean the other way round."""
    m = re.fullmatch(r"SHARE\((.+), (.+)\)", text)
    try:
        return f"SHARE({m[2]}, {m[1]})" if m and deal.model.work_out(text) > 100 else text
    except ValueError:
        return text


class FormThenCode:
    """votes=1 trusts the first reading. More votes read a suspicious line again, and report it only if the readings that
    make sense mostly agree on the same mistake."""

    def __init__(self, llm: Ollama, votes: int = 1):
        self.llm, self.votes, self.known, self.last = llm, votes, {}, {"seconds": 0, "calls": 0}

    def request(self, deal: Deal, line: int, turn: int = 0) -> str:
        names = list(measures(deal))
        names = names[turn * 5 % len(names):] + names[:turn * 5 % len(names)]     # another order breaks habits such as picking early items
        return "ITEMS\n" + "\n".join(names) + f"\n\nSENTENCE\n{hide(deal.memo[line - 1], True)}"

    def read_line(self, deal: Deal, line: int, turn: int = 0) -> str | None:
        """The formula for this line. None means the reading makes no sense for the kind of figure."""
        said = read(deal.memo[line - 1])
        if not said:
            return "NONE"
        user = self.request(deal, line, turn)
        if user not in self.known:
            r = self.llm.ask(FORM_RULES, user, form(list(measures(deal)), len(said)), limit=90 * len(said))
            self.known[user] = r["figures"] if isinstance(r, dict) else None
            self.last["seconds"] = round(self.last["seconds"] + self.llm.last.get("seconds", 0), 1)
            self.last["calls"] += 1
        forms = self.known[user]
        if not forms or len(forms) != len(said):
            return None
        parts = [formula(f, n.kind, measures(deal)) for f, n in zip(forms, said)]
        if None in parts or len(set(parts)) < len(parts):      # two figures in one sentence never mean the same cell
            return None
        return "NONE" if "NONE" in parts else "; ".join(turn_over(deal, p) for p in parts)

    def __call__(self, deal: Deal) -> dict:
        self.last, readings, forms, findings, unchecked = {"seconds": 0, "calls": 0}, {}, {}, [], []
        for line, _ in _lines(deal):
            got, results = [], []
            for turn in range(self.votes):
                f = self.read_line(deal, line, turn)
                got.append(f)
                results.append("unchecked" if f is None else CellsThenCode.check(deal, line, f))
                if results[-1] is None:          # the figure agrees with this reading, which chance would hardly ever do
                    break
            readings[str(line)] = got
            if read(deal.memo[line - 1]):
                forms[str(line)] = [self.known[self.request(deal, line, t)] for t in range(len(got))]
            decided = self.decide(results)
            if isinstance(decided, dict):
                findings.append(decided)
            elif decided == "unchecked":
                unchecked.append(line)
        return _answer(findings) | {"unchecked": unchecked, "readings": readings, "forms": forms}

    @staticmethod
    def decide(results: list) -> dict | str | None:
        """None if any reading agrees with the memo, otherwise the finding most readings give."""
        if None in results:
            return None
        found = [r for r in results if isinstance(r, dict)]
        if not found:
            return "unchecked"
        same = lambda a: sum(a["correct_value"] == b["correct_value"] for b in found)
        return max(found, key=same)
