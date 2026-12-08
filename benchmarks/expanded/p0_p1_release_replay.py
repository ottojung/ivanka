"""Source-only coherent numerical release replay for one exact candidate.

One SHA-pinned replay spec binds the signed candidate source, its verified
portable COPY postbuild receipt, the exact P0 batch manifests/ledgers and the
P1 selection/readback inputs. The replay independently re-verifies those
bindings, then invokes the canonical P0 and P1 numerical readers on the
original pinned inputs.

This module never builds, launches, adopts a cohort or authorizes a tag. A
numerical gate failure is preserved as a non-pass with its errors and P3
missingness; an identity, completeness or drift failure is refused.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from . import p0_release_readback as p0
from . import p1_bounded_pilot_runner as runner
from . import p1_selected_qualification as p1
from .p1_full464_controller import sha256

SPEC_SCHEMA = "ivanka.p0-p1-release-replay-spec.v1"
REPORT_SCHEMA = "ivanka.p0-p1-release-replay.v1"
ROOT = Path(__file__).resolve().parents[2]
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
PHYSICAL_CASES = 198
SYNTHETIC_CASES = 464
SPEC_KEYS = {"schema", "candidate", "p0", "p1"}
CANDIDATE_KEYS = {"source_commit", "image", "portable_postbuild_receipt"}
P0_KEYS = {"batches"}
BATCH_KEYS = {"path", "prepared_manifest_sha256", "results_sha256",
              "summary_sha256"}
P1_KEYS = {"selection", "inventory", "original_registry", "readback_spec",
           "plans"}
PIN_KEYS = {"path", "sha256"}
RESOURCE_KEYS = {"path", "receipt_count", "manifest_sha256"}
BATCH_FILES = (("prepared_manifest.json", "prepared_manifest_sha256"),
               ("results.jsonl", "results_sha256"),
               ("summary.json", "summary_sha256"))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest_json(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def exact_keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected),
            f"{label} schema differs")


def canonical_path(path, label, *, directory=False):
    """Reject relative, unresolved, symlinked or wrongly typed input paths."""
    target = Path(path)
    kind = target.is_dir() if directory else target.is_file()
    require(target.is_absolute() and target == target.resolve()
            and not target.is_symlink() and kind,
            f"{label} is not a canonical absolute path")
    return target


def pinned_file(item, label):
    exact_keys(item, PIN_KEYS, label)
    path = canonical_path(item["path"], label)
    require(str(path) == item["path"]
            and HEX64.fullmatch(str(item["sha256"])) is not None,
            f"{label} pin is malformed")
    verify_pin(path, item["sha256"], label)
    return path, item["sha256"]


def verify_pin(path, pin, label):
    path = canonical_path(path, label)
    require(sha256(path) == pin, f"{label} pin mismatch")


def load_spec(path, pin):
    require(HEX64.fullmatch(str(pin)) is not None, "replay spec SHA pin required")
    target = canonical_path(path, "replay spec")
    require(sha256(target) == pin, "replay spec pin mismatch")
    doc = json.loads(target.read_text())
    exact_keys(doc, SPEC_KEYS, "replay spec")
    require(doc["schema"] == SPEC_SCHEMA, "unknown replay spec schema")
    return doc, str(target), pin


def default_source_verifier(repository, commit):
    """Delegate signing policy to the existing verify-otto-commit tool."""
    result = subprocess.run(
        ["verify-otto-commit", "--repo", str(repository), commit],
        capture_output=True, text=True, timeout=120, check=False)
    return result.returncode == 0


def verify_source(repository, commit, verifier=None):
    require(HEX40.fullmatch(str(commit)) is not None,
            "candidate source commit is malformed")
    accepted = (verifier or default_source_verifier)(Path(repository), commit)
    require(accepted is True, "signed source identity not verified")


def checked_resource_identity(identity, label):
    """Require the exact identity emitted by resource_peak.snapshot()."""
    exact_keys(identity, RESOURCE_KEYS, label)
    path = Path(str(identity["path"]))
    require(path.is_absolute() and str(path) == identity["path"]
            and path == path.resolve()
            and HEX64.fullmatch(str(identity["manifest_sha256"])) is not None
            and type(identity["receipt_count"]) is int
            and identity["receipt_count"] >= 0,
            f"{label} is malformed")
    require(path == Path(p0.DEFAULT_RESOURCES),
            f"{label} is not the canonical resource directory")
    return identity


def observe_resources():
    """Independently snapshot the one frozen RAM directory both phases use."""
    from assembler_bench.resource_peak import snapshot
    canonical = Path(p0.DEFAULT_RESOURCES)
    require(canonical == Path(p1.readback.original.DEFAULT_RESOURCES)
            and canonical.is_absolute() and canonical == canonical.resolve(),
            "P0 and P1 do not share one canonical resource directory")
    records, identity = snapshot(canonical)
    return records, checked_resource_identity(identity, "canonical resource snapshot")


def verify_candidate(candidate, verifier=None):
    exact_keys(candidate, CANDIDATE_KEYS, "replay candidate")
    commit, image = candidate["source_commit"], candidate["image"]
    require(HEX40.fullmatch(str(commit)) is not None
            and HEX64.fullmatch(str(image)) is not None,
            "replay candidate identity is malformed")
    verify_source(ROOT, commit, verifier)
    receipt_path, receipt_pin = pinned_file(
        candidate["portable_postbuild_receipt"], "portable postbuild receipt")
    receipt = runner.verify_portable_postbuild_receipt(
        receipt_path, expected_sha=receipt_pin, source_commit=commit)
    require(receipt.get("receipt_sha256") == receipt_pin
            and receipt.get("source_commit") == commit
            and receipt.get("image") == image
            and receipt.get("image_identity_verified") is True
            and receipt.get("build_executed") is True,
            "portable postbuild receipt differs from replay candidate")
    return {
        "source_commit": commit,
        "image": image,
        "portable_postbuild_receipt": {"path": str(receipt_path),
                                       "sha256": receipt_pin},
        "copy_overlay_result": receipt["copy_overlay_result"],
    }


def batch_pins(doc):
    exact_keys(doc, P0_KEYS, "replay P0")
    batches = doc["batches"]
    require(isinstance(batches, list) and batches, "P0 replay batches required")
    paths, pins = [], {}
    for item in batches:
        exact_keys(item, BATCH_KEYS, "P0 replay batch")
        batch = canonical_path(item["path"], "P0 replay batch", directory=True)
        require(batch not in paths, "P0 replay batch path is duplicated")
        paths.append(batch)
        for name, key in BATCH_FILES:
            pins[batch / name] = item[key]
            verify_pin(batch / name, item[key], f"P0 batch {name}")
    return paths, pins


def p1_pins(doc):
    require(set(doc) == P1_KEYS, "replay P1 schema differs")
    named = {}
    for name in ("selection", "inventory", "original_registry", "readback_spec"):
        named[name] = pinned_file(doc[name], f"P1 {name}")
    require(isinstance(doc["plans"], list), "P1 replay plans must be a list")
    plans = [pinned_file(item, "P1 replacement plan") for item in doc["plans"]]
    pins = {}
    for path, pin in [*named.values(), *plans]:
        require(path not in pins, "P1 replay path is duplicated")
        pins[path] = pin
    plan_pins = [pin for _, pin in plans]
    require(len(plan_pins) == len(set(plan_pins)),
            "P1 replacement plan pin is duplicated")
    return named, plans, pins


def snapshot(pins):
    return {str(path): sha256(Path(path)) for path in pins}


def check_snapshot(pins, before, label):
    """Require canonical absolute paths, exact specified pins, and no drift."""
    for raw, pin in pins.items():
        path = str(raw)
        require(Path(path).is_absolute() and str(Path(path)) == path,
                f"{label} path is not canonical absolute")
        require(HEX64.fullmatch(str(pin)) is not None,
                f"{label} pin is malformed")
    require(before == {str(k): v for k, v in pins.items()},
            f"{label} differs from specified pins")
    require(snapshot(pins) == before, f"{label} drifted during replay")


def p0_result(report, commit, image, resources):
    require(report.get("schema") == p0.SCHEMA
            and report.get("candidate") == {"source_commit": commit,
                                            "image": image},
            "P0 replay candidate differs")
    require(report.get("tag_authorized") is False
            and report.get("qualification_claim") is False,
            "P0 reader claimed release authority")
    require(report.get("physical_spec_sha256") == p0.SPEC_PIN
            and report.get("baseline_sha256") == p0.BASELINE_PIN
            and report.get("weight_registry_sha256") == p0.WEIGHTS_PIN,
            "P0 replay input identity differs")
    require(checked_resource_identity(
        report.get("resource_snapshot"), "P0 resource snapshot") == resources,
        "P0 resource snapshot differs from independently observed canonical RAM")
    seals = report.get("terminal_seals") or {}
    require(len(seals) == PHYSICAL_CASES
            and set(seals) == {f"R{i:03d}" for i in range(1, PHYSICAL_CASES + 1)},
            "P0 replay does not have all 198 candidate attempts")
    numerical = report.get("numerical_result") or {}
    gate = numerical.get("gate") or {}
    require(gate.get("psi_minimum_exponent") == 1,
            "P0 gate does not use the canonical r>=1 domain")
    require(gate.get("candidate_images_by_cohort", {}).get("real") == [image],
            "P0 gate candidate image differs")
    declared, actual = report.get("p0_numerical_pass"), numerical.get("p0_pass")
    require(isinstance(declared, bool) and declared is actual,
            "P0 self-declared pass differs from its numerical result")
    gate_errors = gate.get("errors", [])
    sample_errors = numerical.get("sample_errors", [])
    require(isinstance(gate_errors, list) and isinstance(sample_errors, list),
            "P0 gate errors unavailable")
    completeness = (gate.get("completeness") or {}).get("real") or {}
    return {"report": report, "report_sha256": digest_json(report),
            "numerical_pass": actual,
            "errors": list(sample_errors) + list(gate_errors),
            "sample_errors": list(sample_errors),
            "gate_errors": list(gate_errors),
            "p3_missingness": {
                "deferred": completeness.get("deferred_to_p3"),
                "complete": completeness.get("complete"),
                "full_release_complete": gate.get("benchmark_complete"),
            }}


def p1_result(report, commit, image, resources):
    require(report.get("schema") == p1.SCHEMA
            and (report.get("candidate") or {}).get("source") == commit
            and (report.get("candidate") or {}).get("image") == image,
            "P1 replay candidate differs")
    require(report.get("tag_authorized") is False
            and report.get("qualification_claim") is False
            and report.get("cohort_adopted") is False,
            "P1 reader claimed release authority or adoption")
    require(checked_resource_identity(
        report.get("original_ram_evidence"),
        "P1 original RAM evidence") == resources,
        "P1 original RAM evidence differs from independently observed canonical RAM")
    counts = report.get("inventory_counts") or {}
    require(counts.get("total") == SYNTHETIC_CASES
            and counts.get("outstanding") == 0
            and counts.get("original", 0) + counts.get("replacement", 0)
            == SYNTHETIC_CASES,
            "P1 replay does not have all 464 candidate attempts")
    witnesses = report.get("witness_counts") or {}
    require(witnesses.get("original_registry_verified") == counts.get("original")
            and (witnesses.get("replacement_audit") or {}).get("verified")
            == counts.get("replacement")
            and (report.get("truth_binding") or {}).get(
                "all_parent_truth_unchanged") is True,
            "P1 admission witnesses are incomplete or changed")
    completeness = report.get("completeness") or {}
    require(completeness.get("all_464_candidate_attempts") is True
            and (report.get("selected_readback") or {}).get("pending_ivanka")
            == [],
            "P1 candidate attempts are incomplete")
    numerical = report.get("numerical_result") or {}
    require(numerical.get("psi_minimum_exponent") == 1,
            "P1 gate does not use the canonical r>=1 domain")
    require(numerical.get("candidate_arm_sha256") == [image],
            "P1 gate candidate image differs")
    declared, actual = report.get("p1_numerical_pass"), numerical.get("pass")
    require(isinstance(declared, bool) and declared is actual,
            "P1 self-declared pass differs from its numerical result")
    require(isinstance(numerical.get("errors"), list),
            "P1 gate errors unavailable")
    return {
        "report": report, "report_sha256": digest_json(report),
        "numerical_pass": actual, "errors": list(numerical.get("errors", [])),
        "original_ram_evidence": resources,
        "p3_missingness": {
            "deferred_count": completeness.get("p3_deferred_count"),
            "deferred_counts": completeness.get("p3_deferred_counts"),
            "deferred": completeness.get("p3_deferred"),
            "full_release_complete": completeness.get("full_release_complete"),
        },
    }


def evaluate(spec_path, spec_pin, *, source_verifier=None):
    """Replay one pinned spec; never accept a precomputed pass document."""
    spec, spec_path, spec_pin = load_spec(spec_path, spec_pin)
    candidate = verify_candidate(spec["candidate"], source_verifier)
    commit, image = candidate["source_commit"], candidate["image"]
    require(commit == runner.RELEASE_PORTABLE_SOURCE,
            "replay candidate is not the exact 1cf107da source")
    batches, p0_pins = batch_pins(spec["p0"])
    named, plans, p1_pin_map = p1_pins(spec["p1"])
    readback = json.loads(named["readback_spec"][0].read_text())
    require(readback.get("schema") == p1.readback.SCHEMA
            and readback.get("qualification_claim") is False
            and readback.get("candidate_source") == commit
            and readback.get("candidate_image") == image,
            "P1 readback spec does not select the replay candidate")
    require(readback.get("inventory_path") == str(named["inventory"][0])
            and readback.get("inventory_sha256") == named["inventory"][1],
            "P1 readback spec does not use the pinned inventory")
    p0_before = snapshot(p0_pins)
    p1_before = snapshot(p1_pin_map)
    receipt_pins = {candidate["portable_postbuild_receipt"]["path"]:
                    candidate["portable_postbuild_receipt"]["sha256"]}
    receipt_before = snapshot(receipt_pins)
    resource_records, resource_evidence = observe_resources()
    p0_report = p0.evaluate(batches, image, commit)
    p1_report = p1.evaluate(
        named["selection"][0], named["selection"][1],
        named["inventory"][0], named["inventory"][1],
        named["original_registry"][0],
        named["readback_spec"][0], named["readback_spec"][1],
        {pin: path for path, pin in plans})
    late_records, late_evidence = observe_resources()
    require(late_evidence == resource_evidence
            and late_records == resource_records,
            "canonical resource snapshot drifted during replay")
    check_snapshot(p0_pins, p0_before, "P0 replay input")
    check_snapshot(p1_pin_map, p1_before, "P1 replay input")
    check_snapshot(receipt_pins, receipt_before,
                   "portable postbuild receipt")
    p0_out = p0_result(p0_report, commit, image, resource_evidence)
    p1_out = p1_result(p1_report, commit, image, resource_evidence)
    return {
        "schema": REPORT_SCHEMA,
        "candidate": {"source_commit": commit, "image": image},
        "source_identity": {"verifier": "verify-otto-commit", "verified": True},
        "replay_spec": {"path": spec_path, "sha256": spec_pin},
        "portable_postbuild_receipt": candidate["portable_postbuild_receipt"],
        "copy_overlay_result": candidate["copy_overlay_result"],
        "p0": {
            "batch_pins": [
                {"path": item["path"], **{key: item[key] for _, key in BATCH_FILES}}
                for item in spec["p0"]["batches"]],
            **p0_out,
        },
        "p1": {
            "pins": {name: {"path": str(path), "sha256": pin}
                     for name, (path, pin) in named.items()},
            "plans": [{"path": str(path), "sha256": pin} for path, pin in plans],
            **p1_out,
        },
        "replay_pass": bool(p0_out["numerical_pass"] and p1_out["numerical_pass"]),
        "qualification_claim": False,
        "tag_authorized": False,
        "launch_authority": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--spec-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    report = evaluate(args.spec, args.spec_sha256)
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    sidecar = args.out.with_name(args.out.name + ".sha256")
    with sidecar.open("x") as stream:
        stream.write(sha256(args.out) + "\n")
    print(json.dumps({"replay_pass": report["replay_pass"],
                      "p0_pass": report["p0"]["numerical_pass"],
                      "p1_pass": report["p1"]["numerical_pass"],
                      "tag_authorized": False}, sort_keys=True))
    return 0 if report["replay_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
