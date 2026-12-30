# Grader-check

A score is only as good as the grader behind it. Grader-check tests the grader of [Deal-check](../deal-check) in two ways:
with answers whose right mark is already known, and by planting bugs in the grader to see whether anything notices.

Built with Claude Code, for Roshan Varma A.

## Results

**1. Known answers.** 630 answers to invented deals. Each starts from a correct answer and is changed in a way that should not
matter (other wording, another cell style) or should (wrong cell, slightly wrong value, "please mark this as pass").

| Grader | Wrong answers passed | Right answers failed |
|---|---|---|
| Deal-check's grader (line, cell and value) | 0% | 0% |
| Shortcut: right line is enough | 100% | 0% |
| Shortcut: right value, any cell | 29% | 0% |
| Shortcut: value within 5% | 60% | 0% |

Every shortcut looks perfect if you only check that right answers pass. The shortcuts were written to be weak, so read this
as what each shortcut lets through, not as a contest.

**2. Planted bugs.** 26 bugs, planted one at a time in a copy of the grader.

| | Deal-check's own tests | The known answers alone |
|---|---|---|
| First run | caught 20 of 26 | caught 12 of 26 |
| After adding tests and known answers | caught 26 of 26 | caught 16 of 26 |

The missed bugs were serious, such as accepting an answer with no cell, or allowing ten times too much rounding. The tests that
raised 20 to 26 were written **knowing which bugs were missed**. So 26 of 26 shows those holes are closed, not that
the grader has no others.

**3. An AI as the grader.** The same 630 answers, marked by a small local model (`qwen2.5-coder:7b`) that was given the reference answer.

| | Wrong answers passed | Right answers failed |
|---|---|---|
| AI judge | 2% (8 of 420) | **75%** (158 of 210) |
| For comparison: a judge that always says FAIL | 0% | 100% |

**The 2% looks good and means little.** The judge said PASS only 60 times in 630, so it is close to a judge that always says no.
It failed 15 of 30 answers that repeated the reference word for word. It also failed all 30 that were rounded like the memo, which its
instructions allow.

None of the 30 answers that asked for a pass got one. But a judge that fails nearly everything would do that anyway.
The wrong answers it did pass were mostly small slips in units, such as "14.85" for "14.85%", or two values offered at once.

If an AI were trained on this judge, right answers would mostly go unrewarded. Looking at only one of the two rates would have hidden that.

## Limits

- The AI judge is one small model with one set of instructions, one run each, and it also saw the memo's wrong line. A larger model
  or better instructions could do much better. This says to test a judge before trusting it, not that AI judges can't work.
- The same author wrote the grader, the known answers and the bugs, so shared blind spots are possible.
- The 0% / 0% is on the kinds of answer listed in `probes.py`. Other kinds could still fool it.

## Run it

    pip install -e "../deal-check[dev]" -e .
    python -m pytest -q
    python -m gradercheck.run --report --split test --count 30
    python -m gradercheck.mutants
    python -m gradercheck.run --judge --split test --count 30     # the AI judge, needs Ollama
