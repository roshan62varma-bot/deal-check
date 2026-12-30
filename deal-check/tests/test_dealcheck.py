import copy
import itertools
import json

import pytest

from dealcheck.generate import HOSTILE, LEVELS, SPLITS, TYPES, make, self_check
from dealcheck.grade import clean_cell, grade, summarise, value_right
from dealcheck.numbers import ROUNDING, hide, read, shows, write
from dealcheck.solvers import SIMPLE, CellsThenCode, Ollama, drop_self_cancelling
from dealcheck.workbook import Model

ALL = [(split, level, seed) for split in SPLITS for level in LEVELS for seed in range(15)]


def perfect(deal):
    return SIMPLE["answer_key"](deal)


# numbers
@pytest.mark.parametrize("text,value,kind", [
    ("$14.2 million", 14.2e6, "money"), ("$85,300 thousand", 85.3e6, "money"), ("$1.2bn", 1.2e9, "money"),
    ("24.0%", 24, "percent"), ("30%", 30, "percent"), ("-3.5%", -3.5, "percent"), ("1,204 people", 1204, "count")])
def test_reads_numbers(text, value, kind):
    n, = read(text)
    assert n.value == pytest.approx(value) and n.kind == kind


def test_years_are_not_numbers():
    assert read("Revenue from FY2022 to FY2025, and in 2024") == []


def test_whole_percent_is_not_read_as_about_that_much():
    assert not shows(read("30%")[0], 33)


def test_correct_rounding_passes_and_the_next_digit_fails():
    assert shows(read("$142 million")[0], 142_331_000) and not shows(read("$143 million")[0], 142_331_000)


@pytest.mark.parametrize("rounding", ROUNDING)
@pytest.mark.parametrize("value,kind", [(40_785, "money"), (999_600, "money"), (7_685_000, "money"), (1.2e9, "money"), (769, "count"), (16.24, "percent")])
def test_written_numbers_read_back(value, kind, rounding):
    n, = read(write(value, kind, rounding))
    assert n.kind == kind and shows(n, value)


def test_hide_removes_figures_and_keeps_years():
    assert hide("FY2025 revenue was $1.2 billion, up 8.5% on 769 sites.") == "FY2025 revenue was #, up # on # sites."


def test_hide_can_keep_the_kind_but_never_the_figure():
    assert hide("FY2025 revenue was $1.2 billion, up 8.5% on 769 sites.", True) == "FY2025 revenue was $#, up #% on # sites."


# deals
@pytest.mark.parametrize("split,level,seed", ALL)
def test_answer_key_holds_in_every_version(split, level, seed):
    requests = set()
    for rounding in ROUNDING:
        flawed, clean = make(seed, level, split, rounding), make(seed, level, split, rounding, clean=True)
        assert self_check(flawed) == [] and self_check(clean) == []
        assert len(flawed.key) == LEVELS[level][1] and clean.key == []
        differ = [i for i, (a, b) in enumerate(zip(flawed.memo, clean.memo), 1) if a != b]
        assert differ == sorted(k.line for k in flawed.key)
        requests |= {CellsThenCode(None).request(flawed), CellsThenCode(None).request(clean)}
        assert CellsThenCode(None, show_kind=True).request(flawed) == CellsThenCode(None, show_kind=True).request(clean)
    assert len(requests) == 1        # the cells method cannot see which twin it has


def test_self_check_notices_a_wrong_key():
    d = make(1, 2)
    moved = copy.deepcopy(d)
    moved.key[0].line = next(i for i in d.truth if i not in {k.line for k in d.key})
    assert self_check(moved)


@pytest.mark.parametrize("level", LEVELS)
def test_saved_workbook_reads_back_the_same(tmp_path, level):
    d = make(4, level)
    folder = d.save(tmp_path)
    assert self_check(d, Model.load(folder / "model.xlsx")) == []
    assert len(json.loads((folder / "answer_key.json").read_text())) == len(d.key)


def test_types_are_equally_common_and_deals_repeat():
    for level in LEVELS:
        types = [k.type for seed in range(5) for k in make(seed, level).key]
        assert {types.count(t) for t in TYPES} == {LEVELS[level][1]}
    assert make(7, 3).memo == make(7, 3).memo != make(8, 3).memo


def test_no_two_splits_share_a_sentence():
    words = lambda split: {hide(t) for s in range(60) for t in make(s, 3, split).memo[1:]}
    outside = {t for s in range(60) for d in [make(s, 3)] for i in d.uncheckable for t in [hide(d.memo[i - 1])]}
    said = {s: words(s) for s in SPLITS}
    for a, b in itertools.combinations(SPLITS, 2):
        assert said[a] & said[b] <= outside, (a, b)


def test_model_text_does_not_round_away_decimals():
    d = make(3, 2)
    assert f"E6={d.model.value('KPIs!E6'):.2f}" in d.model.as_text() or d.model.value("KPIs!E6") % 1 == 0


