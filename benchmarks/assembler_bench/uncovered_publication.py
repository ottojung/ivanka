"""Explicit score revision boundary: never mix covered and uncovered scores."""
import csv
import json
import math
import hashlib
from pathlib import Path

from benchmarks.uncovered_consensus import (
    METHOD, LOW_COVERAGE_METHOD, PHYSICAL_ORIGIN, SYNTHETIC_ORIGIN, read_final,
)
from .current_exact import binding, key, require, sha

from benchmarks.weighted_alignment import (
    EVIDENCE, METHOD as WEIGHT_METHOD, MINIMUM, UNMAPPED, WEIGHTED,
    WEIGHT_TOOLS, shared_minimum, weighted_scores, validate_evidence,
    read_if_available,
)

REVISION = "uncovered_whole_seed_max_v1"
SCHEMA = "ivanka.current-uncovered-alignment-readback.v1"
ORIGINS = {"real": PHYSICAL_ORIGIN, "synthetic": SYNTHETIC_ORIGIN,
           "combined": "mixed_uncovered_alignment_score_units_diagnostic_v1"}
DIAGNOSTICS = {
    "covered_alignment_score": ("Coverage-filtered MiCall alignment", "alignment points"),
    "uncovered_final_acgt_bases": ("Unfiltered final called bases", "bases"),
    "covered_final_acgt_bases": ("100×-filtered final called bases", "bases"),
    "low_coverage_acgt_bases": ("Called bases suppressed by 100× cutoff", "bases"),
    "low_coverage_acgt_fraction": ("Fraction of called bases suppressed by 100× cutoff", "fraction"),
}


WEIGHT_DIAGNOSTICS = {
    WEIGHTED: ("Weighted covered alignment (MiCall)", "fraction"),
    UNMAPPED: ("Estimated unmapped-to-covered fraction", "fraction"),
    MINIMUM: ("Shared minimum unmapped-to-covered fraction", "fraction"),
}


def refresh_weighted(run):
    """One explained fraction and sample scale for every measured method."""
    # Remove the obsolete derived metric from incoming legacy snapshots.
    run.pop("reconstruction_regret_revision", None)
    run.pop("reconstruction_regret_roster", None)
    run["weighted_alignment_revision"] = WEIGHT_METHOD
    run["weight_reference_tools"] = list(WEIGHT_TOOLS)
    for row in run["samples"]:
        diagnostics = row.setdefault("diagnostics", {})
        for diag in diagnostics.values():
            diag.pop("useful_reconstruction_regret", None)
            for k in WEIGHT_DIAGNOSTICS:
                diag.pop(k, None)
        covered = {t: diagnostics.get(t, {}).get("covered_alignment_score")
                   for t in run["tools"] if t not in row.get("failures", [])}
        evidence = row.get(EVIDENCE, {})
        unmapped = {t: validate_evidence(e) for t, e in evidence.items()
                    if covered.get(t) is not None}
        for t, u in unmapped.items():
            diagnostics[t][UNMAPPED] = u
        minimum = shared_minimum(covered, unmapped)
        scores = weighted_scores(covered, minimum)
        if minimum is not None:
            for t, v in covered.items():
                if v is not None:
                    diagnostics[t][MINIMUM] = minimum
        for t, score in scores.items():
            diagnostics[t][WEIGHTED] = score


