Built and operated by a solo builder with Grok Bot as the AI director, Codex as the implementer, and Claude as the reviewer.

# agent-harness-template

A small Python 3.11 standard-library showcase for a local multi-agent workflow. It combines a resumable step graph, observation checks, and an append-only relay for `lead`, `worker-a`, `worker-b`, and `reviewer`.

## Safety principles

- **Fail closed.** A missing observation, unresolved timeout, or unverified operator credential leaves the workflow waiting or failed.
- **Require two agreeing reads.** Use `wait_stable` for repeated captures and `agree` for consecutive reads. Return `WAIT` when either produces `None`.
- **Require human approval for risky messages.** Example rules block `password` and `delete all` and park `payment` as pending. Only the operator approval command releases a held message.
- **Require independent review.** A separate reviewer issues a verdict for the submitted revision and re-reviews fixes. See [the review workflow](workflow/REVIEW.md).

## Quick start

From the repository root, run:

```sh
python -m unittest discover -s tests
python -m relay.cli post worker-a lead "started"
python -m relay.cli read lead
python -m relay.cli ack lead "<message-id>"
```

With a POSIX shell, run any explicitly supplied local command through the worker wrapper:

```sh
sh workflow/worker.sh worker-a python -m unittest discover -s tests
```

The wrapper posts `started` and `done (PASS)` or `done (FAIL)` to `lead`. The relay stores text and status events under `./data/relay/`. It never evaluates message text as a command.

### Run a graph

```python
from pathlib import Path
from harness.graph import Graph, Result, Step
from harness.stable import agree

def check():
    value = agree(lambda: Path("./data/input.txt").read_text(encoding="utf-8"))
    return Result.SUCCESS if value else Result.WAIT

steps = {
    "check": Step(check, "finish", max_retries=1, time_limit=2),
    "finish": Step(lambda: Result.SUCCESS),
}
print(Graph(steps, "check", Path("./data/run.json")).run().value)
```

Create `./data/input.txt` with some text and rerun the example to resume a waiting check. The JSON log stores attempt results and the next step to run. A failure exhausts its retry budget before returning. A subsequent run with the same graph and log retries at that step with a fresh budget. A wait yields immediately and keeps the same cursor. Use a fresh log path for a fresh run and one runner per log.

A timed-out step returns failure promptly. Python threads can keep running after a timeout, so use bounded, retry-safe actions. The current runner waits for that thread to exit before allowing an explicit retry. A fresh runner refuses to open an in-flight checkpoint. After an interruption, inspect the action and reconcile its effects before clearing the log's `in_flight` flag and resuming. Observation callbacks also need their own I/O bounds. `wait_stable` discards matches completed after its deadline.

### Release a held message

In a trusted local operator terminal, choose a strong operator secret and generate its SHA-256 digest with this command:

```sh
python -c "from getpass import getpass; from hashlib import sha256; print(sha256(getpass().encode()).hexdigest())"
```

Set `RELAY_OPERATOR_KEY_SHA256` in that terminal to the printed digest, then run:

```sh
python -m relay.cli post worker-b lead "Review payment"
python -m relay.cli pending
python -m relay.cli approve "<message-id>"
python -m relay.cli read lead
```

Enter the operator secret at each prompt and use the ID shown by `pending`. Treat the operator terminal, configuration, code, and journal as trusted. Session names are routing labels. This local demo assumes agents use the messaging interface and cannot tamper with the trusted runtime or journal. Use OS isolation or a trusted service before granting agents arbitrary code or shell access. The sample filters are illustrative substring checks.

Released under the [MIT License](LICENSE).
