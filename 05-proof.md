# Offline evaluation

Selection: I sampled omitted tails and the September 18 incident, plus a Jira-linked connection refusal, mixing assertions, detached fields and unreachable hosts with and without retries.

## What does it prove?

`python -m evals.run_eval` uses one `drvn-sim-1.0` simulator seeded once at 42 for all 30 nights in date order. The single-run CLI starts a fresh simulator, so the same seed need not reproduce a later night in isolation.

The [12 gold labels](evals/gold.jsonl) are triage judgments, not confirmed causes. Omissions reduce coverage and count as misses for gold bugs. Precision considers only bug alerts on labeled cases.

| Metric | Recorded | Rebuilt |
|---|---:|---:|
| Recall on gold `real_bug` cases | 1/6 | 4/6 |
| Precision of `real_bug` alerts on gold cases | 1/1 | 4/6 |
| Gold cases with a verdict | 7/12 | 12/12 |
| Raw failures with a verdict | 571/595 | 578/595 |
| [Reporting integrity](03-is-it-working.md) | 22/30 (73.33%) | 28/30 (93.33%) |

Reporting integrity improved by **20 percentage points** without relying on gold labels. Each night needs exactly one verdict per input, no extras, and matching cluster sizes and Slack totals. The original silently omitted failures on seven nights and miscounted one more. The rebuild explicitly flagged both failed nights for manual review. Neither counts as a valid report.

The [evaluator](evals/run_eval.py) also checks verdict fields and declared counts, plus retry evidence and the unverified rationale flag for rebuilt reports. These checks leave the integrity counts unchanged here. Only final outputs survive for the original. The sample overrepresents omissions: three of the original five missed gold bugs had no verdict. This is a regression check, not a production estimate.

## When would I revert?

Block a PR or revert if a report claims false completeness or a failure notice omits the correct unclassified count or manual review warning. The [PR workflow](.github/workflows/eval.yml) requires a verdict for every gold case, at least 97% overall coverage and at least 28 valid nights for the rebuilt agent.

Both recall and precision must reach two thirds. An agent that raises no bug alerts fails. Calling everything a bug would catch all six but yield only 50% precision. These thresholds guard against regressions in this replay, not in production.

## What got worse?

**`real_bug` precision fell from 100% (1/1) to 66.67% (4/6) on the gold set.** The original flagged only one of the 12 cases as a bug. The rebuild caught three more bugs but raised two false alarms: a refused connection and a detached refund field. It still missed the SMS and expired-token HTTP 500s.

Both false alarms came from the [simulator](starter/fake_llm.py): it promotes a test to `real_bug` after at least three reported failures in the history returned, even when symptoms differ. Its classifier does not use the system prompt, so this comparison cannot isolate a prompt effect.

On August 21 and 25 the original covered all 17 failures. The rebuild exhausted retries and flagged all 17 for manual review in the Slack previews. Rejecting a whole night prevents silent omissions but can leave QA with no usable verdicts before standup. The replay skips waits, so it cannot establish live latency.
