"""Post-truth scoring dump for the v9 sealed arms; runs no assembler arm."""
import json
import sys
from pathlib import Path

from benchmarks.expanded.pcr_jackpot_umi_molecule import score_output


def main(data_root, out_dir):
    data_root, out_dir = Path(data_root), Path(out_dir)
    rows = [json.loads(line) for line in (out_dir / "runs.jsonl").read_text().splitlines()]
    scoring = {}
    for row in rows:
        case = data_root / row["case"]
        output = out_dir / row["label"] / f"{row['case']}.fasta"
        result = score_output(case, output)
        result["sha256"] = row["record"]["sha256"]
        result["rc"] = row["record"]["rc"]
        scoring[row["label"]] = result
    (out_dir / "scoring.json").write_text(
        json.dumps(scoring, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"arms": len(scoring)}, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
