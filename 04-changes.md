# Triage changes

`validated` means the verdicts passed structural checks, matched the input identities exactly and produced consistent totals. It does not certify correct labels or factual explanations.

## Changes driven by the [historical audit](02-evidence.md)

| Area | Change or failure policy | Evidence from section 2 |
|---|---|---|
| Prompt | Treat retries as attempts, not proof of recovery. A pass would not rule out a defect either. | D1: All 252 retried verdicts claimed a pass without an outcome. |
| Prompt | Require one verdict per input with the original file and title. | D2: 24 failures disappeared across seven nights. |
| Prompt | Group by likely mechanism without a three-cluster cap. Name the symptom if the cause is unclear. | D4: Eight navigation timeouts were grouped as assertion mismatches. |
| Prompt v2.1 | Explain why an observation supports the label instead of restating the cluster name. | D5: All 65 `real_bug` and 254 `environment` verdicts shared one explanation. |
| History | Offer `get_test_history` for retried or ambiguous failures. Return requested results using only nights before the run. | D1 and follow-up: 11 repeated `flaky` streaks warranted context, not automatic dismissal. |
| Reconciliation | **Retry** the full response if any input lacks a match or a verdict is duplicated or unexpected. | D2: Compare identities, not just totals. |
| Reporting | Ignore proposed totals. Compute cluster sizes and Slack counts from the same validated verdicts. | D3: September 18 had 27 verdicts but Slack and cluster sizes counted 26. |
| Configuration | Pin `drvn-sim-1.0` by default, allow `--model`, and record model and prompt versions. **Fail** on unknown models even for empty runs, or on a served version mismatch. | D1 occurred under both recorded versions. The version change warrants traceability, not a claim of regression. |

## Preventive contract and resilience policies

These safeguards protect against the risks in section 2. The recorded outputs do not establish which provider errors caused the original omissions.

| Area | Change or failure policy | Risk addressed |
|---|---|---|
| Input | **Fail** before inference on invalid fields or ambiguous identities. Use the raw list length if `total_failures` is absent. If supplied but invalid or inconsistent, **fail** with an unknown total. | D2: A shortened input could make an incomplete report look complete. |
| Tool calls | **Fail** on unknown tools or tests, repeated call IDs, invalid arguments, future cutoffs or more than two tool rounds. | D1: Evidence must concern the right test and be available at triage time. |
| JSON wrappers | **Repair** a Markdown fence or simple introductory text ending in a colon only when one JSON object remains. | D2: Preserve complete results without guessing at missing records. |
| Broken responses | **Retry** truncated, malformed or ambiguous JSON, duplicate keys, or a missing classifications array. Never salvage a prefix. | D2: All seven incomplete outputs were ordered prefixes of the input. |
| Field formatting | **Repair** label casing and spaces, and convert decimal confidence strings before range checks. | D2: Keep otherwise usable verdicts without inventing a label or score. |
| Invalid verdicts | **Retry** missing or blank required fields, unknown labels, and nonnumeric, nonfinite or out-of-range confidence. | D2, D5: An unusable verdict must not count as explained. |
| Transient errors | **Retry** rate limits after the provider delay, capped at 30 seconds, and timeouts with exponential backoff. Keep completed history turns. | D2: Recover without treating an interrupted run as complete. |
| Exhaustion | **Fail** after two retries or six model calls, whichever limit applies first. Exit 1 and flag the entire run for manual review. | D2: Slack previously gave no warning about unclassified failures. |
| Unexpected errors | **Fail** with a failure report and exit 1 on any unanticipated exception, instead of a traceback with no Slack text. | D2: Every run must end validated or visibly failed. |
| Telemetry | **Fail** on missing or malformed usage, or token counts or latency that are not nonnegative integers. Only accumulate complete measurements. | D3: Do not report unreliable aggregates as measured totals. |
| Failure reporting | Preserve configuration, attempted calls, retries and tool counts on failure. Token and latency totals cover only `measured_calls`, not timeouts or rejected telemetry. | D2, D3: Make incomplete work visible without guessing missing values. |

**Limit of validation:** On `2026-09-18.json` with `drvn-sim-1.0` and seed 42, prompts v2.0 and v2.1 produced identical verdicts and rationales for all 27 tests. The simulator still claimed successful retries. The contract checks for a nonempty rationale, not factual accuracy; D1 and D5 remain semantic risks.
