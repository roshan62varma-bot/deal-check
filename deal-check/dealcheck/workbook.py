"""A very small spreadsheet: values and formulas that open in Excel, and an evaluator to read the file back
without Excel. Only what the generated models need: + - * /, brackets, cell references and SUM(range)."""
from __future__ import annotations

import ast
import operator
import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

_REF = re.compile(r"(?:(?P<sheet>[A-Za-z]\w*)!)?\$?(?P<col>[A-Z])\$?(?P<row>\d+)")
_SUM = re.compile(r"SUM\((?:(?P<sheet>[A-Za-z]\w*)!)?([A-Z])(\d+):([A-Z])(\d+)\)")
FUNCTIONS = {"GROWTH": lambda new, old: (new / old - 1) * 100, "SHARE": lambda part, whole: part / whole * 100,
             "CAGR": lambda new, old, years: ((new / old) ** (1 / years) - 1) * 100}   # results in percent
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


class Model:
    def __init__(self, sheets: dict[str, dict[str, object]]):
        self.sheets = sheets  # {"Income": {"A1": "Income", "C5": 123, "C8": "=SUM(C5:C7)"}}

    def raw(self, ref: str):
        sheet, cell = ref.split("!")
        return self.sheets.get(sheet, {}).get(cell)

    def value(self, ref: str):
        raw = self.raw(ref)
        return self._formula(raw[1:], ref.split("!")[0]) if isinstance(raw, str) and raw.startswith("=") else raw

    def work_out(self, text: str) -> float:
        """A formula from outside, such as 'GROWTH(Income!E4, Income!D4)'. Raises ValueError if it cannot be used."""
        if len(text) > 200:
            raise ValueError("formula too long")
        for m in _REF.finditer(text):
            if not m["sheet"] or not isinstance(self.value(f"{m['sheet']}!{m['col']}{m['row']}"), (int, float)):
                raise ValueError(f"not a number cell: {m[0]}")
        try:
            return float(self._formula(text.strip(), ""))
        except (SyntaxError, ArithmeticError, TypeError, AttributeError) as e:
            raise ValueError(f"cannot work out {text!r}") from e

    def _formula(self, text: str, here: str) -> float:
        def total(m):
            s, c1, r1, c2, r2 = m["sheet"] or here, m[2], int(m[3]), m[4], int(m[5])
            cells = [f"{s}!{chr(c)}{r}" for c in range(ord(c1), ord(c2) + 1) for r in range(r1, r2 + 1)]
            return repr(float(sum(self.value(c) or 0 for c in cells)))
        text = _SUM.sub(total, text)
        text = _REF.sub(lambda m: f"({float(self.value((m['sheet'] or here) + '!' + m['col'] + m['row']))!r})", text)

        def ev(n):
            if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
                return _OPS[type(n.op)](ev(n.left), ev(n.right))
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                return -ev(n.operand)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCTIONS and not n.keywords:
                return FUNCTIONS[n.func.id](*map(ev, n.args))
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                return n.value
            raise ValueError(f"unsupported formula: {text}")
        return ev(ast.parse(text, mode="eval").body)

    def numbers(self) -> dict[str, float]:
        """Every number in the workbook, formulas worked out, except the year headings."""
        out = {}
        for s, cells in self.sheets.items():
            for c in cells:
                v = self.value(f"{s}!{c}")
                if isinstance(v, (int, float)):
                    out[f"{s}!{c}"] = float(v)
        return out

    def save(self, path) -> None:
        wb = Workbook()
        wb.remove(wb.active)
        for name, cells in self.sheets.items():
            ws = wb.create_sheet(name)
            ws.column_dimensions["A"].width = 44
            for c, v in cells.items():
                ws[c] = v
                if c[1:] in ("1", "3"):
                    ws[c].font = Font(bold=True)
                if isinstance(v, (int, float)) or (isinstance(v, str) and v.startswith("=")):
                    ws[c].number_format = "0.0" if "%" in str(cells.get("A" + c[1:], "")) else "#,##0"
        wb.save(path)

    @classmethod
    def load(cls, path) -> "Model":
        wb = load_workbook(path)
        return cls({ws.title: {c.coordinate: c.value for row in ws.iter_rows() for c in row if c.value is not None}
                    for ws in wb.worksheets})

    def labels(self) -> str:
        """What each FY2025 cell holds, without its figure: enough to say which cell a sentence is about."""
        return "\n".join(f"{name}!E{c[1:]} = {v}" for name, cells in self.sheets.items() if "E3" in cells
                         for c, v in cells.items() if c[0] == "A" and int(c[1:]) > 3)

    def as_text(self) -> str:
        """The workbook as plain text for a model that reads text. One line per row, with the cell of every number."""
        lines = []
        for name, cells in self.sheets.items():
            lines.append(f"## Sheet {name}")
            rows: dict[int, list[str]] = {}
            for c in cells:
                rows.setdefault(int(c[1:]), []).append(c)
            for r in sorted(rows):
                parts = []
                for c in sorted(rows[r]):
                    v = self.value(f"{name}!{c}")
                    if isinstance(v, str):
                        parts.append(v if c[0] == "A" else f"{c}={v}")
                    else:
                        shown = f"{v:.0f}" if v == int(v) else f"{v:.2f}"   # 16.2 must not be shown as 16
                        parts.append(f"{c}={shown}")
                lines.append(" | ".join(parts))
        return "\n".join(lines)
