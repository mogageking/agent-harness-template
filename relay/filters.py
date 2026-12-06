"""Example filter slot. Replace these illustrative rules for real deployments."""

from enum import Enum


class Decision(str, Enum):
    ALLOW = "allow"
    BLOCK = "block"
    HOLD = "hold"


# Examples only. Blocking rules take precedence over the hold rule.
EXAMPLE_RULES = (
    ("password", Decision.BLOCK),
    ("delete all", Decision.BLOCK),
    ("payment", Decision.HOLD),
)


def classify(body: str) -> Decision:
    folded = body.casefold()
    for phrase, decision in EXAMPLE_RULES:
        if phrase in folded:
            return decision
    return Decision.ALLOW
