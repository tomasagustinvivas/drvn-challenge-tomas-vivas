"""Replay all nights offline: python -m evals.run_eval"""

import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from analysis.diagnose import index
from starter.fake_llm import FakeLLM
from triage.agent import run_triage
from triage.contract import LABELS, validate_output


ROOT = Path(__file__).resolve().parents[1]
SEED = 42
FLOORS = {
    "real_bug recall": 4 / 6,
    "real_bug precision": 2 / 3,
    "gold coverage": 1.0,
    "overall coverage": 0.97,
    "valid reports": 28 / 30,
}


def load_gold():
    gold = {}
    for line in (ROOT / "evals/gold.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        key = row["date"], row["test_id"]
        if key in gold or row["label"] not in LABELS or not row["why"].strip():
            raise ValueError(f"Invalid or duplicate gold case: {key}")
        gold[key] = row["label"]
    if len(gold) < 10 or set(gold.values()) != LABELS:
        raise ValueError("Need at least ten cases covering all three labels")
    return gold


def valid_report(run, report, original):
    rows = report["classifications"]
    expected = {(r["test_file"], r["test_title"]) for r in run["raw_failures"]}
    model_rows = rows
    if not original:
        raw = index(run["raw_failures"])
        model_rows = []
        for test, row in index(rows).items():
            if test not in raw or "rationale" in row or row.get("rationale_verified") is not False:
                return False
            evidence = row.get("verified_evidence", {})
            retries = raw[test]["retry_count"]
            outcome = "unknown" if retries else "not_applicable"
            if evidence.get("retry_count") != retries or evidence.get("retry_outcome") != outcome:
                return False
            model_rows.append(dict(row, rationale=row.get("model_rationale")))
    try:
        validate_output(json.dumps({"classifications": model_rows}), expected)
    except ValueError:
        return False

    labels = Counter(r["classification"] for r in rows)
    sizes = Counter(r["cluster"] for r in rows)
    clusters = report["clusters"]
    declared = {c["name"]: c["size"] for c in clusters}
    if original:
        slack = (f"{len(sizes)} clusters. {labels['real_bug']} real bug, "
                 f"{labels['environment']} environment, {labels['flaky']} flaky. "
                 f"{len(rows)} failures explained.")
    else:
        slack = (f"Nightly triage | {run['date']} | {len(rows)}/{len(expected)} classified, "
                 f"0 unclassified\n{len(sizes)} clusters | {labels['real_bug']} real bug | "
                 f"{labels['environment']} environment | {labels['flaky']} flaky")
    return (labels.keys() <= LABELS and len(declared) == len(clusters)
            and declared == sizes and report["slack_summary"] == slack
            and report["total_failures"] == report["failures_accounted_for"] == len(expected))


def score(name, runs, reports, gold):
    original = name == "Recorded"
    predictions = {}
    valid = total = 0
    for run, report in zip(runs, reports, strict=True):
        date = run["date"]
        raw = index(run["raw_failures"])
        total += len(raw)
        if not original and report["status"] == "failed":
            print(date, report["error"])
            if report.get("classifications") or report["failures_accounted_for"] != 0:
                raise ValueError(f"{date}: failed run claimed verdicts")
            warning = f"Nightly triage FAILED | {len(raw)} unclassified. Manual review required."
            if report["total_failures"] != len(raw) or report["slack_summary"] != warning:
                raise ValueError(f"{date}: incorrect failure total or Slack warning")
            continue
        intact = valid_report(run, report, original)
        if not original and (report["status"] != "validated" or not intact):
            raise ValueError(f"{date}: invalid report presented as complete")
        valid += intact
        # A recorded report can have usable individual verdicts despite broken totals.
        for test, row in index(report["classifications"]).items():
            if test in raw and row["classification"] in LABELS:
                predictions[date, test] = row["classification"]

    bugs = {key for key, label in gold.items() if label == "real_bug"}
    alerts = {key for key in gold if predictions.get(key) == "real_bug"}
    hits = len(bugs & alerts)
    counts = {
        "real_bug recall": (hits, len(bugs)),
        "real_bug precision": (hits, len(alerts)),
        "gold coverage": (len(gold.keys() & predictions.keys()), len(gold)),
        "overall coverage": (len(predictions), total),
        "valid reports": (valid, len(runs)),
    }
    print(name)
    scores = {}
    for metric, (count, denominator) in counts.items():
        # No bug alerts means undefined precision, not a passing score.
        scores[metric] = count / denominator if denominator else 0.0
        rate = f"{scores[metric]:.2%}" if denominator else "N/A"
        print(f"  {metric}: {count}/{denominator} ({rate})")
    for key in sorted(bugs - alerts):
        print("  missed:", *key, "->", predictions.get(key, "missing"))
    for key in sorted(alerts - bugs):
        print("  false positive:", *key, "expected", gold[key])
    return scores


def main():
    gold = load_gold()
    runs = [json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "fixtures/history").glob("*.json"))]
    inputs = {(run["date"], test) for run in runs for test in index(run["raw_failures"])}
    if len({run["date"] for run in runs}) != 30 or len(runs) != 30 or gold.keys() - inputs:
        raise ValueError("Expected 30 distinct nights and a raw failure for every gold case")
    score("Recorded", runs, runs, gold)
    llm = FakeLLM(seed=SEED, time_scale=0)
    # Skip wall-clock waits, not retry decisions. Never pass recorded verdicts to triage.
    with patch("triage.agent.time.sleep"):
        reports = [run_triage({k: run[k] for k in ("date", "raw_failures", "total_failures")}, llm)
                   for run in runs]
    scores = score(f"Rebuilt (seed {SEED})", runs, reports, gold)
    failed = [metric for metric, floor in FLOORS.items() if scores[metric] < floor]
    for metric in failed:
        print(f"FAIL: {metric} below {FLOORS[metric]:.2%}")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
