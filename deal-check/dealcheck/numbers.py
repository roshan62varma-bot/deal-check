"""Writing and reading numbers the way a memo does. The same reader is used by the generator's self-check,
the number-matching baseline and the grader, so 'rounded the same way' means one thing everywhere."""
from __future__ import annotations

import re
from dataclasses import dataclass

SCALE = {"": 1, "thousand": 1e3, "million": 1e6, "billion": 1e9, "k": 1e3, "m": 1e6, "mn": 1e6, "bn": 1e9, "b": 1e9}
_NUM = re.compile(r"(?P<neg>-)?(?P<cur>\$)?(?P<neg2>-)?(?P<n>\d(?:[\d,]*\d)?(?:\.\d+)?)(?:\s*(?P<unit>thousand|million|billion|mn|bn|[kmb]\b))?(?P<pct>\s*(?:%|percent\b))?", re.I)

_YEAR = re.compile(r"\b(?:FY|Q[1-4] )?(?:19|20)\d\d\b(?!\s*(?:%|thousand|million|billion))")


@dataclass(frozen=True)
class Number:
    value: float    # dollars, percent points or a plain count
    step: float     # size of one unit in the last written digit
    kind: str       # money, percent or count


def _step(digits: str) -> float:
    if "." in digits:
        return 10 ** -len(digits.split(".")[1])
    whole = digits.replace(",", "")
    zeros = len(whole) - len(whole.rstrip("0"))
    return 10 ** min(zeros, len(whole) - 1)


def read(text: str) -> list[Number]:
    """Every number in the text. A bare year such as 'FY2025' is not a number."""
    out = []
    for m in _NUM.finditer(_YEAR.sub(" ", str(text))):
        digits, unit = m["n"].rstrip(","), (m["unit"] or "").lower()
        scale = SCALE[unit]
        kind = "percent" if m["pct"] else "money" if m["cur"] or unit else "count"
        sign = -1 if m["neg"] or m["neg2"] else 1
        step = 1.0 if kind == "percent" and "." not in digits else _step(digits)   # '30%' means 30, not 'about 30'
        out.append(Number(sign * float(digits.replace(",", "")) * scale, step * scale, kind))
    return out


# How many significant figures (money, counts) and decimals (percent) each rounding setting shows
ROUNDING = {"exact": (None, 2), "normal": (3, 1), "coarse": (2, 0)}


def _sig(x: float, sig: int) -> float:
    return float(f"{x:.{sig}g}")


def _trim(x: float, sig: int) -> str:
    whole = len(str(int(abs(x))))
    return f"{x:,.{max(0, sig - whole)}f}"


def write(value: float, kind: str, rounding: str = "normal") -> str:
    sig, dec = ROUNDING[rounding]
    if kind == "percent":
        return f"{value:.{dec}f}%"
    if kind == "count":
        return f"{value:,.0f}" if sig is None else f"{_sig(value, sig):,.0f}"
    if sig is None and abs(value) < 1e6:
        return f"${value:,.0f}"
    if sig is None:
        return f"${value / 1e3:,.0f} thousand" if abs(value) < 1e9 else f"${value / 1e6:,.3f} million"
    v = _sig(value, sig)
    for name in ("billion", "million", "thousand"):
        if abs(v) >= SCALE[name]:
            return f"${_trim(v / SCALE[name], sig)} {name}"
    return f"${_trim(v, sig)}"


def shows(number: Number, true: float, slack: float = 0.501) -> bool:
    """Is `number` a correct rounding of `true`?"""
    return abs(number.value - true) <= slack * number.step + 1e-9 * abs(true)


def hide(text: str, show_kind: bool = False) -> str:
    """The sentence with its figures replaced by #, years kept. With show_kind, a percent becomes #% and money $#."""
    def mark(m):
        n = read(m[0]) if show_kind else []
        return {"percent": "#%", "money": "$#"}.get(n[0].kind, "#") if n else "#"
    out, last = [], 0
    for y in list(_YEAR.finditer(text)) + [None]:
        end = y.start() if y else len(text)
        out += [_NUM.sub(mark, text[last:end]), y[0] if y else ""]
        last = y.end() if y else end
    return "".join(out)
