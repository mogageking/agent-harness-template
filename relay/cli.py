"""Run with python -m relay.cli."""

import argparse
import getpass
import json
import sys
import warnings

from .hub import Hub, SESSIONS


def _operator_key():
    # Abort if getpass cannot read without echo on the local terminal.
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass("Operator key: ")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local session relay")
    commands = parser.add_subparsers(dest="command", required=True)

    post = commands.add_parser("post")
    post.add_argument("sender", choices=SESSIONS)
    post.add_argument("recipient", choices=SESSIONS)
    post.add_argument("body")

    read = commands.add_parser("read")
    read.add_argument("recipient", choices=SESSIONS)

    ack = commands.add_parser("ack")
    ack.add_argument("recipient", choices=SESSIONS)
    ack.add_argument("message_id")

    commands.add_parser("pending")
    approve = commands.add_parser("approve")
    approve.add_argument("message_id")

    args = parser.parse_args(argv)
    hub = Hub()
    try:
        if args.command == "post":
            message = hub.post(args.sender, args.recipient, args.body)
            print(json.dumps({"id": message["id"], "status": message["status"]}))
        elif args.command == "read":
            print(json.dumps(hub.read(args.recipient), indent=2))
        elif args.command == "ack":
            hub.ack(args.recipient, args.message_id)
        elif args.command == "pending":
            print(json.dumps(hub.pending(_operator_key()), indent=2))
        else:
            hub.approve(args.message_id, _operator_key())
    except (ValueError, OSError, EOFError, getpass.GetPassWarning) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
