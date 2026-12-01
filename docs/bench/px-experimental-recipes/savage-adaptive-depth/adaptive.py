"""Benchmark adapter: keep explicit patch counts except the frozen default 1."""
import json
import os
import sys
from depth import plan, read_sequences


def adapt(argv):
    args = list(argv)
    required = ("--split", "-p1", "-p2")
    if any(args.count(flag) != 1 for flag in required):
        return args, None
    idx = args.index("--split") + 1
    if args[idx:idx+1] != ["1"]:
        return args, None
    paths = [args[args.index(flag)+1] for flag in ("-p1", "-p2")]
    if paths[0] == paths[1]:
        raise ValueError("paired reads must be distinct")
    record = plan(lambda: read_sequences(paths))
    args[idx] = str(record["patches"])
    return args, record


def main():
    args, record = adapt(sys.argv[1:])
    if record is not None:
        print("SAVAGE_READ_DEPTH " + json.dumps(record, sort_keys=True),
              file=sys.stderr, flush=True)
    exe = "/opt/python27/bin/python2.7"
    os.execv(exe, [exe, "/opt/savage/haploconduct.py", "savage", "--revcomp", *args])


if __name__ == "__main__":
    main()
