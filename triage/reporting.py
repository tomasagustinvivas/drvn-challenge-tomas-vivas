"""Build Slack text and JSON from the same validated records."""

from collections import Counter


def build_report(run_date, total, verdicts, metadata):
    if len(verdicts) != total:
        raise ValueError("Cannot publish a partial result")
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
        "classifications": verdicts,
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
