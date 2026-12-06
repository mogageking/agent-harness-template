import json
import tempfile
import unittest
from pathlib import Path
from threading import Event

from harness.graph import Graph, Result, Step


class GraphTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name) / "run.json"

    def test_retry_then_advance(self):
        outcomes = iter((Result.FAIL, Result.SUCCESS))
        steps = {
            "prepare": Step(lambda: next(outcomes), "check", max_retries=1),
            "check": Step(lambda: Result.SUCCESS),
        }
        self.assertIs(Graph(steps, "prepare", self.log).run(), Result.SUCCESS)
        state = json.loads(self.log.read_text(encoding="utf-8"))
        self.assertIsNone(state["cursor"])
        self.assertEqual(
            [(entry["step"], entry["attempt"], entry["result"]) for entry in state["events"]],
            [("prepare", 1, "fail"), ("prepare", 2, "success"), ("check", 1, "success")],
        )

    def test_resume_a_new_runner_at_failed_step(self):
        prepare_calls = []

        def prepare():
            prepare_calls.append("prepare")
            return Result.SUCCESS

        outcomes = iter((Result.FAIL, Result.FAIL, Result.SUCCESS))
        steps = {
            "prepare": Step(prepare, "check"),
            "check": Step(lambda: next(outcomes), max_retries=1),
        }
        self.assertIs(Graph(steps, "prepare", self.log).run(), Result.FAIL)
        self.assertIs(Graph(steps, "prepare", self.log).run(), Result.SUCCESS)
        self.assertEqual(prepare_calls, ["prepare"])

    def test_wait_yields_at_current_step(self):
        outcomes = iter((Result.WAIT, Result.SUCCESS))
        graph = Graph({"check": Step(lambda: next(outcomes))}, "check", self.log)
        self.assertIs(graph.run(), Result.WAIT)
        self.assertIs(graph.run(), Result.SUCCESS)

    def test_timeout_prevents_overlapping_retry(self):
        release = Event()
        calls = []

        def action():
            calls.append("check")
            release.wait()
            return Result.SUCCESS

        steps = {"check": Step(action, max_retries=2, time_limit=0.03)}
        graph = Graph(steps, "check", self.log)
        try:
            self.assertIs(graph.run(), Result.FAIL)
            self.assertIs(graph.run(), Result.WAIT)
            with self.assertRaises(RuntimeError):
                Graph(steps, "check", self.log)
            self.assertEqual(calls, ["check"])
            state = json.loads(self.log.read_text(encoding="utf-8"))
            self.assertEqual(state["events"][-1]["reason"], "time_limit")
        finally:
            release.set()
            if graph._active is not None:
                graph._active.join()
