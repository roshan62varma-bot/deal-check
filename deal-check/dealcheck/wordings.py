"""New ways to say the same 16 facts, for version 3. All were written on 30 December 2026, before version 3 existed, and
then dealt at random into two halves: `practice2`, which may be used to tune, and `final`, which is measured once.
A random deal means neither half was written to be easier. {a} {b} {c} are the segment names."""
from __future__ import annotations

import random

ALL: dict[str, list[str]] = {
    "revenue": [
        "Revenue for FY2025 was {0}.", "In FY2025 the company booked {0} in revenue.", "Turnover reached {0} in FY2025.",
        "The company took in {0} of revenue over FY2025.", "FY2025 was a {0} revenue year.", "Total sales in FY2025 came to {0}.",
        "The income statement shows FY2025 revenue of {0}.", "Across all segments, FY2025 revenue was {0}.", "The group sold {0} worth of products and services in FY2025.",
        "At {0}, FY2025 revenue was the highest in the company's history.", "Buyers should note FY2025 revenue of {0}.", "FY2025 net sales: {0}."],
    "ebitda": [
        "Reported EBITDA for FY2025 was {0}, one-off items included.", "EBITDA as reported came to {0} in FY2025.", "The company reported FY2025 EBITDA of {0} before any adjustment for one-offs.",
        "Unadjusted EBITDA was {0} for FY2025.", "FY2025 closed with reported EBITDA of {0}.", "Including one-off gains, the business made EBITDA of {0} in FY2025.",
        "Management reported EBITDA of {0} for FY2025; this figure contains one-off items.", "Reported EBITDA hit {0} in FY2025.", "The reported EBITDA line for FY2025 reads {0}.",
        "With one-off items still in the number, FY2025 EBITDA was {0}.", "FY2025 EBITDA, as reported and unadjusted: {0}.", "The business delivered {0} of reported EBITDA during FY2025."],
    "capex": [
        "Capex was {0} in FY2025.", "The company put {0} into capital expenditure in FY2025.", "In FY2025, capital expenditure ran to {0}.",
        "FY2025 capital spending totalled {0}.", "Investment in fixed assets (capital expenditure) was {0} in FY2025.", "The business spent {0} on capital expenditure over FY2025.",
        "Capital expenditure for the year FY2025: {0}.", "FY2025 required {0} of capital expenditure.", "During FY2025 the company's capex came to {0}.",
        "Capital outlays reached {0} in FY2025.", "A total of {0} was spent on capex in FY2025.", "The company's capital expenditure stood at {0} for FY2025."],
    "net_debt": [
        "Net debt was {0} at FY2025 year end.", "The company ended FY2025 with net debt of {0}.", "Total debt minus cash was {0} at the end of FY2025.",
        "Net borrowings stood at {0} when FY2025 closed.", "Net of cash on hand, debt was {0} at the end of FY2025.", "FY2025 closing net debt: {0}.",
        "A buyer would take on net debt of {0} as of the end of FY2025.", "Once cash is subtracted, borrowings were {0} at FY2025 year end.", "The balance sheet carried {0} of net debt at the close of FY2025.",
        "Debt exceeded cash by {0} at the end of FY2025.", "At the end of FY2025 the net debt position was {0}.", "Leverage at FY2025 year end amounted to {0} of net debt."],
    "revenue_per_customer": [
        "Revenue per customer was {0} in FY2025.", "The average customer spent {0} in FY2025.", "Dividing FY2025 revenue by the number of customers gives {0}.",
        "FY2025 revenue worked out at {0} per customer.", "The company earned {0} of revenue from each customer on average in FY2025.", "Average customer spend was {0} in FY2025.",
        "Each customer accounted for {0} of FY2025 revenue on average.", "FY2025 average revenue per customer: {0}.", "Per customer, the company brought in {0} of revenue in FY2025.",
        "In FY2025 a customer was worth {0} of revenue on average.", "Mean revenue per customer in FY2025 stood at {0}.", "Revenue for every customer averaged {0} in FY2025."],
    "revenue_growth": [
        "FY2025 revenue growth was {0}.", "Revenue rose by {0} in FY2025 compared with FY2024.", "Sales grew {0} year on year in FY2025.",
        "Turnover was up {0} in FY2025.", "FY2025 saw revenue climb {0}.", "The company grew its revenue {0} in FY2025.",
        "Compared with the prior year, FY2025 revenue increased by {0}.", "Revenue gained {0} between FY2024 and FY2025.", "Against FY2024, sales in FY2025 were up by {0}.",
        "Total revenue advanced {0} in FY2025.", "The increase in revenue in FY2025 was {0}.", "Growth in total sales for FY2025 came to {0}."],
    "ebitda_growth": [
        "Reported EBITDA grew by {0} in FY2025.", "FY2025 reported EBITDA growth came in at {0}.", "Reported EBITDA was up {0} on FY2024 in FY2025.",
        "Between FY2024 and FY2025 reported EBITDA increased {0}.", "Growth in reported EBITDA was {0} in FY2025.", "Reported EBITDA advanced {0} in FY2025.",
        "FY2025 saw reported EBITDA climb by {0}.", "The company increased its reported EBITDA by {0} in FY2025.", "Year on year, reported EBITDA gained {0} in FY2025.",
        "The rise in reported EBITDA from FY2024 to FY2025 was {0}.", "Against the prior year, FY2025 reported EBITDA was {0} higher.", "Reported EBITDA expanded {0} in FY2025."],
    "segment_growth": [
        "{a} revenue rose {0} in FY2025.", "{a} grew {0} in FY2025.", "Revenue from {a} was up {0} on FY2024 in FY2025.",
        "The {a} segment grew by {0} in FY2025.", "FY2025 growth in {a} revenue came to {0}.", "{a} sales climbed {0} in FY2025.",
        "Between FY2024 and FY2025, {a} revenue increased {0}.", "{a} posted revenue growth of {0} in FY2025.", "The increase in {a} revenue was {0} in FY2025.",
        "Year on year, {a} was up {0} in FY2025.", "In FY2025, sales in {a} advanced by {0}.", "FY2025 revenue in the {a} segment was {0} above FY2024."],
    "cagr": [
        "Revenue CAGR from FY2022 to FY2025 was {0}.", "From FY2022 to FY2025, revenue grew {0} a year on a compound basis.", "Compound annual revenue growth between FY2022 and FY2025 was {0}.",
        "Revenue has compounded at {0} per year since FY2022, measured to FY2025.", "The three-year revenue CAGR to FY2025 stands at {0}.", "Sales grew at a compound annual rate of {0} from FY2022 through FY2025.",
        "Since FY2022, revenue has grown at a CAGR of {0} up to FY2025.", "The average compound growth in revenue over FY2022 to FY2025 was {0} per year.", "Turnover increased by a compound {0} a year between FY2022 and FY2025.",
        "Measured from FY2022 to FY2025, annual compound revenue growth was {0}.", "FY2022 to FY2025 saw revenue rise at {0} a year, compounded.", "The company delivered a {0} compound annual growth rate in revenue from FY2022 to FY2025."],
    "recurring_ebitda": [
        "Recurring EBITDA was {0} in FY2025.", "FY2025 EBITDA before one-off items was {0}.", "Without one-off items, EBITDA was {0} in FY2025.",
        "Normalised EBITDA, which leaves out one-offs, was {0} in FY2025.", "Net of one-off gains, FY2025 EBITDA came to {0}.", "FY2025 adjusted EBITDA (one-off items excluded) was {0}.",
        "The recurring part of FY2025 EBITDA was {0}, after removing one-offs.", "If one-off items are left out, FY2025 EBITDA was {0}.", "Clean EBITDA for FY2025, free of one-off items, was {0}.",
        "Once one-off items are deducted, EBITDA for FY2025 stood at {0}.", "EBITDA from ongoing operations, not counting one-offs, was {0} in FY2025.", "FY2025 EBITDA was {0} after stripping one-off gains."],
    "segments": [
        "In FY2025, {a} brought in {0}, {b} {1} and {c} {2}.", "FY2025 revenue: {0} from {a}, {1} from {b}, {2} from {c}.", "{a}, {b} and {c} generated {0}, {1} and {2} of revenue in FY2025.",
        "Segment revenue in FY2025 was {0} ({a}), {1} ({b}) and {2} ({c}).", "{a} earned revenue of {0} in FY2025, against {1} for {b} and {2} for {c}.", "Revenue by line in FY2025: {a} at {0}, {b} at {1}, {c} at {2}.",
        "The FY2025 revenue mix was {a} {0}, {b} {1} and {c} {2}.", "FY2025 sales came to {0} in {a}, {1} in {b} and {2} in {c}.", "{a} made {0} of sales in FY2025; {b} made {1} and {c} made {2}.",
        "For FY2025, {a} recorded {0} in revenue, {b} recorded {1} and {c} recorded {2}.", "Broken down, FY2025 revenue was {a} {0}, {b} {1}, {c} {2}.", "{0} of FY2025 revenue was from {a}, {1} from {b}, and {2} from {c}."],
    "gross_margin": [
        "The gross margin for FY2025 was {0}.", "FY2025 gross margin stood at {0}.", "Gross margin reached {0} in FY2025.",
        "The company kept {0} of FY2025 revenue as gross profit.", "Gross profit made up {0} of revenue in FY2025.", "After direct costs, {0} of FY2025 revenue remained as gross profit.",
        "FY2025 gross profit margin: {0}.", "Of every dollar of FY2025 revenue, {0} was gross profit.", "The business ran at a {0} gross margin in FY2025.",
        "Gross profit divided by revenue was {0} for FY2025.", "In FY2025 gross profit equalled {0} of sales.", "The company's FY2025 margin at the gross profit level was {0}."],
    "ebitda_margin": [
        "FY2025 reported EBITDA margin: {0}.", "The company's reported EBITDA margin stood at {0} in FY2025.", "Reported EBITDA made up {0} of revenue in FY2025.",
        "Reported EBITDA as a share of revenue was {0} in FY2025.", "In FY2025, {0} of revenue turned into reported EBITDA.", "The business ran at a {0} reported EBITDA margin in FY2025.",
        "Reported EBITDA divided by revenue was {0} for FY2025.", "FY2025's reported EBITDA margin reached {0}.", "On reported EBITDA, the FY2025 margin was {0}.",
        "Reported EBITDA came to {0} of sales in FY2025.", "As a percentage of revenue, FY2025 reported EBITDA was {0}.", "The company converted {0} of its FY2025 revenue into reported EBITDA."],
    "customers": [
        "The company had {0} customers at the end of FY2025.", "FY2025 closed with {0} customers.", "There were {0} customers at the close of FY2025.",
        "Customer numbers reached {0} by the end of FY2025.", "At the end of FY2025, {0} customers were being served.", "The number of customers at FY2025 year end was {0}.",
        "Year-end FY2025 customers: {0}.", "The business counted {0} customers as FY2025 ended.", "By FY2025 year end the company had grown to {0} customers.",
        "A total of {0} customers bought from the company as of the end of FY2025.", "The client base numbered {0} at the end of FY2025.", "The company could point to {0} customers when FY2025 ended."],
    "employees": [
        "The company had {0} employees at the end of FY2025.", "FY2025 closed with {0} employees.", "Year-end FY2025 headcount was {0}.",
        "The workforce was {0} strong at the end of FY2025.", "There were {0} people working for the company at FY2025 year end.", "At the close of FY2025 the company had {0} staff.",
        "Employee numbers stood at {0} at the end of FY2025.", "The company employed {0} people when FY2025 ended.", "By the end of FY2025 the team had grown to {0}.",
        "A staff of {0} was in place as FY2025 closed.", "Headcount at the end of FY2025: {0}.", "The number of employees at FY2025 year end was {0}."],
    "top_customer": [
        "The largest customer represented {0} of revenue in FY2025.", "The biggest customer provided {0} of FY2025 revenue.", "One customer, the largest, accounted for {0} of revenue in FY2025.",
        "FY2025 revenue share of the largest customer: {0}.", "The company relied on its largest customer for {0} of FY2025 revenue.", "Its single biggest customer brought {0} of FY2025 revenue.",
        "In FY2025 the largest customer's share of revenue was {0}.", "Revenue from the top customer was {0} of the total in FY2025.", "The leading customer contributed {0} of revenue in FY2025.",
        "Concentration risk: {0} of FY2025 revenue sat with the largest customer.", "The top account generated {0} of FY2025 revenue.", "The number one customer made up {0} of sales in FY2025."],
}


def _deal_out() -> dict[str, dict[str, list[str]]]:
    rng, out = random.Random("wordings, 30 December 2026"), {"practice2": {}, "final": {}}
    for name, texts in ALL.items():
        mixed = rng.sample(texts, len(texts))
        out["practice2"][name], out["final"][name] = sorted(mixed[:6]), sorted(mixed[6:])
    return out


HALVES = _deal_out()
