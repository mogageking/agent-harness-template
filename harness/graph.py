"""Run a step graph and persist a JSON history and resume cursor."""

import json
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from queue import Empty, Queue
from tempfile import NamedTemporaryFile
from threading import Thread


class Result(str, Enum):
    SUCCESS = "success"
    FAIL = "fail"
    WAIT = "wait"


@dataclass(frozen=True)
class Step:
    action: Callable[[], Result]
    next_step: str | None = None
    max_retries: int = 0
    time_limit: float = 5.0


class Graph:
    """A successful step selects its configured successor; None ends the run."""

    def __init__(self, steps: Mapping[str, Step], start: str, log_path: Path):
        self.steps = dict(steps)
        self.log_path = Path(log_path)
        if start not in self.steps:
            raise ValueError("Unknown start step")
        for step in self.steps.values():
            if step.next_step is not None and step.next_step not in self.steps:
                raise ValueError("Unknown successor")
            if step.max_retries < 0 or not math.isfinite(step.time_limit) or step.time_limit <= 0:
                raise ValueError("Expected nonnegative retries and a finite positive time limit")

        # On disk, an interrupted attempt needs inspection before another call.
        self.state = {"cursor": start, "in_flight": False, "events": []}
        self._active: Thread | None = None
        if self.log_path.exists():
            state = json.loads(self.log_path.read_text(encoding="utf-8"))
            if state["cursor"] is not None and state["cursor"] not in self.steps:
                raise ValueError("Saved cursor is absent from this graph")
            if state["in_flight"]:
                raise RuntimeError("Interrupted attempt requires operator inspection")
            self.state = state

    def _save(self):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.log_path.parent, delete=False
        ) as stream:
            temp = Path(stream.name)
            try:
                json.dump(self.state, stream, indent=2)
                stream.write("\n")
            except BaseException:
                stream.close()
                temp.unlink()
                raise
        try:
            temp.replace(self.log_path)
        finally:
            temp.unlink(missing_ok=True)

    def _attempt(self, step: Step) -> tuple[Result, str]:
        output = Queue(maxsize=1)

        def invoke():
            try:
                result = step.action()
                if not isinstance(result, Result):
                    raise TypeError("Step must return a Result")
                output.put((result, "returned"))
            except BaseException as error:
                output.put((Result.FAIL, type(error).__name__))

        self._active = Thread(target=invoke, daemon=True)
        self._active.start()
        try:
            return output.get(timeout=step.time_limit)
        except Empty:
            return Result.FAIL, "time_limit"

    def run(self) -> Result:
        """Run until completion, a wait, or a failure that needs resuming."""
        if self._active is not None and self._active.is_alive():
            return Result.WAIT

        while (name := self.state["cursor"]) is not None:
            step = self.steps[name]
            for attempt in range(1, step.max_retries + 2):
                self.state["in_flight"] = True
                self._save()
                result, reason = self._attempt(step)
                timed_out = reason == "time_limit"
                self.state["events"].append({
                    "step": name, "attempt": attempt, "result": result, "reason": reason,
                })
                if result is Result.SUCCESS:
                    self.state["cursor"] = step.next_step
                if not timed_out:
                    self._active.join()
                self.state["in_flight"] = timed_out
                self._save()
                if result is Result.SUCCESS:
                    break
                if result is Result.WAIT or timed_out or attempt > step.max_retries:
                    return result
        return Result.SUCCESS
