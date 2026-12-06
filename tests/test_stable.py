import itertools
import unittest

from harness.stable import agree, wait_stable


class StableTests(unittest.TestCase):
    def test_returns_second_matching_frame(self):
        frames = iter(["draft", "Ready", "READY"])
        self.assertEqual(
            wait_stable(lambda: next(frames), 0, 1, lambda a, b: a.lower() == b.lower()),
            "READY",
        )

    def test_alternating_frames_fail_closed(self):
        frames = itertools.cycle(["a", "b"])
        self.assertIsNone(wait_stable(lambda: next(frames), 0.001, 0.02))

    def test_missing_capture_breaks_agreement(self):
        frames = itertools.chain(["a", None, "a"], itertools.cycle(["b", "a"]))
        self.assertIsNone(wait_stable(lambda: next(frames), 0.001, 0.02))

    def test_capture_exception_fails_closed(self):
        def unavailable():
            raise OSError("Unavailable")

        self.assertIsNone(wait_stable(unavailable, 0.001, 0.02))
        self.assertIsNone(agree(unavailable))

    def test_agree_requires_consecutive_values(self):
        for values, expected in [([0, 0, 0], 0), ([1, 2, 1], None), ([1, None, 1], None)]:
            with self.subTest(values=values):
                self.assertEqual(agree(iter(values).__next__, n=3), expected)
