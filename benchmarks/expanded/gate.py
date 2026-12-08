"""Fail-closed 198-real + 464-synthetic, seven-assembler qualification gate.

Alignment and peak RAM on valid paired observations; completeness is separate.
"""
import argparse
import json
import math
from pathlib import Path
import sys

from .adapters import ASSEMBLERS
from .synthetic import ACTIVE_FAMILIES

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from .gate_metrics import compare_cohort, valid_score  # noqa: E402
from .gate_ram_evidence import attach_resources  # noqa: E402
from benchmarks.uncovered_consensus import COVERED_PHYSICAL_ORIGIN, COVERED_SYNTHETIC_ORIGIN  # noqa: E402


BASELINES = tuple(name for name in ASSEMBLERS if name != "ivanka")
SCORE_FLOOR = 0.90
MAX_WALL = 3000
# The gate scores downstream MiCall output, never the assembler's FASTA.
SCORE_ORIGIN = "micall_final_max_reference_panel_v1"
SCORE_ORIGINS = {"real": SCORE_ORIGIN, "synthetic": SCORE_ORIGIN}
TIMING_ORIGIN = "micall_in_container_monotonic_v1"
TRUTH_SCHEMA = "ivanka.hxb2_truth_validation.v1"
TRUTH_SCHEMAS = {TRUTH_SCHEMA, "ivanka.hxb2_truth_validation.v2",
                 "ivanka.hxb2_truth_validation.v3",
                 "ivanka.mixed_viral_truth_validation.v4"}
MULTITRUTH_SCORE_ORIGIN = "micall_final_max_abundant_truths_balanced_v2"


def eligible_truth(row):
    """Require a pinned validator report from HXB2-derived synthetic input.

    A declared hash alone is not a proof of truth ancestry; the source
    validator and signed inputs must be independently checked externally.
    """
    proof = row.get("truth_validation")
    return (isinstance(proof, dict)
            and proof.get("schema") in TRUTH_SCHEMAS
            and (proof.get("schema") != "ivanka.hxb2_truth_validation.v3"
                 or (proof.get("split") == "development"
                     and proof.get("seed_start") == 0
                     and proof.get("normal_pairs") == 10000))
            and (proof.get("schema") != "ivanka.mixed_viral_truth_validation.v4"
                 or (proof.get("split") == "development"
                     and proof.get("seed_start") == 0
                     and proof.get("normal_pairs") == 10000
                     and proof.get("min_abundance") == 0.15
                     and proof.get("scoring_method") ==
                         "balanced_abundant_truths_v1"
                     and isinstance(proof.get("mixed_source_sha256"), str)
                     and len(proof["mixed_source_sha256"]) == 64))
            and proof.get("valid") is True
            and all(isinstance(proof.get(key), str)
                    and len(proof[key]) == 64
                    and all(c in "0123456789abcdef" for c in proof[key])
                    for key in ("cohort_sha256", "verification_sha256")))


def finite_positive(number):
    return (type(number) in (int, float) and math.isfinite(number)
            and number > 0)


