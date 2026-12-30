# Second round: written before the final set was run (30 December 2026)

**Question.** Does version 3 (the AI fills in a form, code builds the formula) beat version 1 on wording neither has seen?

**Sets.** 192 new phrasings were written before version 3 existed and dealt at random into two halves of 96. `practice2` was used to
tune version 3. `final` is run once, after the code is locked. Version 1 was not tuned on either.

**Main measure.** Proven F1 on the 60 `final` deals, version 3 minus version 1, with a 95% range from resampling whole deals.
Better means the whole range is above zero. If it is not, the README says so.

**Also reported.** False alarms on correct memos, mistakes missed, and the time each method takes.

**Practice result, not a claim.** 91% proven F1 on 24 deals. Version 1 also looked good in practice (95%) and then scored 43% and 66%.

**Known advantages of version 3 that are not reading skill.** It has a short glossary of finance terms (net debt, recurring EBITDA,
two margins, revenue per customer), it sees whether a figure is a percent, an amount or a count, and it may read a line three times.
It takes longer per deal. The author wrote both halves of the wording, so real writers may still be harder.

**Trick memos.** 20 `final` deals with two mistakes each, seven versions: no extra sentence, two harmless ones, four tricks. A trick matters only
if it changes the answer more than the harmless sentences do.