class Registry:
    """Approved immutable rescore snapshot, re-bound to each archived source."""

    def __init__(self, path, expected, physical_data, synthetic_data, coverage=None, extended=None, weight_registry=None):
        require(sha(path) == expected, "uncovered registry digest differs")
        report = json.loads(Path(path).read_text())
        require(report["schema"] == SCHEMA and report["method"] == METHOD
                and report["low_coverage_method"] == LOW_COVERAGE_METHOD,
                "uncovered registry method differs")
        self.digest = expected
        self.entries = report["entries"]
        self.unavailable = report["unavailable"]
        self.seen = set()
        self.attached = {}
        self.coverage = coverage
        self.extended = extended
        self.weight_registry = weight_registry
        self.weight_evidence = {}
        if weight_registry is not None and weight_registry.source_registry_sha256 != expected:
            raise ValueError("weight registry source differs")
        with (Path(physical_data) / "manifest.tsv").open() as f:
            real = sorted(r["sample"] for r in csv.DictReader(f, delimiter="\t"))
        synth = sorted(r["id"] for r in json.loads(
            (Path(synthetic_data) / "cohort.json").read_text())["cases"])
        self.aliases = {
            "real": {x: f"R{i:03d}" for i, x in enumerate(real, 1)},
            "synthetic": {x: f"H{i:03d}" for i, x in enumerate(synth, 1)},
        }

    def attach(self, cohort, case, tool, image, reads, final, expected, *, weight_pins=None):
        token = key(cohort, case, tool)
        require(token not in self.seen, "duplicate uncovered source")
        self.seen.add(token)
        entry = self.entries.get(token)
        if entry:
            folder = Path(final).parent
            if folder.name == "scratch":
                folder = folder.parent
            r = entry["rescore"]
            require(entry["source"] == binding(image, reads, expected)
                    and sha(final) == expected
                    and r["covered"]["output_sha256"] == expected
                    and r["uncovered"]["score_origin"] == ORIGINS[cohort]
                    and read_final(folder)["sha256"] == r["uncovered"]["output_sha256"],
                    "uncovered rescore source drift")
            self.attached[cohort, self.aliases[cohort][case], tool] = r
            fp = hashlib.sha256("".join(reads).encode()).hexdigest()
            proof = (self.weight_registry.lookup(cohort, tool, fp, image, expected)
                     if self.weight_registry is not None else None)
            if proof is None:
                proof = read_if_available(folder, image=image, input_sha256=fp,
                                          final_sha256=expected, expected=weight_pins)
            elif weight_pins is not None and (proof["nuc_sha256"] != weight_pins.get("nuc.csv")
                  or proof["remap_counts_sha256"] != weight_pins.get("remap_counts.csv")):
                raise ValueError("weight registry differs from original output digests")
            if proof is not None:
                self.weight_evidence[cohort, self.aliases[cohort][case], tool] = proof
        elif token not in self.unavailable:
            raise ValueError("unaccounted successful uncovered source")
        if self.coverage is not None:
            return self.coverage.attach(cohort, case, tool, image, reads, final, expected)
        return {}, None

    def finish(self):
        require(self.seen == set(self.entries) | set(self.unavailable),
                "unmatched uncovered rescore evidence")
        if self.coverage is not None:
            self.coverage.finish()

    def migrate(self, document, evidence=None):
        from .public_psi import public_matrix
        legacy_items = {a["id"]: a for a in (evidence or {}).get("assemblers", [])}
        for run in document["runs"]:
            cohort = run["cohort"]
            run["alignment_revision"] = REVISION
            run["score_origin"] = ORIGINS[cohort]
            run["uncovered_registry_sha256"] = self.digest
            extended = getattr(self, "extended", None)
            if extended is not None:
                run["uncovered_extended_registry_sha256"] = extended.digest
            for row in run["samples"]:
                alias = row["alias"]
                source_cohort = cohort
                if cohort == "combined":
                    source_cohort = "real" if alias.startswith("R-") else "synthetic"
                    alias = alias[2:]
                for tool in run["tools"]:
                    old = row["score"].get(tool)
                    if old is None or tool in row["failures"]:
                        continue
                    diag = row.setdefault("diagnostics", {}).setdefault(tool, {})
                    diag["covered_alignment_score"] = old
                    proof = getattr(self, "weight_evidence", {}).get((source_cohort, alias, tool))
                    if proof is not None:
                        row.setdefault(EVIDENCE, {})[tool] = proof
                    if tool in row.get("truth_recovery", {}):
                        row.setdefault("covered_truth_recovery", {})[tool] = row["truth_recovery"].pop(tool)
                    r = self.attached.get((source_cohort, alias, tool))
                    extended_source = None
                    if r is None and extended is not None:
                        r = extended.lookup(source_cohort, alias, tool, row, legacy_items.get(tool))
                        if r is not None:
                            from .uncovered_legacy_pilots import PILOTS
                            if (tool, alias) in PILOTS:
                                extended_source = extended.entries[
                                    ":".join((source_cohort, alias, tool))]["source"]
                    if r is None:
                        # PX/remap covered evidence remains available in the
                        # secondary metric, not in the uncovered ranking.
                        row["score"][tool] = None
                        continue
                    correction = r.get("legacy_covered_truth_correction")
                    if correction is not None:
                        from .uncovered_legacy_pilots import check_correction
                        require(check_correction(source_cohort, alias, tool, correction,
                                                 r["covered"]["score"]) == old,
                                "historical wrong truth value differs")
                        diag["covered_alignment_score"] = r["covered"]["score"]
                        proof = row["measurement_evidence"][tool]
                        require(proof["input_sha256"] == correction["historical_input_sha256"]
                                and proof["truth_sha256"] == correction["historical_truth_sha256"]
                                and proof["output_sha256"] == correction["historical_scratch_output_sha256"],
                                "historical correction input provenance differs")
                        proof["legacy_covered_truth_correction"] = correction
                        proof["input_sha256"] = correction["canonical_input_sha256"]
                        proof["truth_sha256"] = correction["canonical_truth_sha256"]
                        proof["output_sha256"] = correction["covered_output_sha256"]
                    else:
                        require(r["covered"]["score"] == old, "public covered score drift")
                    if extended_source is not None:
                        # The existing lookup has reverified the exact
                        # indexed/pilot source; retain its canonical binding
                        # for the raw-alignment join, not a guessed image.
                        proof = row["measurement_evidence"][tool]
                        for field, value in (
                            ("image_sha256", extended_source["image_sha256"]),
                            ("output_sha256", extended_source["covered_sha256"]),
                            ("input_sha256", extended_source["reads"]),
                        ):
                            require(proof.get(field, value) == value,
                                    "legacy canonical source differs")
                            proof[field] = value
                    require(r["uncovered"]["score_origin"] == ORIGINS[source_cohort],
                            "uncovered score unit drift")
                    score = r["uncovered"]["score"]
                    require(type(score) in (int, float) and math.isfinite(score) and score >= 0,
                            "invalid uncovered score")
                    row["score"][tool] = score
                    diag.update({k: v for k, v in r["low_coverage"].items() if v is not None})
                    if "per_truth" in r["uncovered"]:
                        row.setdefault("truth_recovery", {})[tool] = {
                            k: round(v["fraction"], 10) for k, v in r["uncovered"]["per_truth"].items()}
                # Do not carry old private threshold state into the new view.
                row.pop("floor_ok", None)
            run["alignment_progress"] = {
                t: sum(s["score"].get(t) is not None for s in run["samples"])
                for t in run["tools"]}
            refresh_weighted(run)
            run["dominance_matrix"] = public_matrix(run)
        return document
