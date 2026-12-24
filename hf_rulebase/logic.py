"""Typed AST evaluation with three-valued logic and full condition traces."""

from dataclasses import asdict, dataclass
from enum import Enum
import math


class Truth(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Fact:
    key: str
    value: object = None
    status: str = "MISSING"
    unit: str | None = None
    observed_at: str | None = None
    source_ref: str = "not_provided"
    reason: str | None = None

    def to_dict(self):
        return asdict(self)


def combine(op, results):
    if op == "all":
        return Truth.FALSE if Truth.FALSE in results else (
            Truth.UNKNOWN if Truth.UNKNOWN in results else Truth.TRUE)
    return Truth.TRUE if Truth.TRUE in results else (
        Truth.UNKNOWN if Truth.UNKNOWN in results else Truth.FALSE)


def evaluate(expr, facts):
    """Return a trace; missing/invalid facts never coerce to False."""
    if "all" in expr or "any" in expr:
        op = "all" if "all" in expr else "any"
        children = [evaluate(child, facts) for child in expr[op]]
        result = combine(op, [Truth(c["result"]) for c in children])
        return {"operator": op, "result": result.value, "children": children}
    if "not" in expr:
        child = evaluate(expr["not"], facts)
        result = {"TRUE": "FALSE", "FALSE": "TRUE", "UNKNOWN": "UNKNOWN"}[child["result"]]
        return {"operator": "not", "result": result, "children": [child]}
    key, op, expected = expr["fact"], expr["op"], expr["value"]
    fact = facts.get(key, Fact(key))
    trace = {"fact": key, "operator": op, "expected": expected,
             "actual": fact.value, "unit": fact.unit, "status": fact.status,
             "source_ref": fact.source_ref, "observed_at": fact.observed_at}
    if fact.status != "KNOWN":
        return {**trace, "result": "UNKNOWN", "reason": fact.reason or fact.status}
    if expr.get("unit") and fact.unit != expr["unit"]:
        return {**trace, "result": "UNKNOWN", "reason": "UNIT_MISMATCH"}
    value = fact.value
    # bool is a Python int subclass; explicitly exclude it from numeric comparisons.
    numeric = lambda v: type(v) in (int, float) and math.isfinite(v)
    if op in ("lt", "lte", "gt", "gte"):
        if not numeric(value) or not numeric(expected):
            return {**trace, "result": "UNKNOWN", "reason": "TYPE_MISMATCH"}
        result = {"lt": value < expected, "lte": value <= expected,
                  "gt": value > expected, "gte": value >= expected}[op]
    elif op == "eq":
        if isinstance(expected, bool) and not isinstance(value, bool):
            return {**trace, "result": "UNKNOWN", "reason": "TYPE_MISMATCH"}
        result = value == expected
    elif op == "in":
        result = value in expected
    else:
        raise ValueError(f"Unsupported operator: {op}")
    return {**trace, "result": "TRUE" if result else "FALSE"}


def missing_fields(trace):
    if trace["result"] != "UNKNOWN":
        return []
    if "children" in trace:
        return sorted({key for child in trace["children"] for key in missing_fields(child)})
    return [trace["fact"]] if trace["result"] == "UNKNOWN" else []
