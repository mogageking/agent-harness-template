"""Append-only JSONL relay for four placeholder sessions."""

import json
import os
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .approvals import OPERATOR, verify_operator
from .filters import Decision, classify

SESSIONS = ("lead", "worker-a", "worker-b", "reviewer")


def _check_session(session):
    if session not in SESSIONS:
        raise ValueError("Unknown session")


class Hub:
    def __init__(self, directory=Path("./data/relay"), filter_fn=classify):
        self.directory = Path(directory)
        self.filter_fn = filter_fn

    @contextmanager
    def _store(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        # Use a separate file so locking never changes the append-only journal.
        with (self.directory / "store.lock").open("a+b") as lock:
            lock.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX)
            with (self.directory / "messages.jsonl").open("a+", encoding="utf-8") as journal:
                journal.seek(0)
                messages = {}
                for line in journal:
                    if not line.endswith("\n"):
                        raise ValueError("Incomplete relay journal entry")
                    event = json.loads(line)
                    message_id = event["id"]
                    if event["event"] == "post":
                        messages[message_id] = event
                    elif event["event"] == "approve":
                        messages[message_id]["status"] = "ready"
                    elif event["event"] == "ack":
                        messages[message_id]["status"] = "acked"
                    else:
                        raise ValueError("Unknown relay journal event")
                yield journal, messages

    @staticmethod
    def _append(journal, event):
        journal.write(json.dumps(event) + "\n")
        journal.flush()
        os.fsync(journal.fileno())

    def post(self, sender, recipient, body):
        _check_session(sender)
        _check_session(recipient)
        if not isinstance(body, str) or not body.strip():
            raise ValueError("Message body must be nonempty text")
        decision = self.filter_fn(body)
        if decision is Decision.BLOCK:
            raise PermissionError("Message blocked by relay filter")
        if decision not in (Decision.ALLOW, Decision.HOLD):
            raise ValueError("Unknown filter decision")
        message = {
            "event": "post",
            "id": uuid4().hex,
            "sender": sender,
            "recipient": recipient,
            "body": body,
            "status": "pending" if decision is Decision.HOLD else "ready",
        }
        with self._store() as (journal, _):
            self._append(journal, message)
        return message

    def read(self, recipient):
        _check_session(recipient)
        with self._store() as (_, messages):
            return [
                message for message in messages.values()
                if message["recipient"] == recipient and message["status"] == "ready"
            ]

    def ack(self, recipient, message_id):
        _check_session(recipient)
        with self._store() as (journal, messages):
            message = messages.get(message_id)
            if message is None or message["recipient"] != recipient:
                raise ValueError("Message unavailable to this recipient")
            if message["status"] == "acked":
                return
            if message["status"] != "ready":
                raise ValueError("Message is not ready")
            self._append(journal, {"event": "ack", "id": message_id, "actor": recipient})

    def pending(self, key):
        verify_operator(key)
        with self._store() as (_, messages):
            return [message for message in messages.values() if message["status"] == "pending"]

    def approve(self, message_id, key):
        verify_operator(key)
        with self._store() as (journal, messages):
            message = messages.get(message_id)
            if message is None or message["status"] != "pending":
                raise ValueError("Message is not pending")
            self._append(journal, {"event": "approve", "id": message_id, "actor": OPERATOR})
