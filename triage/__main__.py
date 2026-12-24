"""Run offline triage; print JSON and a Slack preview without posting."""

import argparse
import json
from pathlib import Path

from starter.fake_llm import FakeLLM

from .agent import DEFAULT_MODEL, initial_metadata, run_triage
from .reporting import failure_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        run = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        report = failure_report(str(error), None, initial_metadata(args.model))
    else:
        report = run_triage(run, FakeLLM(seed=args.seed), args.model)

    print(json.dumps(report, indent=2, allow_nan=False))
    print("\nSlack preview:")
    print(report["slack_summary"])
    return 0 if report["status"] == "validated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
