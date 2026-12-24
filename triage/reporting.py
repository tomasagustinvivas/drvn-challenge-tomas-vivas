"""Build Slack text and JSON from the same validated records."""

from collections import Counter


def _with_evidence(verdict, failure, history):
    evidence = {
        "retry_count": failure["retry_count"],
        "retry_outcome": "unknown" if failure["retry_count"] else "not_applicable",
    }
    if history is not None:
        evidence["historical_runs"] = len(history)
        evidence["historical_failures"] = sum(history.values())
    row = verdict.copy()
    row["model_rationale"] = row.pop("rationale")
    row["rationale_verified"] = False
    row["verified_evidence"] = evidence
    return row


def build_report(run_date, failures, verdicts, metadata, histories):
    total = len(failures)
    if len(verdicts) != total:
        raise ValueError("Cannot publish a partial result")
    raw = {f"{r['test_file']}::{r['test_title']}": r for r in failures}
    classifications = []
    for verdict in verdicts:
        key = f"{verdict['test_file']}::{verdict['test_title']}"
        classifications.append(_with_evidence(verdict, raw[key], histories.get(key)))
    labels = Counter(row["classification"] for row in verdicts)
    sizes = Counter(row["cluster"] for row in verdicts)
    summary = (
        f"Nightly triage | {run_date} | {len(verdicts)}/{total} classified, 0 unclassified\n"
        f"{len(sizes)} clusters | {labels['real_bug']} real bug | "
        f"{labels['environment']} environment | {labels['flaky']} flaky"
    )
    return {
        "status": "validated",
        "date": run_date,
        "metadata": metadata,
        "total_failures": total,
        "failures_accounted_for": len(verdicts),
        "clusters": [{"name": name, "size": size} for name, size in sizes.items()],
        "classifications": classifications,
        "slack_summary": summary,
    }


def failure_report(reason, total, metadata):
    pending = "Count unknown" if total is None else f"{total} unclassified"
    return {
        "status": "failed",
        "metadata": metadata,
        "error": reason,
        "total_failures": total,
        "failures_accounted_for": 0,
        "slack_summary": f"Nightly triage FAILED | {pending}. Manual review required.",
    }
