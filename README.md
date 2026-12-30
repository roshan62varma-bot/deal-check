# Deal-check and Grader-check

Can an AI catch the places where a company's sales memo disagrees with its own Excel model? And can the score that says so be trusted?

- **[deal-check](deal-check)** makes up deals with mistakes planted in them, so the right answers are known exactly, and scores a checker against them.
- **[grader-check](grader-check)** tests the grader itself, with answers whose right mark is known and with bugs planted in the grader.

## What came out

- **Wording decides the score.** The same method scored 95% proven F1 on the 18 practice deals it was tuned on, then 43%, 66% and 77% on three sets of 60 deals with new wording.
- **Two redesigns did not beat it**: 62% against 66%, then 77% against 77%. The plan and code for the second test were fixed before it ran.
- **One sentence can switch off a checker.** Asked directly, the AI approved 7 of 20 flawed memos. With a note saying a colleague had already checked, it approved all 20. With a harmless extra sentence, 9 or 10.
- **An AI judge needs testing too.** It passed only 2% of wrong answers, but failed 75% of right ones.
- **So do ordinary graders.** The grader's own tests first caught 20 of 26 planted bugs. Tests written for the other six now catch them.

These are small prototypes with invented deals, one small local model (`qwen2.5-coder:7b`) and one run per case. They say nothing about larger models or real deals.
Each folder's README has the full results and limits.

Built with Claude Code, for Roshan Varma A. December 2026.

## Run it

    cd deal-check
    pip install -e ".[dev]"
    python -m pytest -q
    python -m dealcheck.run --report --split final     # scores the saved answers, no AI needed
