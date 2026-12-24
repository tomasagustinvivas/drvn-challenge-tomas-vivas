# Nightly triage

Run from the repository root with Python 3.11+. No packages, network or API keys required.

- `python analysis/diagnose.py` audits the 30 frozen reports and Jira links.
- `python -m triage run fixtures/history/2026-09-18.json` prints JSON and a Slack preview; nothing is posted.
- `python -m evals.run_eval` compares recorded and rebuilt outputs offline and exits 1 on regression.

See [agent contract](04-changes.md), [evaluation and CI](05-proof.md) and [deferred work](NOTES.md).