def summarize_gate(records, *, real_count=198, synthetic_seeds=16,
                   families=ACTIVE_FAMILIES, resources=None, cohorts=("real", "synthetic"),
                   historical_covered=False, weight_registry=None, admission_registry=None,
                   raw_inventory=None):
    """Evaluate both cohorts under Intent 021, with explicit missingness."""
    records = attach_resources(records, resources or {})
    if weight_registry is not None and not historical_covered:
        records = [weight_registry.attach_rows([r])[0] if r.get("cohort") == "real" else r for r in records]
    synthetic_count = synthetic_seeds * len(families)
    expected = {key: count for key, count in (("real", real_count),
                ("synthetic", synthetic_count)) if key in cohorts}
    if not expected or set(expected) != set(cohorts):
        raise ValueError("invalid qualification cohort selection")
    canonical = (real_count == 198 and synthetic_seeds == 16
                 and tuple(families) == ACTIVE_FAMILIES)
    from benchmarks.weighted_alignment import METHOD, covered_arm, summarize_candidate
    from .p1_admission import METHOD as ADMISSION_METHOD, MIN_LENGTH_FRACTION
    from .p1_raw_readback import project_rows, ORIGIN
    from benchmarks.raw_multitruth_alignment import FAMILIES
    # Historical callers and noncanonical fixtures retain the old contract.
    # Canonical synthetic qualification derives the new score from source
    # evidence after verifying the original MAX receipt.
    use_raw=canonical and not historical_covered and "synthetic" in cohorts
    if use_raw:
        records=project_rows(records,inventory=raw_inventory)
    origins = ({"real": SCORE_ORIGIN, "synthetic": MULTITRUTH_SCORE_ORIGIN if canonical else SCORE_ORIGIN}
               if historical_covered else {"real": COVERED_PHYSICAL_ORIGIN, "synthetic": COVERED_SYNTHETIC_ORIGIN})
    report = {"psi_minimum_exponent": 0 if historical_covered else 1,
              "alignment_revision": ("historical_covered" if historical_covered else
                                     ORIGIN if use_raw and cohorts==("synthetic",) else
                                     "covered_unweighted_p1_v1" if cohorts == ("synthetic",) else METHOD),
              "alignment_revisions": {c: ("historical_covered" if historical_covered else
                                           METHOD if c == "real" else ORIGIN if use_raw else "covered_unweighted_p1_v1") for c in cohorts},
              "schema": ("ivanka.expanded.seven_way.v4" if historical_covered else
                         "ivanka.expanded.seven_way.v5"), "pass": False,
              "assemblers": list(ASSEMBLERS), "expected": expected,
              "families_expected": list(families), "errors": [],
              "comparisons": {}, "per_case": {},
              **({"worst_case_floor": SCORE_FLOOR} if historical_covered else
                 {"synthetic_admission_method": ADMISSION_METHOD, "synthetic_admission_length": MIN_LENGTH_FRACTION,
                  "synthetic_admission_similarity": .50, "synthetic_alignment_floor": .90}),
              "score_origins": origins,
              "ram_origin": "whole_container_sampled_rss_bytes",
              "completeness": {},
              "synthetic_truth_schema": TRUTH_SCHEMA}
    errors = report["errors"]
    ids = set()
    groups = {key: [] for key in expected}
    family_counts = {}
    for row in records:
        if not isinstance(row, dict):
            errors.append("invalid_row")
            continue
        name, cohort = row.get("id"), row.get("cohort")
        if not isinstance(name, str) or not name or name in ids:
            errors.append("duplicate_or_missing_sample_id")
            continue
        ids.add(name)
        if cohort not in groups:
            errors.append(name + ":unknown_cohort")
            continue
        groups[cohort].append(row)
        if cohort == "synthetic":
            family = row.get("family")
            family_counts[family] = family_counts.get(family, 0) + 1
    proofs = {
        json.dumps(row.get("truth_validation"), sort_keys=True)
        for row in groups.get("synthetic", [])
    }
    if len(proofs) > 1:
        errors.append("synthetic:mixed_truth_cohorts")
    elif proofs:
        proof = groups["synthetic"][0].get("truth_validation")
        if isinstance(proof, dict) and proof.get("schema") in TRUTH_SCHEMAS:
            report["synthetic_truth_schema"] = proof["schema"]
    if canonical and groups.get("synthetic") and (
            groups["synthetic"][0].get("truth_validation", {}).get("schema")
            != "ivanka.mixed_viral_truth_validation.v4"):
        errors.append("synthetic:canonical_requires_multitruth_v4")
    for cohort, count in expected.items():
        if len(groups[cohort]) != count:
            errors.append(f"{cohort}:expected_{count}_observed_{len(groups[cohort])}")
    if "synthetic" in groups:
        for family in families:
            if family_counts.get(family) != synthetic_seeds:
                errors.append(f"synthetic_family_{family}:expected_{synthetic_seeds}")
        if set(family_counts) != set(families):
            errors.append("unexpected_synthetic_family")
    candidate_images = {}
    for cohort, rows in groups.items():
        valid = []
        fingerprints = {tool: set() for tool in ASSEMBLERS}
        for row in rows:
            name = row["id"]
            values = row.get("results")
            if not isinstance(values, dict) or set(values) - set(ASSEMBLERS):
                errors.append(f"{name}:invalid_assembler_matrix")
                continue
            if not isinstance(row.get("input_sha256"), str) or len(row["input_sha256"]) < 16:
                errors.append(f"{name}:missing_input_provenance")
                continue
            if cohort == "synthetic" and not eligible_truth(row):
                errors.append(f"{name}:missing_verified_HXB2_truth")
                continue
            multi = (cohort == "synthetic"
                     and row.get("truth_validation", {}).get("schema")
                     == "ivanka.mixed_viral_truth_validation.v4")
            expected_origin = (MULTITRUTH_SCORE_ORIGIN if multi else SCORE_ORIGINS[cohort]) if historical_covered else origins[cohort]
            if use_raw and cohort=="synthetic" and row.get("family") in FAMILIES:
                expected_origin=ORIGIN
            if not historical_covered:
                try:
                    values = {t: covered_arm(a, cohort) for t, a in values.items()}
                except (ValueError, KeyError, TypeError, OverflowError):
                    errors.append(name + ":invalid_covered_alignment_evidence")
                    continue
            invalid = False
            for tool, arm in values.items():
                if not isinstance(arm, dict):
                    errors.append(f"{name}:{tool}:invalid_arm")
                    invalid = True
                    continue
                missing_alignment = (not historical_covered
                    and arm.get("status") == "alignment_unavailable"
                    and arm.get("execution_status") == "success"
                    and arm.get("score") is None
                    and arm.get("score_origin") == expected_origin
                    and isinstance(arm.get("alignment_unavailable"), str))
                if missing_alignment and expected_origin==ORIGIN:
                    errors.append(f"{name}:{tool}:raw_alignment_unavailable")
                if arm.get("status") != "success" and not missing_alignment:
                    if not historical_covered and tool == "ivanka" and arm.get("status") == "failed":
                        digest = arm.get("sha256")
                        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                            errors.append(f"{name}:candidate_failed_attempt_image_unavailable")
                            invalid = True
                        else:
                            fingerprints[tool].add(digest)
                    continue
                digest = arm.get("sha256")
                if (arm.get("score_origin") != expected_origin
                        or (not missing_alignment and not valid_score(arm)) or not isinstance(digest, str)
                        or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)):
                    errors.append(f"{name}:{tool}:invalid_success_evidence")
                    invalid = True
                    continue
                fingerprints[tool].add(digest)
            if invalid:
                continue  # Never compute a mixed-origin comparison.
            if not historical_covered and cohort == "synthetic":
                try:
                    witnesses = admission_registry.witness(row) if admission_registry else []
                except (ValueError, KeyError, TypeError):
                    witnesses = []
                    errors.append(name + ":invalid_synthetic_admission_evidence")
                report.setdefault("synthetic_admission_witnesses", {})[name] = witnesses
                if not witnesses:
                    errors.append(name + ":synthetic_reconstructability_not_demonstrated")
            valid.append({**row, "results": {k: v for k, v in values.items()
                          if isinstance(v, dict)}})
        for tool, digests in fingerprints.items():
            if len(digests) > 1:
                errors.append(f"{cohort}:{tool}:executable_changed_across_samples")
        candidate_images[cohort] = sorted(fingerprints["ivanka"])
        result = compare_cohort(valid, BASELINES, multi=cohort == "synthetic" and bool(rows) and all(
            row.get("truth_validation", {}).get("schema") == "ivanka.mixed_viral_truth_validation.v4"
            for row in rows), weighted=not historical_covered and cohort == "real",
            p1=not historical_covered and cohort == "synthetic", historical_psi=historical_covered)
        report["comparisons"][cohort] = result["comparisons"]
        report["per_case"][cohort] = result["per_case"]
        if not historical_covered and cohort == "real":
            report.setdefault("candidate_weighted_alignment", {})[cohort] = summarize_candidate(result["per_case"])
        report["completeness"][cohort] = result["completeness"]
        errors.extend(result["errors"])
    # A combined milestone may never pool two independently successful
    # candidate images. Preserve per-phase evaluation and the full release
    # completeness requirement; this field only describes common-image
    # numerical P0/P1 evidence.
    report["candidate_images_by_cohort"] = candidate_images
    common = (set(expected) == {"real", "synthetic"}
              and len(candidate_images.get("real", [])) == 1
              and candidate_images.get("real") == candidate_images.get("synthetic"))
    if not historical_covered and set(expected) == {"real", "synthetic"} and not common:
        errors.append("candidate_image_differs_between_cohorts_or_unavailable")
    report["benchmark_complete"] = all(c["complete"] for c in report["completeness"].values())
    report["observed"] = {name: len(rows) for name, rows in groups.items()}
    report["pass"] = not errors and all(
        x["pass"] is not False for c in report["comparisons"].values() for x in c.values()
    ) and len(report["comparisons"]) == len(expected)
    report["p0_p1_numerical_pass"] = bool(not historical_covered and canonical and common and report["pass"])
    report["release_gate_pass"] = bool(report["p0_p1_numerical_pass"] and report["benchmark_complete"])
    # This evaluator receives records; it cannot attest that their image,
    # source, input and attempt provenance came from the guarded readback.
    report["external_source_attestation_required"] = True
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results_jsonl", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cohort", choices=("real", "synthetic", "both"), default="both")
    parser.add_argument("--historical-covered", action="store_true", help="Historical diagnostic only; cannot release")
    parser.add_argument("--weight-registry", type=Path)
    parser.add_argument("--weight-registry-sha256")
    parser.add_argument("--admission-registry", type=Path)
    parser.add_argument("--admission-registry-sha256")
    parser.add_argument("--resources", type=Path, help="Ended process-tree RSS receipts")
    args = parser.parse_args(argv)
    with args.results_jsonl.open() as stream:
        records = [json.loads(line) for line in stream if line.strip()]
    from assembler_bench.resource_peak import load
    from benchmarks.weighted_alignment import WeightRegistry
    registry = WeightRegistry.optional(args.weight_registry, args.weight_registry_sha256)
    from .p1_admission import AdmissionRegistry
    admission = AdmissionRegistry.optional(args.admission_registry, args.admission_registry_sha256)
    result = summarize_gate(records, resources=load(args.resources), historical_covered=args.historical_covered, weight_registry=registry,
                            cohorts=("real", "synthetic") if args.cohort == "both" else (args.cohort,),
                            admission_registry=admission)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")
    print("EXPANDED_SEVEN_WAY_PASS" if result["pass"]
          else "EXPANDED_SEVEN_WAY_NOT_PASSED",
          json.dumps({"observed": result["observed"],
                      "errors": result["errors"][:15]}))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
