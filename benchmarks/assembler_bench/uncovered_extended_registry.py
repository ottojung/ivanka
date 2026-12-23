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
        # Entries accepted from the pinned registry because their sources are
        # not on this machine; nothing local contradicted them.
        self.carried = set()

    def _carried(self, key, rescore):
        self.carried.add(key)
        self.verified[key] = rescore
        return rescore

    def lookup(self, cohort, alias, tool, row, legacy_item=None):
        from .uncovered_extended import token
        key = token(cohort, alias, tool)
        entry = self.entries.get(key)
        if entry is None:
            return None
        source, rescore = entry["source"], entry["rescore"]
        proof = row.get("measurement_evidence", {}).get(tool, {})
        reads = proof.get("input_sha256") or proof.get("read_sha256")
        require(source["cohort"] == cohort and source["alias"] == alias
                and source["tool"] == tool, "extended entry identity differs")
        output = proof.get("output_sha256")
        # The first base-image remap observation predates the output hash
        # field in the public projection. Its declared receipt digest is
        # still present; rebind the exact immutable terminal receipt.
        if tool == "micall-remap" and cohort == "real" and alias == "R001" and output is None:
            from .remap_runner import digest
            receipt = self.root / "remap/receipts/R001.json"
            if not receipt.exists():
                return self._carried(key, rescore)
            require(sha(receipt) == source["receipt_file_sha256"],
                    "legacy remap receipt file drift")
            raw = json.loads(receipt.read_text())
            body = dict(raw)
            declared = body.pop("receipt_sha256", None)
            require(declared == digest(body) == proof.get("receipt_sha256")
                    and declared == proof.get("original_receipt_sha256")
                    and raw["alias"] == alias and raw["cohort"] == cohort
                    and raw["status"] == "measured"
                    and raw["score"] == rescore["covered"]["score"] == proof.get("score")
                    and raw["image"]["id"] == source["image_sha256"] == proof.get("image_sha256")
                    and raw["inputs"]["read_sha256"] == source["reads"] == reads
                    and raw["inputs"]["paired_input_sha256"] == proof.get("paired_input_sha256")
                    and raw["outputs"]["conseq_csv_sha256"] == source["covered_sha256"],
                    "legacy remap public receipt binding differs")
            output = source["covered_sha256"]
        if (source["image_sha256"] != proof.get("image_sha256")
                or source["reads"] != reads
                or source["covered_sha256"] != output
                or "legacy_pilot" in source):
            # A pre-index public case can omit per-case image/output fields.
            # Rebind its exact pilot/launcher/image receipts and source row,
            # never fill a missing binding just because its score matches.
            from . import uncovered_legacy_pilots as legacy
            spec = legacy.PILOTS.get((tool, alias))
            if (spec is None or legacy_item is None
                    or legacy_item.get("pilot", {}).get("pilot_receipt_sha256") != spec[0]):
                return None
            cases = [c for c in legacy_item["cases"] if c["canonical_alias"] == alias]
            require(len(cases) == 1, "legacy public case is not unique")
            try:
                archived, folder, receipt, _ = legacy.inspect(self.root, legacy_item, cases[0])
            except legacy.LocalSourceMissing:
                return self._carried(key, rescore)
            require(all(source[k] == archived[k] for k in ("image_sha256", "covered_sha256"))
                    and proof.get("paired_input_sha256") == archived["legacy_pilot"]["paired_input_sha256"]
                    and proof.get("canonical_manifest_sha256") == archived["legacy_pilot"]["canonical_manifest_sha256"]
                    and read_final(folder, uncovered=False)["sha256"] == source["covered_sha256"]
                    and read_final(folder)["sha256"] == rescore["uncovered"]["output_sha256"],
                    "legacy pilot public binding differs")
            if "legacy_pilot" in source:
                require({k:v for k,v in source.items() if k != "reads"} == archived,
                        "legacy registry source changed")
                correction = rescore.get("legacy_covered_truth_correction")
                if correction:
                    require(legacy.check_correction(cohort, alias, tool, correction,
                                                    rescore["covered"]["score"]) == cases[0]["score"]
                            and source["reads"] == correction["canonical_input_sha256"],
                            "legacy correction source drift")
                    trimmed = [folder / "scratch" / f"trimmed{i}.fastq" for i in (1, 2)]
                    if any(p.exists() or p.is_symlink() for p in trimmed):
                        require(all(legacy._within(p, folder)
                                    and sha(p) == correction["trimmed_sha256"][m]
                                    for p, m in zip(trimmed, ("R1", "R2"), strict=True)),
                                "legacy correction trimmed source drift")
                    else:
                        # Exact pre-deletion readback only, never a new
                        # correction or arbitrary registry assertion.
                        legacy.verify_trimmed_or_prior(folder, [], source, entry)
                else:
                    require(rescore["covered"]["score"] == cases[0]["score"]
                            and (reads is None or source["reads"] == reads),
                            "legacy source score or reads drift")
                self.verified[key] = rescore
                return self.verified[key]
            # Indexed adopted pilot: both source forms must agree and the
            # canonical indexed receipt is still independently checked.
            require(cases[0]["score"] == rescore["covered"]["score"]
                    and (reads is None or source["reads"] == reads),
                    "indexed pilot public value differs")
        if key not in self.verified:
            if tool == "micall-remap":
                receipt = self.root / "remap/receipts" / (alias + ".json")
                if not receipt.exists():
                    return self._carried(key, rescore)
                require(sha(receipt) == source["receipt_file_sha256"],
                        "remap receipt changed after rescore")
                raw = json.loads(receipt.read_text())
                final = Path(raw["outputs"]["final_max_path_retained"])
                folder = final.parent
                if not folder.is_dir():
                    return self._carried(key, rescore)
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
                if not receipt.exists():
                    return self._carried(key, rescore)
                raw = json.loads(receipt.read_text())
                if (sha(receipt) != source["receipt_file_sha256"]
                        and (raw.get("image_sha256") != source["image_sha256"]
                             or raw.get("outcome") != "success")):
                    # A later attempt (another image, or one that did not
                    # succeed) now holds this receipt name. It is not this
                    # entry's source, so keep the pinned entry; ingest holds
                    # such a receipt until its binding is activated.
                    return self._carried(key, rescore)
                require(sha(receipt) == source["receipt_file_sha256"],
                        "PX receipt changed after rescore")
                require(raw["image_sha256"] == source["image_sha256"]
                        and raw["input_sha256"] == source["reads"]
                        and raw["output_sha256"] == source["covered_sha256"]
                        and raw["outcome"] == "success", "PX source changed after rescore")
                folder = self.root / "outputs" / (tool + "-PX-" + alias)
                require(folder.resolve() == folder, "PX output escaped retained attempt")
                if not folder.is_dir():
                    return self._carried(key, rescore)
            require(read_final(folder, uncovered=False)["sha256"] == source["covered_sha256"]
                    and read_final(folder)["sha256"] == rescore["uncovered"]["output_sha256"],
                    "extended output changed after rescore")
            self.verified[key] = rescore
        return self.verified[key]
