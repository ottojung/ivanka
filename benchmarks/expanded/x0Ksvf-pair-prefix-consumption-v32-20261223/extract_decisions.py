"""Extract the fixed pair-prefix consumption lines from arm logs into TSV."""
import re
import sys
from pathlib import Path

LINE = re.compile(
    r"IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=(\d+) pairs=(\d+) "
    r"fragments=(\d+) copies=(\d+) dominated=(\w+) baseline=(\w+) "
    r"selected=(\w+)")

rows = []
for path in sys.argv[1:]:
    arm = Path(path).stem
    for line in Path(path).read_text(errors="replace").splitlines():
        match = LINE.search(line)
        if match:
            rows.append((arm, *match.groups()))
print("arm\tcomponent\tpairs\tfragments\tcopies\t"
      "dominated\tbaseline\tselected")
for row in rows:
    print("\t".join(row))
