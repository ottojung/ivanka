"""Attach only digest-bound PX/remap rescores to an authenticated public join."""
import json
from pathlib import Path

from benchmarks.uncovered_consensus import METHOD, LOW_COVERAGE_METHOD, read_final
from .current_exact import require, sha

SCHEMA = "ivanka.extended-uncovered-alignment-readback.v1"


class ExtendedRegistry:
    def __init__(self, path, expected, root):
        require(sha(path) == expected, "extended uncovered registry digest differs")
        report = json.loads(Path(path).read_text())
        require(report["schema"] == SCHEMA and report["method"] == METHOD
                and report["low_coverage_method"] == LOW_COVERAGE_METHOD,
                "extended uncovered registry method differs")
        self.entries = report["entries"]
        self.digest = expected
        self.root = Path(root).resolve()
        self.verified = {}

    def lookup(self, cohort, alias, tool, row):
        from .uncovered_extended import token
        key = token(cohort, alias, tool)
        entry = self.entries.get(key)
        if entry is None:
            return None
        source, rescore = entry["source"], entry["rescore"]
        proof = row.get("measurement_evidence", {}).get(tool, {})
        reads = proof.get("input_sha256") or proof.get("read_sha256")
        if (source["image_sha256"] != proof.get("image_sha256")
                or source["reads"] != reads
                or source["covered_sha256"] != proof.get("output_sha256")):
            # Superseded or legacy public evidence is not a substitute for
            # the exact receipt which was rescored.
            return None
        require(source["cohort"] == cohort and source["alias"] == alias
                and source["tool"] == tool, "extended entry identity differs")
        if key not in self.verified:
            if tool == "micall-remap":
                receipt = self.root / "remap/receipts" / (alias + ".json")
                require(sha(receipt) == source["receipt_file_sha256"],
                        "remap receipt changed after rescore")
                raw = json.loads(receipt.read_text())
                final = Path(raw["outputs"]["final_max_path_retained"])
                folder = final.parent
                require(raw["image"]["id"] == source["image_sha256"]
                        and raw["inputs"]["read_sha256"] == source["reads"]
                        and raw["outputs"]["conseq_csv_sha256"] == source["covered_sha256"]
                        and (folder / "receipt.json").read_bytes() == receipt.read_bytes(),
                        "remap source changed after rescore")
                require(folder.resolve() == folder and (folder.parent == self.root / "remap/attempts"
                        or (alias == "R001" and folder == Path(
                            "/workspace/YCFluvWKhAem0xYTtXHk3v-r001-remap015ycf-attempt"))),
                        "remap source escaped retained attempt")
            else:
                name = tool + "-" + ("physical" if cohort == "real" else "synthetic") + "-PX-" + alias
                receipt = self.root / "receipts" / (name + ".json")
                require(sha(receipt) == source["receipt_file_sha256"],
                        "PX receipt changed after rescore")
                raw = json.loads(receipt.read_text())
                require(raw["image_sha256"] == source["image_sha256"]
                        and raw["input_sha256"] == source["reads"]
                        and raw["output_sha256"] == source["covered_sha256"]
                        and raw["outcome"] == "success", "PX source changed after rescore")
                folder = self.root / "outputs" / (tool + "-PX-" + alias)
                require(folder.resolve() == folder, "PX output escaped retained attempt")
            require(read_final(folder, uncovered=False)["sha256"] == source["covered_sha256"]
                    and read_final(folder)["sha256"] == rescore["uncovered"]["output_sha256"],
                    "extended output changed after rescore")
            self.verified[key] = rescore
        return self.verified[key]
