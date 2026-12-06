import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from relay.approvals import DIGEST_ENV, OPERATOR
from relay.filters import Decision, classify
from relay.hub import Hub


class RelayTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.journal = self.directory / "messages.jsonl"
        self.hub = Hub(self.directory)

    def test_store_persists_and_ack_appends(self):
        message = self.hub.post("worker-a", "lead", "started")
        original = self.journal.read_bytes()
        reopened = Hub(self.directory)
        self.assertEqual(reopened.read("lead"), [message])
        self.assertEqual(reopened.read("worker-b"), [])
        with self.assertRaises(ValueError):
            reopened.ack("worker-b", message["id"])
        reopened.ack("lead", message["id"])
        reopened.ack("lead", message["id"])
        self.assertEqual(reopened.read("lead"), [])
        self.assertTrue(self.journal.read_bytes().startswith(original))
        self.assertEqual(len(self.journal.read_text(encoding="utf-8").splitlines()), 2)

    def test_sample_filters(self):
        examples = {
            "started": Decision.ALLOW,
            "PASSWORD": Decision.BLOCK,
            "delete all": Decision.BLOCK,
            "payment": Decision.HOLD,
            "payment password": Decision.BLOCK,
        }
        for body, expected in examples.items():
            with self.subTest(body=body):
                self.assertIs(classify(body), expected)
        with self.assertRaises(PermissionError):
            self.hub.post("worker-a", "lead", "PASSWORD")
        self.assertFalse(self.journal.exists())

    def test_hold_requires_operator_credential(self):
        key = "example-operator-key"
        digest = hashlib.sha256(key.encode()).hexdigest()
        with patch.dict("os.environ", {DIGEST_ENV: digest}):
            held = self.hub.post("worker-a", "lead", "Review payment")
            self.assertEqual(held["status"], "pending")
            reply = self.hub.post("reviewer", "lead", f"approve {held['id']}")
            self.assertEqual(self.hub.read("lead"), [reply])
            with self.assertRaises(ValueError):
                self.hub.post(OPERATOR, "lead", "approved")
            with self.assertRaises(ValueError):
                self.hub.ack("lead", held["id"])
            with self.assertRaises(PermissionError):
                self.hub.approve(held["id"], "worker-a")
            self.assertEqual(self.hub.pending(key), [held])
            self.hub.approve(held["id"], key)
            self.assertEqual(self.hub.pending(key), [])
            with self.assertRaises(ValueError):
                self.hub.approve(held["id"], key)
            released = self.hub.read("lead")[0]
            self.assertEqual(released, {**held, "status": "ready"})
            approval = json.loads(self.journal.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(approval, {"event": "approve", "id": held["id"], "actor": OPERATOR})

    def test_unconfigured_operator_fails_closed(self):
        with patch.dict("os.environ", {DIGEST_ENV: ""}):
            with self.assertRaises(PermissionError):
                self.hub.pending("example-operator-key")
