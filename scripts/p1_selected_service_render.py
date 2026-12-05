"""Render pinned lane and observer services without editing shell templates.

Preparation only. Does not install services, start execution, or change a
scientific contract. Operators must independently check the service manager.
"""
import argparse
import json
from pathlib import Path
import re
import shlex
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from scripts import p1_selected_queue as queue  # noqa: E402


def absolute(value):
    p = Path(value)
    if not p.is_absolute() or p.resolve() != p:
        raise ValueError(f"expected canonical absolute path: {p}")
    return str(p)


def quoted(value):
    return shlex.quote(str(value))


def preamble(runtime, commit, python, path):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalid runtime commit")
    runtime = absolute(runtime)
    # A virtual-environment Python can be a symlink; do not resolve it
    # and thereby lose the environment selected by the operator.
    if not Path(python).is_absolute() or ".." in Path(python).parts:
        raise ValueError("expected absolute Python executable path")
    python = str(python)
    return "\n".join((
        "#!/bin/sh", "set -eu",
        f"export PATH={quoted(path)}",
        "export PYTHONDONTWRITEBYTECODE=1",
        f"C={quoted(runtime)}", f"P={quoted(python)}",
        f'test "$(git -C "$C" rev-parse HEAD)" = {quoted(commit)}',
        'test -z "$(git -C "$C" status --porcelain)"',
        'cd "$C"', 'export PYTHONPATH="$C:$C/benchmarks"',
    )) + "\n"


def render(runtime, commit, python, path, spec, spec_pin, plan, plan_pin,
           out, status, root, graphroot):
    """Return two complete scripts, with independently bound paths."""
    spec, plan, out, status, root, graphroot = map(
        absolute, (spec, plan, out, status, root, graphroot))
    for pin in (spec_pin, plan_pin):
        if not re.fullmatch(r"[0-9a-f]{64}", pin):
            raise ValueError("invalid evidence hash")
    doc = queue.pinned(spec, spec_pin)
    matches = [r for r in doc["lanes"] if r == {
        "plan_path": plan, "plan_sha256": plan_pin, "out": out}]
    if len(matches) != 1:
        raise ValueError("lane does not match pinned observer specification")
    queue.pinned(plan, plan_pin)
    base = preamble(runtime, commit, python, path)
    prefix = Path(out).name.removesuffix("-queue")
    if prefix == Path(out).name or not prefix:
        raise ValueError("lane output must end in -queue")
    terminal = Path(out).with_name(prefix + "-service-terminal")
    log = Path(out).with_name(prefix + "-service.log")
    ready = (
        "from fail_closed_guard import heartbeat,watchdog_contract,proc;"
        f"watchdog_contract.require_watchdog_readiness(heartbeat.alive_path({root!r}),"
        f"graphroot={graphroot!r},snapshot=proc.snapshot)"
    )
    lane = base + "\n".join((
        f"R={quoted(root)}", f"T={quoted(terminal)}",
        f"exec >>{quoted(log)} 2>&1",
        'if test -e "$T"; then exec sleep 86400; fi',
        f'while ! "$P" -c {quoted(ready)} >/dev/null 2>&1 || '
        'test -e "$R/STOP" || test -e "$R/P1_BOUNDARY_CLAIM"; do sleep 5; done',
        "rc=0",
        f'"$P" scripts/p1_selected_queue.py --plan {quoted(plan)} '
        f'--plan-sha256 {plan_pin} --out {quoted(out)} --root "$R" --armed || rc=$?',
        'printf "%s\\n" "$rc" > "$T"',
        'echo "LANE_TERMINAL $rc $(date -Ins)"', 'exec sleep 86400',
    )) + "\n"
    observer = base + (
        f'exec "$P" scripts/p1_selected_lane_observer.py --spec {quoted(spec)} '
        f'--spec-sha256 {spec_pin} --status {quoted(status)} --root {quoted(root)}\n'
    )
    return lane, observer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("runtime", "commit", "python", "path", "spec", "spec-pin",
              "plan", "plan-pin", "out", "status", "root", "graphroot", "dest"):
        parser.add_argument("--" + k, required=True)
    a = vars(parser.parse_args(argv))
    dest = Path(a.pop("dest"))
    absolute(dest)
    lane, observer = render(**a)
    dest.mkdir(mode=0o700)
    for name, body in (("lane.run", lane), ("observer.run", observer)):
        p = dest / name
        with p.open("x") as f:
            f.write(body)
        p.chmod(0o700)
    print(json.dumps({"lane": str(dest / "lane.run"),
                      "observer": str(dest / "observer.run"),
                      "qualification_claim": False}))


if __name__ == "__main__":
    main()
