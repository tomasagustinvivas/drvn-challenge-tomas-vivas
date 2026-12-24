# Is it working?

I would keep the raw report in the standup workflow. We can show that Slack
silently leaves failures out. We cannot tell how often the verdicts are right.

## Reporting integrity: 22 of 30 nightly reports passed (73.33%)

I scored one report per night because that is what QA uses at standup.
A report passes only if every input has exactly one verdict by file and
title, there are no extra verdicts, cluster sizes match their membership,
and Slack totals match the individual verdicts.

Seven reports omitted failures. One more (September 18) had every verdict
but reported incorrect totals. Run `python analysis/diagnose.py` to reproduce.
This measures structural reliability, not accuracy: a report can pass every
check and still dismiss a real bug.

## What the six escapes tell us

I matched each Jira `linked_test` to the run on its `reported` date. Four
appeared: IT-3390 was labeled `environment`; IT-3418, IT-3455 and IT-3471
were labeled `flaky`. IT-3312 and IT-3466 were absent from the raw failures
that night, so I would not count them as agent omissions.

None of the four verdicts would have flagged the linked test as a real bug
that night. That is a reason to review those decisions, not a recall estimate.
Jira lists only escapes, not bugs caught before release. The report date may
also differ from the failure date, and the same test can fail for other
reasons. These records cannot establish that the agent caused an escape.
