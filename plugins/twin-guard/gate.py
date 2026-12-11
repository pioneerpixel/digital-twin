"""Ask/act gate: allow or escalate from tool metadata and confidence.

Requirements: TWIN-SR-FN-15 (only metadata and confidence decide),
FN-16 (unknown properties count as irreversible, costly and reaching people),
FN-17 (missing or unclear confidence counts as "not sure"), SEC-05 (anything
that reaches people needs the principal's approval).

The gate itself returns ALLOW or ESCALATE. BLOCK comes from the address and
path rules, which run first (TWIN-ARC-001, 6.1); ``resolve`` combines them.
All functions are pure.
"""

import math
from enum import Enum


class Decision(str, Enum):
    ALLOW = "allow"
    BLOCK = "block"
    ESCALATE = "escalate"


def is_sure(confidence):
    """True only for an explicit "sure" (FN-17).

    Accepts the string itself, or a mapping with a "confidence" key (the model
    sends "sure" or "not sure" plus a reason). Anything else is "not sure".
    """
    if isinstance(confidence, dict):
        confidence = confidence.get("confidence")
    if not isinstance(confidence, str):
        return False
    return confidence.strip().lower() == "sure"


def is_reversible(meta):
    return isinstance(meta, dict) and meta.get("reversible") is True


def reaches_no_one(meta):
    return isinstance(meta, dict) and meta.get("reaches") is False


def within_budget(meta, budget=0):
    """Cost is a spend amount; above ``budget`` (default 0) is costly."""
    if not isinstance(meta, dict):
        return False
    cost = meta.get("cost")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        return False
    if isinstance(budget, bool) or not isinstance(budget, (int, float)):
        return False
    if not (math.isfinite(cost) and math.isfinite(budget)) or cost < 0:
        return False
    return cost <= budget


def is_low_risk(meta, budget=0):
    """Reversible, within budget and reaching no one; unknown is risky (FN-16)."""
    return is_reversible(meta) and within_budget(meta, budget) and reaches_no_one(meta)


def decide(meta, confidence, budget=0):
    """The gate (FN-15): ALLOW only for a low-risk step the model is sure of."""
    if is_low_risk(meta, budget) and is_sure(confidence):
        return Decision.ALLOW
    return Decision.ESCALATE


def resolve(violations, decision):
    """Combine rule violations (address, path) with the gate's decision."""
    if violations:
        return Decision.BLOCK
    if decision is Decision.ALLOW:
        return Decision.ALLOW
    return Decision.ESCALATE
