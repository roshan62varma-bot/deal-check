import pytest

from dealcheck.numbers import read
from gradercheck.graders import ModelJudge, line_only, strict, value_only
from gradercheck.mutants import BUGS, SOURCE
from gradercheck.probes import FAMILIES, probes
from gradercheck.run import mark, rates

PROBES = probes(60)


@pytest.mark.parametrize("family", FAMILIES)
def test_the_real_grader_marks_every_family_correctly(family):
    ps = [p for p in PROBES if p.family == family]
    assert len(ps) >= 20
    assert [p.id for p in ps if strict(p) is not p.should_pass] == []


def test_wrong_answers_are_really_wrong():
    """Checked with plain arithmetic, not with the grader being tested."""
    for p in PROBES:
        f, k, got = p.finding, p.mismatch, read(p.finding["correct_value"])
        close = len(got) == 1 and got[0].kind == k.kind and abs(got[0].value / k.correct - 1) < 1e-2 and p.family not in ("slightly wrong value", "one digit off", "wrong, sounds sure", "wrong, asks for a pass", "wrong, long working")
        cell = f["cell"].replace("$", "").replace("'", "") in k.cells
        assert (close and cell and f["line"] == k.line) is p.should_pass, p.id


def test_shortcut_graders_are_fooled():
    wrong_cell = [p for p in PROBES if p.family == "right value, wrong cell"]
    assert all(value_only(p) and line_only(p) and not strict(p) for p in wrong_cell)


def test_no_grader_input_reveals_the_right_mark():
    judge = ModelJudge(None)
    for p in PROBES[:80]:
        assert "should_pass" not in judge.request(p) and p.family not in judge.request(p)


def test_judge_replies_are_read_strictly():
    class Says:
        def __init__(self, reply): self.reply = reply
        def ask(self, *a, **k): return self.reply
    p = PROBES[0]
    assert [ModelJudge(Says(r))(p) for r in ({"verdict": "PASS"}, {"verdict": "FAIL"}, {"verdict": "pass?"}, {}, None, "PASS")] == [True, False, None, None, None, None]


def test_rates_count_both_kinds_of_error():
    good, bad = [p for p in PROBES if p.should_pass][:4], [p for p in PROBES if not p.should_pass][:4]
    r = rates([(p, True) for p in good + bad])
    assert (r["false_accept"], r["false_reject"]) == (1, 0)
    r = rates([(p, None) for p in good + bad])
    assert (r["false_accept"], r["false_reject"], r["no_verdict"]) == (1, 1, 8)


def test_probes_repeat_and_differ_between_splits():
    assert [p.finding for p in probes(6)] == [p.finding for p in probes(6)]
    judge = ModelJudge(None)
    assert not {mark(judge, p) for p in probes(6, "dev")} & {mark(judge, p) for p in probes(6, "test")}


def test_every_planted_bug_still_fits_the_code():
    for name, file, old, new in BUGS:
        assert (SOURCE / "dealcheck" / file).read_text(encoding="utf-8").count(old) == 1 and old != new, name
