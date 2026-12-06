#!/bin/sh
# Run from the repository root: sh workflow/worker.sh worker-a command [args...]
set -eu

if [ "$#" -lt 2 ]; then
    echo "Usage: sh workflow/worker.sh worker-a|worker-b command [args...]" >&2
    exit 2
fi

worker=$1
case "$worker" in
    worker-a|worker-b) ;;
    *) echo "Expected worker-a or worker-b" >&2; exit 2 ;;
esac
shift

python -m relay.cli post "$worker" lead "started"
if "$@"; then
    status=0
    outcome=PASS
else
    status=$?
    outcome=FAIL
fi
if ! python -m relay.cli post "$worker" lead "done ($outcome)"; then
    echo "Could not post worker completion" >&2
    if [ "$status" -eq 0 ]; then
        exit 1
    fi
fi
exit "$status"
