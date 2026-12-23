"""Build reachability.tsv from the disclosed screen logs of a declared cohort."""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
CASES = Path(sys.argv[2]).read_text().split()

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

print("case\trc\teligible_true\tconsumption_rows\tlog\tfasta")
for case in CASES:
    log = ROOT / "runs" / f"pilot-{case}-ON.log"
    fasta = ROOT / "runs" / f"pilot-{case}-ON.fasta"
    result = (ROOT / "runs" / "screen" / f"{case}.result").read_text()
    rc = re.search(r"rc=(\d+)", result).group(1)
    text = log.read_text(errors="replace")
    eligible = len(re.findall(r"ELIGIBILITY.*eligible=true", text))
    rows = len(re.findall(r"PAIR_PREFIX_CONSUMPTION", text))
    print(f"{case}\t{rc}\t{eligible}\t{rows}\t{sha256(log)}"
          f"\t{sha256(fasta) if fasta.exists() else '-'}")
