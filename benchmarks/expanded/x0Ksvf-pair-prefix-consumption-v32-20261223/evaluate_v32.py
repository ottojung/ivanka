"""Evaluate the predeclared v32 gates G3/G5 and write decision.tsv."""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EVIDENCE = ROOT / "ivanka/benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v32-20261223"
ARMS = ROOT / "arms/v32"
LINE = re.compile(
    r"IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=(\d+) pairs=(\d+) "
    r"fragments=(\d+) copies=(\d+) dominated=(\w+) baseline=(\w+) "
    r"selected=(\w+)")

cases = [line.split("\t")[0]
         for line in (EVIDENCE / "cohort.tsv").read_text().splitlines()[1:]]
expected = {line.split("\t")[0]
            for line in (EVIDENCE / "reachability.tsv").read_text().splitlines()[1:]
            if line.split("\t")[3] != "0"}

rows, problems = [], []
seen = set()
for case in cases:
    for arm in ("OFF", "ON"):
        result = (ARMS / f"{arm}-{case}.result").read_text().split("\t")
        if result[2] != "0":
            problems.append(f"{arm}-{case}: rc={result[2]}")
        if arm == "OFF":
            off = (ARMS / f"OFF-{case}.fasta").read_bytes()
            continue
        on = (ARMS / f"ON-{case}.fasta").read_bytes()
        matches = [LINE.search(line) for line in
                   (ARMS / f"ON-{case}.log").read_text().splitlines()]
        matches = [m for m in matches if m]
        if matches:
            seen.add(case)
        for m in matches:
            component, pairs, fragments, copies, dominated, baseline, selected = m.groups()
            rows.append((case, arm, component, pairs, fragments, copies,
                         dominated, baseline, selected))
            identity = "true" if baseline == "true" and dominated == "false" else "false"
            if selected != identity:
                problems.append(f"{case}: selected identity violated {m.group(0)}")
            if baseline == "false" and selected == "true":
                problems.append(f"{case}: selected without baseline")
        if len(matches) > 1:
            problems.append(f"{case}: {len(matches)} ON rows")
        suppressed = any(m.group(7) == "false" for m in matches)
        if not suppressed and on != off:
            problems.append(f"{case}: ON differs from OFF with no suppression")
        if suppressed:
            on_names = [line for line in on.splitlines() if line.startswith(">")]
            off_names = [line for line in off.splitlines() if line.startswith(">")]
            if not set(on_names) <= set(off_names):
                problems.append(f"{case}: ON has a contig absent from OFF")

if seen != expected:
    problems.append(f"reach set differs: missing {sorted(expected - seen)} "
                    f"extra {sorted(seen - expected)}")

print("case\tarm\tcomponent\tpairs\tfragments\tcopies\t"
      "dominated\tbaseline\tselected")
for row in rows:
    print("\t".join(row))
baselines = sum(1 for row in rows if row[7] == "true")
dominated = sum(1 for row in rows if row[6] == "true")
print(f"# rows={len(rows)} baseline_true={baselines} dominated_true={dominated}",
      file=sys.stderr)
for problem in problems:
    print(f"PROBLEM {problem}", file=sys.stderr)
print("GATES-PASS" if not problems else "GATES-FAIL", file=sys.stderr)
sys.exit(0 if not problems else 1)
