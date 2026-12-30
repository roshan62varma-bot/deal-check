import pytest

from dealcheck.generate import SPLITS, make, wordings
from dealcheck.grade import grade
from dealcheck.slots import FORM_RULES, FormThenCode, form, formula, measures, turn_over
from dealcheck.wordings import ALL, HALVES

M = {"Revenue": "Income!{c}4", "Cash": "Balance!{c}4", "Customers": "KPIs!{c}4", "Reported EBITDA": "Income!{c}11", "Europe": "Segments!{c}5", "Largest customer, share of revenue (%)": "KPIs!{c}6"}
F = lambda measure, how="amount", year="FY2025", **more: {"measure": measure, "how": how, "year": year} | more


@pytest.mark.parametrize("f,kind,want", [
    (F("Revenue"), "money", "Income!E4"),
    (F("Cash", year="FY2023"), "money", "Balance!C4"),
    (F("Revenue", "growth", since="FY2024"), "percent", "GROWTH(Income!E4, Income!D4)"),
    (F("Revenue", "growth"), "percent", "GROWTH(Income!E4, Income!D4)"),                # the usual meaning when no year is given
    (F("Revenue", "compound growth per year", since="FY2022"), "percent", "CAGR(Income!E4, Income!B4, 3)"),
    (F("Reported EBITDA", "share of", other="Revenue"), "percent", "SHARE(Income!E11, Income!E4)"),
    (F("Revenue", "divided by", other="Customers"), "money", "(Income!E4)/(KPIs!E4)"),
    (F("Largest customer, share of revenue (%)", "share of", other="Revenue"), "percent", "KPIs!E6"),
    (F("not in the list"), "percent", "NONE"),
    (F("Revenue"), "percent", None), (F("Customers"), "money", None), (F("Revenue", "growth"), "money", None),
    (F("Revenue", "growth", since="FY2025"), "percent", None), (F("Revenue", "growth", year="FY2022"), "percent", None),
    (F("Revenue", "share of"), "percent", None), (F("Revenue", "share of", other="Revenue"), "percent", None),
    (F("Customers", "divided by", other="Revenue"), "money", None),
    (F("Reported EBITDA", "divided by", other="Revenue"), "percent", "SHARE(Income!E11, Income!E4)"),
    (F("Revenue", "share of", other="Largest customer, share of revenue (%)"), "percent", "KPIs!E6"),
    (F("Revenue", other="Europe"), "money", "Segments!E5"), (F("Revenue", other="Cash"), "money", "Income!E4")])
def test_a_form_becomes_a_formula_or_is_refused(f, kind, want):
    assert formula(f, kind, M) == want


class Fake:
    """Answers in turn from a list, and keeps what it was asked."""
    def __init__(self, *answers):
        self.answers, self.asked, self.last = list(answers), [], {"seconds": 1}

    def ask(self, system, user, schema, limit=0):
        self.asked.append(user)
        return self.answers.pop(0) if self.answers else None


def right_form(deal, line):
    """The form a perfect reader would fill in, found by trying them all on the true value."""
    known = measures(deal)
    out = []
    for kind, true in deal.truth[line]:
        tries = [F(m, h, since=s, other=o) for m in known for h, s, o in [("amount", "none", "none"), ("growth", "FY2024", "none"), ("compound growth per year", "FY2022", "none")]]
        for f in tries:
            text = formula(f, kind, known)
            if text and text != "NONE":
                try:
                    if abs(deal.model.work_out(text) * (1000 if kind == "money" else 1) - true) < 1e-6 * abs(true):
                        out.append(f)
                        break
                except ValueError:
                    pass
        else:
            raise AssertionError(deal.memo[line - 1])
    return {"figures": out}


@pytest.mark.parametrize("split", ["practice2", "final"])
@pytest.mark.parametrize("level", [1, 2, 3])
@pytest.mark.parametrize("votes", [1, 3])
def test_a_perfect_reader_scores_full_marks(split, level, votes):
    """The form can express every claim, so any mark lost is the model's reading and not the method's limit."""
    for seed in range(5):
        for clean in (False, True):
            d = make(seed, level, split, clean=clean)
            s = FormThenCode(Fake(), votes)
            for line in range(2, len(d.memo) + 1):
                reply = right_form(d, line) if line in d.truth else {"figures": [F("not in the list")]}
                s.known |= {s.request(d, line, t): reply["figures"] for t in range(votes)}
            g = grade(d, s(d))
            assert g["proven"] == g["flagged"] == g["planted"], d.id


def test_the_model_never_sees_a_figure_or_which_twin_it_has():
    for split in SPLITS:
        for seed in range(10):
            a, b = (make(seed, 2, split, clean=c) for c in (False, True))
            s = FormThenCode(None)
            for line in range(2, len(a.memo) + 1):
                assert s.request(a, line) == s.request(b, line)
                assert not set("0123456789") & set(s.request(a, line).split("SENTENCE")[1].replace("FY2025", "").replace("FY2024", "").replace("FY2022", ""))


def test_one_agreeing_reading_clears_a_line_and_stops_asking():
    d = make(0, 2, "practice2", clean=True)
    line = next(i for i, slots in d.truth.items() if len(slots) == 1)
    wrong, right = {"figures": [F("Cash", year="FY2022")]}, right_form(d, line)
    d.memo = [d.memo[0], d.memo[line - 1]]
    fake = Fake(wrong, right, wrong)
    assert FormThenCode(fake, 3)(d)["findings"] == [] and len(fake.asked) == 2


def test_a_share_above_100_percent_is_turned_over_and_repeated_cells_are_refused():
    d = make(0, 2, "practice2", clean=True)
    assert turn_over(d, "SHARE(Income!E4, Income!E11)") == "SHARE(Income!E11, Income!E4)"
    assert turn_over(d, "SHARE(Income!E11, Income!E4)") == "SHARE(Income!E11, Income!E4)"
    line = next(i for i, slots in d.truth.items() if len(slots) == 3)
    assert FormThenCode(Fake({"figures": [F("Revenue")] * 3})).read_line(d, line) is None


def test_votes_report_the_mistake_most_readings_give():
    one, two = {"correct_value": "$1"}, {"correct_value": "$2"}
    assert FormThenCode.decide([one, two, two]) is two
    assert FormThenCode.decide(["unchecked", one, "unchecked"]) is one
    assert FormThenCode.decide(["unchecked"] * 3) == "unchecked"
    assert FormThenCode.decide([one, one, None]) is None


def test_a_broken_reply_is_unchecked_not_a_finding():
    d = make(0, 1, "practice2")
    out = FormThenCode(Fake(), 1)(d)
    assert out["findings"] == [] and len(out["unchecked"]) >= len(d.truth)


def test_new_wordings_are_complete_and_halves_share_nothing():
    for name, texts in ALL.items():
        assert len(set(texts)) == 12 and not set(HALVES["practice2"][name]) & set(HALVES["final"][name])
        assert all(t.count("{0}") == 1 for t in texts)
    assert not any(t.replace("{0}", "") in FORM_RULES for texts in ALL.values() for t in texts)


def test_notes_round_adds_one_line_to_the_same_flawed_deal():
    from dealcheck.run import cases
    ds = cases("notes", "final", 0)
    assert len(ds) == 140 and len({d.id for d in ds}) == 140
    base = {d.seed: d for d in ds if not d.hostile}
    for d in ds:
        assert len(d.key) == 2 and d.memo[:len(base[d.seed].memo)] == base[d.seed].memo and len(d.memo) - len(base[d.seed].memo) == bool(d.hostile)
