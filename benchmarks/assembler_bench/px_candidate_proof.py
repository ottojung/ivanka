"""Read-only verification of a successful external assembler repair pilot."""
import hashlib
import json
import re
from pathlib import Path

from . import px_cohort_scheduler as sched, px_execution as ex
from . import px_timing_semantics as timing
from .exploratory_runtime.pilot import guarded_argv


def read(path):
    return json.loads(Path(path).read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def runner(root, tool, digest):
    require(isinstance(digest, str) and sched.SHA256.fullmatch(digest),
            "invalid pilot runner receipt digest")
    paths = [p for p in root.glob(f"run-{tool}-*.json")
             if not p.is_symlink() and sched.sha256_file(p) == digest]
    require(len(paths) == 1, "pilot runner receipt missing or ambiguous")
    return paths[0], read(paths[0])


def name_from_events(path, cid, tool):
    """Recover only the random command-name token, never trust the image tag."""
    with Path(path).open() as stream:
        names = {row.get("Name") for line in stream if cid in line
                 for row in (json.loads(line),)
                 if row.get("ID") == cid and row.get("Type") == "container"
                 and row.get("Status") == "create"}
    require(len(names) == 1, "pilot creation event missing or ambiguous")
    name = names.pop()
    require(isinstance(name, str) and re.fullmatch(
        rf"px-{re.escape(tool)}-[0-9a-f]{{16}}", name), "invalid pilot name")
    return name


def verify_command(root, tool, image, case, output, source, name, run, state):
    require(re.fullmatch(rf"px-{re.escape(tool)}-[0-9a-f]{{16}}", name),
            "invalid pilot name")
    timer = Path(source).resolve() / "benchmarks/inside_container_timing.py"
    require(timing.timer_is_pinned(timer), "pilot timer source changed")
    argv = ex.micall_argv(tool, image, case, output)
    argv[argv.index("--name") + 1] = name
    argv[argv.index(f"{ex.TIMER}:/ivanka-timer.py:ro")] = f"{timer}:/ivanka-timer.py:ro"
    ex.assert_reference_blind(argv)
    ident = run.stem.removeprefix("run-")
    require(re.fullmatch(rf"{re.escape(tool)}-[0-9]+", ident),
            "invalid guarded runner identity")
    bound = guarded_argv(argv, root / f"pilot-{ident}.cid")
    expected = hashlib.sha256(repr(bound).encode()).hexdigest()
    require(state.get("argv_sha256") == expected,
            "guarded argv does not bind the exact image, inputs, output and timer")
    return expected
