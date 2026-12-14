#!/usr/bin/env python3
"""Recover the sealed strand v1 predeclaration from the durable agent log.

The original evidence directory is gone. The Antonina agent transcript is a
JSONL record of tool calls; the `write` call for evidence/PREDECLARATION.md is
still present. This script extracts that exact content and checks the sealed
sha256 posted on the board before the experiment ran.
"""
import hashlib
import json
import sys

LOG = ("/home/lubko/.local/state/antonina/agents/"
       "8dGA3CI7EeUSQcrWoiYRfY-sold/output.log")
SEALED = "9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53"
SUFFIX = "/evidence/PREDECLARATION.md"


def recover():
    with open(LOG, errors="replace") as handle:
        for line in handle:
            if not line.startswith("{"):
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if record.get("type") != "tool_use":
                continue
            part = record.get("part", {})
            if part.get("tool") != "write":
                continue
            tool_input = part.get("state", {}).get("input", {}) or {}
            if tool_input.get("path", "").endswith(SUFFIX):
                return tool_input["content"]
    raise SystemExit("no write of the sealed predeclaration found")


def main():
    content = recover()
    digest = hashlib.sha256(content.encode()).hexdigest()
    print("source:", LOG)
    print("sealed sha256: ", SEALED)
    print("recovered sha256:", digest)
    if digest != SEALED:
        print("MISMATCH", file=sys.stderr)
        return 1
    print("verified: recovered bytes match the sealed predeclaration")
    return 0


if __name__ == "__main__":
    sys.exit(main())
