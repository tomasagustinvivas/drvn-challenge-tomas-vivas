"""Validate identities and verdicts before calculating any report totals."""

import json
import re


LABELS = {"real_bug", "flaky", "environment"}
Identity = tuple[str, str]


class ContractError(ValueError):
    """Input or model output cannot be used as a complete triage result."""


def _text(row: dict, field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"Expected nonempty text for {field}")
    return value


def _identity(row: dict) -> Identity:
    if not isinstance(row, dict):
        raise ContractError("Expected a test object")
    return _text(row, "test_file"), _text(row, "test_title")


def validate_input(failures: list[dict]) -> set[Identity]:
    if not isinstance(failures, list):
        raise ContractError("Expected a raw_failures array")
    expected = set()
    for row in failures:
        key = _identity(row)
        if key in expected:
            raise ContractError(f"Duplicate input: {key}")
        _text(row, "error_message")
        retries = row.get("retry_count")
        if type(retries) is not int or retries < 0:
            raise ContractError(f"Invalid retry_count for {key}")
        expected.add(key)
    return expected


def _unique_keys(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _parse(content: str) -> list:
    if not isinstance(content, str):
        raise ContractError("Missing model content")
    text = content.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.I | re.S)
    if fence:
        text = fence.group(1)
    # Strip prose only before the first object, never extract a nested fragment.
    prefix, brace, body = text.partition("{")
    if not brace or (prefix and not re.fullmatch(r"[A-Za-z][A-Za-z '\-]*:\s*", prefix)):
        raise ContractError("Expected one JSON object")
    try:
        data = json.loads(brace + body, object_pairs_hook=_unique_keys)
    except json.JSONDecodeError as exc:
        raise ContractError(f"Invalid JSON: {exc.msg}") from exc
    if not isinstance(data.get("classifications"), list):
        raise ContractError("Expected a classifications array")
    return data["classifications"]


def _confidence(value: object) -> float:
    if isinstance(value, str) and re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?", value):
        value = float(value)
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ContractError("Expected confidence between 0 and 1")
    return float(value)


def validate_output(content: str, expected: set[Identity]) -> list[dict]:
    """Accept only a complete match. Discard model-supplied aggregates."""
    remaining = expected.copy()
    verdicts = []
    for row in _parse(content):
        key = _identity(row)
        if key not in remaining:
            raise ContractError(f"Unexpected or duplicate verdict: {key}")
        remaining.remove(key)
        label = _text(row, "classification").strip().lower().replace(" ", "_")
        if label not in LABELS:
            raise ContractError(f"Unknown classification for {key}")
        verdicts.append({
            "test_file": key[0],
            "test_title": key[1],
            "cluster": _text(row, "cluster").strip(),
            "classification": label,
            "confidence": _confidence(row.get("confidence")),
            "rationale": _text(row, "rationale").strip(),
        })
    if remaining:
        raise ContractError(f"Missing {len(remaining)} verdict(s)")
    return verdicts
