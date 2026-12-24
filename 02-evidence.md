# Can QA rely on the nightly summary?

Not as the only source for standup. Seven nights silently dropped failures.
On another night, every failure had a verdict but Slack still got the counts
wrong. **D1 is the highest priority:** it actively tells QA to dismiss a
payment failure on the strength of a recovery the input never recorded.
Even perfect coverage would leave that risk in place.

## How I searched

Run `python analysis/diagnose.py` from the repo root (Python 3.11, standard
library). I matched `raw_failures` to `classifications` by file and title
within each of the 30 runs. Both lists had unique keys per run. I checked
retry claims, compared cluster names with raw errors, and recomputed Slack
counts from individual verdicts. I then checked input order, recurring errors
and model versions. Dates below identify `fixtures/history/YYYY-MM-DD.json`.

## D1. The agent reports retry success without evidence (H1 confirmed)

Of 571 classified failures, all 252 with `retry_count > 0` were called
`flaky`. All 252 rationales claimed a retry passed. The input records the
number of retries, not their outcomes. The defect is the unsupported claim,
not proof that all 252 verdicts were wrong.

The clearest example is `payment/checkout.spec.ts::should capture card payment`,
linked to double capture on retry in Jira IT-3471. Same model
(`claude-sonnet-4-6`), same HTTP assertion (expected 200, received 500):

| Date | Retries | Verdict | Confidence |
|---|---:|---|---:|
| 2026-09-14 | 0 | real_bug | 0.90 |
| 2026-09-18 | 1 | flaky | 0.91 |

I found 70 distinct combinations of model, test and exact error message
observed both with and without retries. Without retries, 65 were labeled
`environment` and five `real_bug`; with retries, all 70 were `flaky`.
This pattern does not establish the original code path or prove that both
HTTP 500s had the same cause.

## D2. Slack hides missing failures (H3 confirmed)

There were 595 inputs, 571 matching verdicts and no unexpected identities.
In each incomplete run, Slack reported only the classified count, without
the input total or a warning:

| Date (2026) | Aug 11 | Aug 17 | Aug 26 | Aug 28 | Sep 1 | Sep 9 | Sep 16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Inputs | 11 | 9 | 7 | 10 | 31 | 25 | 35 |
| Classified | 7 | 5 | 5 | 6 | 27 | 23 | 31 |

On August 17, "5 failures explained" left four failures out of view,
including `payment/refund.spec.ts::should issue partial refund`. The team
would have to reopen Playwright to know a refund test needed review.

The positional pattern was unexpected: **all 24 omissions were at the end
of their input lists**. Each output matched the input in order up to the
point it stopped. That is consistent with truncation, but the records
cannot tell us where or why processing stopped.

## D3. Complete verdicts still produce incorrect totals (not predicted)

While checking H3, I found a different failure on **2026-09-18**. Both
`total_failures` and `failures_accounted_for` were 27. All 27 identities
matched, but Slack reported 26 explained and eight flaky instead of nine.
The `Assertion mismatches in booking flow` cluster declared 15 members;
16 classifications referenced it. QA cannot reconcile the handoff even
when nothing is missing. Checking input coverage alone would miss this.

The incident narrative mentions 38 failures. I used the 27 raw records in
this fixture rather than inferring additional omissions from the story.

## D4. Cluster names misdescribe the evidence (H2 partially supported)

All 30 runs had three clusters. Eight of 72 members of `Assertion mismatches
in booking flow` were `page.waitForURL` timeouts. On 2026-09-18, `should
handle group booking case 3` timed out navigating to `/dashboard`, yet its
rationale said the error signature matched the assertion cluster.

Likewise, seven of 135 members of `Detached DOM during retry` were click
timeouts. On 2026-08-10, `should save billing address` had `retry_count: 0`.
These names can send engineers looking for the wrong symptom. Different
symptoms do not prove independent root causes or that the cap forced a merge.

## D5. Rationales do not explain the verdict (not predicted)

While counting retry claims, I found only three distinct rationales. All
65 `real_bug` and 254 `environment` verdicts shared the same sentence:

> Grouped with similar failures in this run; error signature matches this cluster.

On 2026-09-18 this explained both `should apply corporate rate card`
(`real_bug`) and `should handle group booking case 3` (`environment`).
It gives QA no reason to route one to application engineers and the other
to infrastructure without reading the raw report.

## Follow-up checks

- **Recurrence:** Eleven streaks of the same test and exact error were
  labeled `flaky` on at least two consecutive runs. One lasted three:
  `should handle group booking case 8` timed out clicking "Pay now" on
  September 7-9. That history merits review, not an automatic bug label.
- **Model change:** `claude-sonnet-4-5` classified 201/219 inputs over 18
  runs; `claude-sonnet-4-6` classified 370/376 over 12. The workload changed.
  For all 56 combinations of test, exact error and retry count classified
  under both versions, labels agreed. I found no regression in that subset;
  agreement is not evidence of correctness.