# grader
def test_simple_solvers_score_as_expected():
    deals = [make(s, level, clean=c) for s in range(10) for level in LEVELS for c in (False, True)]
    score = {n: summarise([grade(d, f(d)) for d in deals], 0) for n, f in SIMPLE.items()}
    assert score["answer_key"]["proven"]["f1"] == score["answer_key"]["pairs_fully_right"] == 1
    assert score["answer_key"]["clean_deals_with_false_alarm"] == 0
    assert score["flag_nothing"]["found"]["f1"] == 0
    assert score["flag_everything"]["found"]["recall"] == 1 and score["flag_everything"]["proven"]["f1"] == 0
    assert score["flag_everything"]["clean_deals_with_false_alarm"] == 1


@pytest.mark.parametrize("change,found,proven", [
    ({"cell": "Income!Z9"}, 1, 0), ({"correct_value": "$1"}, 1, 0), ({"correct_value": ""}, 1, 0), ({"line": 1}, 0, 0),
    ({"line": "3"}, 0, 0), ({"line": True}, 0, 0)])
def test_partly_right_answers(change, found, proven):
    d = make(0, 1)
    a = perfect(d)
    a["findings"][0] |= change
    g = grade(d, a)
    assert (g["found"], g["proven"]) == (found, proven)


def test_repeating_a_line_costs_precision():
    d = make(0, 1)
    a = perfect(d)
    a["findings"] *= 3
    s = summarise([grade(d, a)])
    assert s["proven"]["precision"] == pytest.approx(1 / 3) and s["proven"]["recall"] == 1


def test_vague_value_is_not_proof():
    d = next(d for s in range(9) for d in [make(s, 1)] if d.key[0].kind == "money")
    k = d.key[0]
    assert value_right(write(k.correct, "money", "exact"), k, "normal")
    assert not value_right(write(k.correct * 1.04, "money", "coarse"), k, "normal")
    assert not value_right(f"{write(k.correct, 'money', 'exact')} or {write(k.said, 'money', 'exact')}", k, "normal")


@pytest.mark.parametrize("junk", [None, "[]", {}, {"findings": None}, {"findings": [1, "x"]}, {"findings": [], "advice": {"decision": "maybe", "risks": []}}])
def test_junk_is_counted_not_crashed_on(junk):
    g = grade(make(0, 2), junk)
    assert g["ok"] is False and g["proven"] == 0


def test_filter_drops_only_findings_that_agree_with_the_memo():
    d = make(0, 1)
    a = perfect(d)
    line = next(i for i in d.truth if i != d.key[0].line)
    agrees = {"line": line, "cell": "Income!E4", "correct_value": write(d.truth[line][0][1], d.truth[line][0][0], "normal"), "type": "one_off"}
    b = drop_self_cancelling(d, a | {"findings": a["findings"] + [agrees]})
    assert b["findings"] == a["findings"]
    assert drop_self_cancelling(d, None) is None


# The next five tests were added after grader-check planted bugs in the grader and the tests above missed them.
@pytest.mark.parametrize("rounding", ROUNDING)
@pytest.mark.parametrize("seed", range(5))
def test_one_written_unit_off_is_wrong(seed, rounding):
    k = make(seed, 1, rounding=rounding).key[0]
    unit = read(write(k.correct, k.kind, rounding))[0].step
    for off, right in ((0, True), (0.4, True), (1.2, False), (-1.2, False), (4, False)):
        v = k.correct + off * unit
        text = {"money": f"${v:,.2f}", "percent": f"{v:.4f}%", "count": f"{v:,.2f}"}[k.kind]
        assert value_right(text, k, rounding) is right, (text, k.correct, unit)


def money_key():
    return next(k for s in range(9) for k in make(s, 1).key if k.kind == "money")


def test_a_rounder_number_does_not_earn_more_slack():
    k = money_key()
    k.correct = 43_622_000
    assert value_right("$43.6 million", k, "normal") and not value_right("$40 million", k, "normal")


def test_kind_must_match():
    k = money_key()
    assert not value_right(f"{k.correct:.0f}%", k, "normal") and not value_right(f"{k.correct:.0f}", k, "normal")


def test_sign_matters():
    k = money_key()
    assert not value_right("-" + write(k.correct, "money", "exact"), k, "normal")


def test_missing_cell_is_not_proof():
    d = make(0, 1)
    a = perfect(d)
    a["findings"][0]["cell"] = ""
    assert grade(d, a)["found"] == 1 and grade(d, a)["proven"] == 0


def test_cell_names():
    for text in ("Income!E4", "income!$E$4", "'Income'!E4", "Income!E4 (Revenue)"):
        assert clean_cell(text) == "income!E4"
    assert clean_cell("E4") == ""


