"""Bounded model/tool loop for a single nightly run."""

import json
import time
from datetime import date

from starter.fake_llm import KNOWN_MODELS, LLMError, LLMTimeoutError, RateLimitError
from starter.history_tool import GET_TEST_HISTORY_SPEC, get_test_history

from .contract import ContractError, validate_input, validate_output
from .prompt import PROMPT_VERSION, SYSTEM_PROMPT
from .reporting import build_report, failure_report


DEFAULT_MODEL = "drvn-sim-1.0"
MAX_CALLS = 6
MAX_RETRIES = 2
MAX_TOOL_ROUNDS = 2
MAX_DELAY_S = 30


def _history_turns(calls, allowed, run_date, seen, meta, histories):
    if not isinstance(calls, list) or not calls or len(calls) > len(allowed):
        raise ContractError("Invalid tool batch")
    requests = []
    for call in calls:
        if not isinstance(call, dict) or call.get("name") != "get_test_history":
            raise ContractError("Unexpected tool")
        call_id = call.get("id")
        args = call.get("arguments")
        if not isinstance(call_id, str) or not call_id.strip() or call_id in seen:
            raise ContractError("Invalid tool call ID")
        seen.add(call_id)
        if not isinstance(args, dict) or args.keys() - {"test_id", "nights", "before_date"}:
            raise ContractError("Invalid history arguments")
        test_id = args.get("test_id")
        nights = args.get("nights", 5)
        if not isinstance(test_id, str) or test_id not in allowed:
            raise ContractError("History requested for unknown test")
        if type(nights) is not int or not 1 <= nights <= 14:
            raise ContractError("Invalid history window")
        cutoff = args.get("before_date", run_date)
        if not isinstance(cutoff, str):
            raise ContractError("Invalid history cutoff")
        cutoff = date.fromisoformat(cutoff).isoformat()
        if cutoff > run_date:
            raise ContractError("History cutoff exceeds run date")
        requests.append((call_id, test_id, cutoff, nights))

    turns = [{"role": "assistant", "tool_calls": calls}]
    for call_id, test_id, cutoff, nights in requests:
        meta["tool_calls"] += 1
        history = get_test_history(test_id, before_date=cutoff, nights=nights)
        # Multiple tool requests may cover overlapping nights.
        nights_by_date = histories.setdefault(test_id, {})
        for night in history:
            day = date.fromisoformat(night["date"]).isoformat()
            if day >= cutoff or type(night["failed"]) is not bool:
                raise ContractError("Invalid history result")
            nights_by_date[day] = night["failed"]
        turns.append({"role": "tool", "tool_call_id": call_id, "content": json.dumps(history)})
    return turns


def _record_usage(response, meta):
    if not isinstance(response.usage, dict):
        raise ContractError("Invalid model usage")
    measurements = {
        "input_tokens": response.usage.get("input_tokens"),
        "output_tokens": response.usage.get("output_tokens"),
        "latency_ms": response.latency_ms,
    }
    if any(type(value) is not int or value < 0 for value in measurements.values()):
        raise ContractError("Invalid token counts or latency")
    for field, value in measurements.items():
        meta[field] += value
    meta["measured_calls"] += 1


def initial_metadata(model):
    return {
        "prompt_version": PROMPT_VERSION, "model": model, "model_calls": 0,
        "measured_calls": 0, "retries": 0, "tool_calls": 0,
        "input_tokens": 0, "output_tokens": 0, "latency_ms": 0,
    }


def run_triage(run, llm, model=DEFAULT_MODEL):
    meta = initial_metadata(model)
    total = None
    try:
        if not isinstance(run, dict) or not isinstance(run.get("raw_failures"), list):
            raise ContractError("Expected a raw_failures array")
        failures = run["raw_failures"]
        declared = run.get("total_failures", len(failures))
        if type(declared) is not int or declared != len(failures):
            raise ContractError("Declared failure count does not match raw failures")
        total = len(failures)
        if model not in KNOWN_MODELS:
            raise LLMError(f"Unknown model: {model}")
        if not isinstance(run.get("date"), str):
            raise ContractError("Missing run date")
        run_date = date.fromisoformat(run["date"]).isoformat()
        return _classify(failures, run_date, llm, meta)
    except (OSError, ValueError, LLMError) as error:
        return failure_report(str(error), total, meta)
    except Exception as error:
        return failure_report(f"Unexpected {type(error).__name__}: {error}", total, meta)


def _classify(failures, run_date, llm, meta):
    model = meta["model"]
    expected = validate_input(failures)
    allowed = {f"{file}::{title}" for file, title in expected}
    if len(allowed) != len(expected):
        raise ContractError("Ambiguous tool identities")
    if not failures:
        return build_report(run_date, failures, [], meta, {})

    messages = [{"role": "user", "content": json.dumps(failures)}]
    seen = set()
    histories = {}
    rounds = 0
    for attempt in range(1, MAX_CALLS + 1):
        meta["model_calls"] = attempt
        try:
            response = llm.complete(
                system=SYSTEM_PROMPT, messages=messages, model=model,
                tools=[GET_TEST_HISTORY_SPEC], max_output_tokens=8192,
            )
        except (RateLimitError, LLMTimeoutError) as error:
            reason = str(error)
            delay = error.retry_after_s if isinstance(error, RateLimitError) else 0.5 * 2 ** meta["retries"]
        else:
            if response.model != model:
                raise LLMError("Served model differs from requested version")
            _record_usage(response, meta)
            if response.finish_reason == "tool_use":
                if rounds >= MAX_TOOL_ROUNDS or response.content is not None:
                    raise ContractError("Unexpected or excessive tool turn")
                messages.extend(_history_turns(response.tool_calls, allowed, run_date, seen, meta, histories))
                rounds += 1
                continue
            try:
                if response.finish_reason != "stop" or response.tool_calls:
                    raise ContractError(f"Incomplete response: {response.finish_reason}")
                verdicts = validate_output(response.content, expected)
            except ContractError as error:
                reason, delay = str(error), 0
            else:
                return build_report(run_date, failures, verdicts, meta, histories)

        # Retry only the failed turn; keep any validated history already collected.
        if meta["retries"] >= MAX_RETRIES or attempt == MAX_CALLS:
            raise ContractError(f"Retry budget exhausted after {attempt} calls: {reason}")
        meta["retries"] += 1
        if delay:
            time.sleep(min(max(delay, 0), MAX_DELAY_S))
    raise ContractError("Model call budget exhausted")
