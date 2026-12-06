"""Verify a separate operator credential at the approval boundary."""

import hashlib
import hmac
import os

OPERATOR = "human-operator"
DIGEST_ENV = "RELAY_OPERATOR_KEY_SHA256"


def verify_operator(key: str) -> None:
    """Require the human operator's preconfigured secret."""
    expected = os.environ.get(DIGEST_ENV, "").lower()
    supplied = hashlib.sha256(key.encode("utf-8")).hexdigest()
    if not key or not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise PermissionError("Operator authentication failed")
