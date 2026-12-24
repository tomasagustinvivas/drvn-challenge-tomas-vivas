"""Audit the frozen nightly records offline with Python 3.11+."""

import json
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def index(rows):
    # The frozen data has unique identities within each list; never overwrite one.
    result = {}
    for row in rows:
        key = f"{row['test_file']}::{row['test_title']}"
        if key in result:
            raise ValueError(f"Duplicate test: {key}")
        result[key] = row
    return result


def compare(groups, left, right):
    """Count each matched signature once, retaining conflicting labels if any."""
    return Counter(
        (tuple(sorted(labels[left])), tuple(sorted(labels[right])))
        for labels in groups.values()
        if left in labels and right in labels
    )


def main():
    issues = json.loads((ROOT / "jira/escaped_bugs.json").read_text(encoding="utf-8"))
    totals = Counter()
    retries = Counter()
    versions = defaultdict(Counter)
    by_retry = defaultdict(lambda: defaultdict(set))
    by_version = defaultdict(lambda: defaultdict(set))
    rationales = Counter()
    streaks = {}
    repeated = Counter()
    for path in sorted((ROOT / "fixtures/history").glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        date = run["date"]
        totals["runs"] += 1
        try:
            raw = index(run["raw_failures"])
            output = index(run["classifications"])
        except ValueError as error:
            print(date, error, "- failed integrity; skipping ambiguous matches")
            streaks.clear()
            continue
        missing = raw.keys() - output.keys()
        extra = output.keys() - raw.keys()
        totals.update(inputs=len(raw), missing=len(missing), extra=len(extra))
        model = run["model_version"]
        versions[model].update(runs=1, inputs=len(raw), classified=len(output))
        totals["three_clusters"] += len(run["clusters"]) == 3
        totals["ordered_prefix"] += list(output) == list(raw)[:len(output)]
        if missing or extra:
            totals["incomplete_runs"] += 1
            print(date, len(raw), "inputs;", run["slack_summary"], "missing:", sorted(missing), "extra:", sorted(extra))

        labels = Counter(c["classification"] for c in output.values())
        sizes = Counter(c["cluster"] for c in output.values())
        declared = {c["name"]: c["size"] for c in run["clusters"]}
        expected = (f"{len(sizes)} clusters. {labels['real_bug']} real bug, "
                    f"{labels['environment']} environment, {labels['flaky']} flaky. "
                    f"{len(output)} failures explained.")
        clusters_match = len(declared) == len(run["clusters"]) and sizes == declared
        if not clusters_match or expected != run["slack_summary"]:
            print(date, "computed:", expected, dict(sizes), "declared:", declared, run["slack_summary"])
        elif not missing and not extra:
            totals["intact_reports"] += 1

        current = {}
        for key, failure in raw.items():
            if key not in output:
                continue
            verdict = output[key]
            count = failure["retry_count"]
            retried = count > 0
            label = verdict["classification"]
            signature = (key, failure["error_message"])
            by_retry[model, signature][retried].add(label)
            by_version[signature, count][model].add(label)
            rationales[label, verdict["rationale"]] += 1
            if label == "flaky":
                length = streaks.get(signature, 0) + 1
                current[signature] = length
                if length >= 2:
                    repeated[length] += 1
                if length >= 3:
                    print("Flaky streak:", length, date, signature)
            if key == "payment/checkout.spec.ts::should capture card payment" and "Received: 500" in signature[1]:
                print("Payment 500:", date, model, count, label, verdict["confidence"])
            claim = "passed on a retry" in verdict["rationale"].lower()
            retries[retried, verdict["classification"], claim] += 1
            if verdict["cluster"] == "Assertion mismatches in booking flow":
                totals["assertion_cluster"] += 1
                if failure["error_message"].startswith("TimeoutError: page.waitForURL"):
                    totals["url_timeouts_in_assertions"] += 1
            if verdict["cluster"] == "Detached DOM during retry":
                totals["dom_cluster"] += 1
                if failure["error_message"].startswith("TimeoutError: locator.click"):
                    totals["click_timeouts_in_dom"] += 1
        streaks = current

        # A linked test on the report date is a lead, not a label for every occurrence.
        for issue in issues:
            if issue["reported"] == date:
                key = issue["linked_test"]
                verdict = output.get(key, {})
                print(date, issue["jira"], key, "in input:", key in raw,
                      verdict.get("classification"), verdict.get("confidence"))

    print("Retried, verdict, claimed pass:", dict(retries))
    print("No retry vs retry:", compare(by_retry, False, True))
    print("Flaky streaks reaching each length:", dict(repeated))
    print("Rationales by label:", dict(rationales))
    for model, counts in versions.items():
        print(model, dict(counts))
    print("Matched versions (4-5 vs 4-6):", compare(by_version, "claude-sonnet-4-5", "claude-sonnet-4-6"))
    print("Totals:", dict(totals))
    passed, runs = totals["intact_reports"], totals["runs"]
    if not runs:
        raise ValueError("No nightly reports found")
    print(f"Reporting integrity: {passed}/{runs} ({passed / runs:.2%})")


if __name__ == "__main__":
    main()
