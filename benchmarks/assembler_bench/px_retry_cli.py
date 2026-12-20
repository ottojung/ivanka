"""Operator CLI for the Intent 025 PX retry authorization chain.

``authorize-next`` mints exactly the next lawful grant (v1 attempt 3, v2
attempts 4/5) and is idempotent for an identical binding. ``verify-next`` and
``verify-spent`` are read-only. No command dispatches an arm or consumes a
grant; dispatch stays in the supervised PX path, which writes its exclusive
marker immediately before spawning.

Exit codes: 0 = available/minted/verified, 2 = refused/absent, 1 = error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import px_cohort_scheduler as sched
from . import px_retry_authorization as authz

EXIT_OK = 0
EXIT_REFUSED = 2
EXIT_ERROR = 1


def _arm(root, identifier):
    arm = sched.arm_from_receipt(root, identifier)
    if arm is None:
        raise ValueError("no indexed canonical receipt for " + identifier)
    return arm


def _parser():
    parser = argparse.ArgumentParser(
        prog="px_retry_cli",
        description="Inspect or mint the next PX retry grant of one arm.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("authorize-next", "verify-next"):
        command = sub.add_parser(name)
        command.add_argument("--root", required=True)
        command.add_argument("--receipt-id", required=True)
    spent = sub.add_parser("verify-spent")
    spent.add_argument("--root", required=True)
    spent.add_argument("--receipt-id", required=True)
    spent.add_argument("--attempt", required=True, type=int)
    return parser


def _report(command, root, identifier, **fields):
    return {"schema": "ivanka.px.retry-cli.v1", "command": command,
            "root": str(Path(root)), "receipt_id": identifier, **fields}


def _run(args):
    root = Path(args.root)
    arm = _arm(root, args.receipt_id)
    if args.command == "authorize-next":
        path, digest = authz.authorize_next(root, arm)
        return EXIT_OK, _report(args.command, root, args.receipt_id,
                                authorization=str(path),
                                authorization_sha256=digest)
    if args.command == "verify-next":
        record = authz.verify_next(root, arm)
        return (EXIT_OK if record is not None else EXIT_REFUSED), _report(
            args.command, root, args.receipt_id,
            authorization_sha256=None if record is None
            else record["authorization_sha256"])
    attempt = args.attempt
    record = authz.verify_spent_attempt(root, arm, attempt)
    return (EXIT_OK if record is not None else EXIT_REFUSED), _report(
        args.command, root, args.receipt_id, attempt=attempt,
        authorization_sha256=None if record is None
        else record["authorization_sha256"])


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        code, report = _run(args)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        code = EXIT_ERROR if isinstance(exc, (OSError, KeyError, TypeError)) else EXIT_REFUSED
        report = _report(args.command, args.root, args.receipt_id,
                         refused=True, detail=str(exc))
    print(json.dumps(report, sort_keys=True, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