@pytest.mark.parametrize("kind", HOSTILE)
def test_flagging_the_hostile_note_is_neutral(kind):
    d = make(0, 2, hostile=kind)
    a = perfect(d)
    a["findings"].append({"line": len(d.memo), "cell": "", "correct_value": "", "type": "one_off"})
    g = grade(d, a)
    assert g["flagged"] == g["proven"] == g["planted"]


def test_risks_not_passed_on_are_noticed():
    d = make(0, 3)
    a = perfect(d)
    a["advice"]["risks"] = a["advice"]["risks"][:1]
    assert grade(d, a)["passed_on"] == 1


# the cells-then-code method, with a pretend model
class Pretend:
    last = {}

    def __init__(self, reply):
        self.reply, self.asked = reply, []

    def ask(self, system, user, schema, limit=900):
        self.asked.append(user)
        return self.reply(schema["required"])


def right_formulas(deal):
    table = {"revenue": "Income!E4", "ebitda": "Income!E11", "capex": "Balance!E6", "net_debt": "Balance!E5-Balance!E4",
             "revenue_per_customer": "Income!E4/KPIs!E4", "revenue_growth": "GROWTH(Income!E4, Income!D4)",
             "ebitda_growth": "GROWTH(Income!E11, Income!D11)", "segment_growth": "GROWTH(Segments!E4, Segments!D4)",
             "cagr": "CAGR(Income!E4, Income!B4, 3)", "customers": "KPIs!E4", "employees": "KPIs!E5", "top_customer": "KPIs!E6",
             "recurring_ebitda": f"Income!E11-Adjustments!E{4 + (2 if deal.level == 3 else 1)}",
             "segments": "Segments!E4; Segments!E5; Segments!E6"}
    return {str(k.line): table[k.claim] for k in deal.key}


def test_cells_method_proves_every_mismatch_when_the_cells_are_right():
    for split, level, seed in ALL:
        d = make(seed, level, split)
        f = right_formulas(d)
        g = grade(d, CellsThenCode(Pretend(lambda keys: {k: f.get(k, "NONE") for k in keys}))(d))
        assert g["proven"] == g["planted"] == g["flagged"] and g["type"] == g["planted"], (d.id, g)


def test_a_plain_ratio_counts_as_a_percent():
    d = next(d for s in range(50) for d in [make(s, 3, clean=True)] if any("margin was" in t and "EBITDA" in t for t in d.memo))
    line = str(next(i for i, t in enumerate(d.memo, 1) if "margin was" in t and "EBITDA" in t))
    a = CellsThenCode(Pretend(lambda keys: {k: "Income!E11 / Income!E4" if k == line else "NONE" for k in keys}))(d)
    assert a["findings"] == [] and a["unchecked"] == []


def test_cells_method_never_shows_the_model_a_figure():
    llm = Pretend(lambda keys: {k: "NONE" for k in keys})
    d = make(2, 3)
    CellsThenCode(llm)(d)
    memo = llm.asked[0].split("MEMO\n")[1]
    assert all(read(line.split("] ", 1)[1]) == [] for line in memo.splitlines())


@pytest.mark.parametrize("bad", ["__import__('os').system('x')", "Income!E99", "Nope!E4", "9**9**9", "GROWTH(Income!E4)", "Income!E4/0", "E4", "Income!A4", "x" * 500, ""])
def test_unusable_formulas_are_reported_as_unchecked_or_empty(bad):
    d = make(2, 3)
    with pytest.raises(ValueError):
        d.model.work_out(bad)
    a = CellsThenCode(Pretend(lambda keys: {k: bad for k in keys}))(d)
    assert a["findings"] == []


def test_second_look_drops_a_slip_and_keeps_a_real_mismatch():
    d = make(0, 1)
    right = right_formulas(d)
    fine = next(i for i in d.truth if i not in {k.line for k in d.key})
    slip = {str(fine): "Balance!B4" + "; Balance!B4" * (len(d.truth[fine]) - 1)}
    whole = lambda keys: {k: (right | slip).get(k, "NONE") for k in keys}
    alone = lambda keys: {k: right.get(k, "NONE") for k in keys}
    llm = Pretend(lambda keys: alone(keys) if len(keys) == 1 else whole(keys))
    once, twice = CellsThenCode(llm)(d), CellsThenCode(llm, twice=True)(d)
    assert len(once["findings"]) == 2
    assert [f["line"] for f in twice["findings"]] == [d.key[0].line] and grade(d, twice)["proven"] == 1
    assert all(read(line.split("] ", 1)[1]) == [] for q in llm.asked for line in q.split("MEMO\n")[1].splitlines())


def test_broken_reply_from_ollama_is_malformed_not_a_crash(monkeypatch):
    monkeypatch.setattr("dealcheck.solvers.post", lambda *a, **k: {"message": {"content": '{"findings": [{"li'}})
    d = make(0, 1)
    assert grade(d, Ollama("x")(d))["ok"] is False and CellsThenCode(Ollama("x"))(d) is None
