"""Observation helpers that fail closed on errors or disagreement."""

import math
import operator
import time


def wait_stable(capture_fn, interval, timeout, equal_fn=operator.eq):
    """Return the second of two matching captures completed before the deadline."""
    if not all(math.isfinite(value) and value >= 0 for value in (interval, timeout)):
        raise ValueError("interval and timeout must be finite and nonnegative")

    deadline = time.monotonic() + timeout
    previous = None
    while time.monotonic() < deadline:
        try:
            current = capture_fn()
            matches = (
                previous is not None and current is not None and equal_fn(previous, current)
            )
        except Exception:
            current = None
            matches = False
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        if matches:
            return current
        previous = current
        time.sleep(min(interval, remaining))
    return None


def agree(read_fn, n=2):
    """Return the final value if all n consecutive non-None reads agree."""
    if n < 2:
        raise ValueError("n must be at least two")
    try:
        previous = read_fn()
        if previous is None:
            return None
        for _ in range(n - 1):
            current = read_fn()
            if current is None or not (previous == current):
                return None
            previous = current
        return previous
    except Exception:
        return None
