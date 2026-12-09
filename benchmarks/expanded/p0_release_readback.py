"""Strict, read-only numerical P0 replay of a new integrated candidate.

The historical P0 reader and its explicit retry proofs remain unchanged.
This prospective reader requires retained terminal seals and the canonical
physical input and rival identities. No output of this module adopts a
cohort, authorizes a launch, or authorizes a release tag.
"""
import argparse
import json
import re
from pathlib import Path

from benchmarks.retained_artifacts import _load_sealed_evidence, RetentionGateError
from benchmarks.weighted_alignment import WeightRegistry
from . import p0_physical_evidence as physical
from .p1_full464_controller import DEFAULT_TIMER, PINS, input_fingerprint, sha256
from .p1_bounded_pilot_runner import build_command, load_pinned_json
from .p1_synthetic_readback import DEFAULT_RESOURCES

SCHEMA = "ivanka.p0.sealed-release-readback.v1"
BASELINE = Path("/workspace/ivanka-intent021-readback-20261130T2016Z/physical-matrix.jsonl")
BASELINE_PIN = "fff5bb662083cbf484463bccccb82f95601716078a1928004ba8e36cb3891094"
WEIGHTS = Path("/workspace/ivanka-weighted-evidence-20261203/all.json")
WEIGHTS_PIN = "029482af417aafa9dc1c20bd718fb88417208715ce303e3fb595989d27ed13aa"
SPEC = Path("/workspace/p0-observed-fragments-physical198-20261130T2124Z/physical-spec.json")
SPEC_PIN = "8c352cd8ff6f3ce3a5dc0812e0b0c7950160b66267690698644b46a21c585cc5"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def canonical_inputs():
    spec, _ = load_pinned_json(SPEC, SPEC_PIN, label="physical input spec")
    require(not BASELINE.is_symlink() and sha256(BASELINE) == BASELINE_PIN,
            "physical rival matrix drift")
    rows = physical.read_rows(BASELINE)
    by_id = {r["id"]: r for r in rows}
    require(len(rows) == 198 and set(by_id) == physical.ROSTER
            and set(spec["cases"]) == {"physical-canary-" + k for k in by_id},
            "canonical physical roster differs")
    pairs = {}
    for alias, row in by_id.items():
        item = spec["cases"]["physical-canary-" + alias]
        hashes = {"reads/R1.fastq.gz": item["r1_sha256"],
                  "reads/R2.fastq.gz": item["r2_sha256"]}
        require(row["cohort"] == "real"
                and row["input_sha256"] == input_fingerprint(hashes),
                "physical matrix and input spec disagree")
        pairs[alias] = hashes
    require(len({input_fingerprint(x) for x in pairs.values()}) == 198,
            "physical input identities not unique")
    return by_id, pairs, WeightRegistry(WEIGHTS, WEIGHTS_PIN)


def verify_seal(batch, row, hashes, image, *, expected_threads=None):
    folder = batch / row["case_id"]
    require(folder == folder.resolve(), "physical terminal path is not canonical")
    result = row["result"]
    source = result.get("source_hashes", {})
    require(row["case_hashes"] == hashes
            and source.get("image_id") == image
            and all(source.get(k) == v for k, v in hashes.items()),
            "physical terminal source identity differs")
    require({"argv.json", "podman.log"} <= set(source), "missing physical command/log proof")
    for name in ("argv.json", "podman.log", "timing.json", "bad_cycles.csv"):
        if name in source:
            p = folder / name
            require(not p.is_symlink() and p.is_file() and sha256(p) == source[name],
                    "physical terminal command/log proof differs")
    argv = result["argv"]
    require(argv == physical.read_json(folder / "argv.json")
            and isinstance(argv, list) and all(isinstance(a, str) for a in argv),
            "physical terminal argv differs")
    cpus = [a for a in argv if a.startswith("--cpus=")]
    require(len(cpus) == 1 and re.fullmatch(r"--cpus=[1-9][0-9]*", cpus[0])
            and argv.count("--cidfile") == 1 and argv.index("--cidfile") + 1 < len(argv),
            "physical terminal argv identity invalid")
    threads = int(cpus[0].split("=")[1])
    require(expected_threads is None or (type(expected_threads) is int and expected_threads == threads),
            "physical terminal CPU setting differs from prepared resource contract")
    timer = Path(DEFAULT_TIMER)
    require(sha256(timer) == PINS["inside_container_timing.py"], "physical timer pin drift")
    require(argv == build_command(batch / "physical-inputs" / row["case_id"],
                                  folder, image, timer, result["container_name"],
                                  argv[argv.index("--cidfile") + 1],
                                  threads=threads),
            "physical terminal integrated invocation differs")
    try:
        receipt = _load_sealed_evidence(folder / "terminal_evidence.json", source)
    except RetentionGateError as exc:
        raise ValueError("physical terminal is not sealed") from exc
    require(receipt.get("candidate") == result and receipt.get("guard") == row["guard"],
            "physical terminal receipt differs")
    if result["status"] == "success":
        expected = {k: {"sha256": v} for k, v in result["output_sha256"].items()}
        require(receipt.get("metrics", {}).get("outputs") == expected,
                "physical sealed score output differs")
    else:
        require(receipt.get("failure") == {"error": result.get("error"),
                                          "exit_code": result.get("exit_code")},
                "physical sealed failure differs")
    return sha256(folder / "terminal_evidence.json")


def attach_frozen_rival_resources(rows):
    """Attach the canonical existing RAM receipts, never change candidate RAM."""
    from assembler_bench.resource_peak import snapshot
    from .gate_ram_evidence import attach_resources
    records, identity = snapshot(Path(DEFAULT_RESOURCES))
    attached = []
    for row in rows:
        rivals = {tool: arm for tool, arm in row["results"].items() if tool != "ivanka"}
        measured = attach_resources([{**row, "results": rivals}], records)[0]["results"]
        attached.append({**row, "results": {**measured, "ivanka": row["results"]["ivanka"]}})
    return attached, identity


def evaluate(batches, image, commit):
    require(re.fullmatch(r"[0-9a-f]{64}", image) is not None
            and re.fullmatch(r"[0-9a-f]{40}", commit) is not None,
            "invalid coherent candidate identity")
    original, pairs, registry = canonical_inputs()
    joined, seals = {}, {}
    for batch in map(Path, batches):
        require(batch == batch.resolve(), "physical batch path is not canonical")
        verified = list(physical.batch_rows(batch, image, commit))
        prepared = physical.read_json(batch / "prepared_manifest.json")
        require(prepared.get("truth_used_at_assembly_time") is False
                and set(prepared.get("design", {}).get("physical_cohort") or [])
                == {"physical-canary-" + k for k in original}
                and prepared.get("shared_px_boundary", {}).get("shared") is True,
                "physical prepared manifest does not bind canonical guarded design")
        parallel = prepared.get("parallel_contract")
        threads = 2 if parallel is None else parallel["profile"]["threads"]
        raw = physical.read_rows(batch / "results.jsonl")
        for (alias, fingerprint, arm), row in zip(verified, raw, strict=True):
            require(alias not in joined and fingerprint == original[alias]["input_sha256"],
                    "duplicate or different physical candidate input")
            seals[alias] = {"batch": str(batch), "receipt_sha256": verify_seal(batch, row, pairs[alias], image, expected_threads=threads)}
            old = original[alias]
            joined[alias] = {**old, "results": {**old["results"], "ivanka": arm}}
    rows, resource_identity = attach_frozen_rival_resources(list(joined.values()))
    report = physical.evaluate(rows, weight_registry=registry)
    gate = report.get("gate")
    if gate is not None:
        require(gate["psi_minimum_exponent"] == 1
                and gate["candidate_images_by_cohort"].get("real") == [image],
                "physical numerical report candidate/domain mismatch")
    return {"schema": SCHEMA, "candidate": {"source_commit": commit, "image": image},
            "physical_spec_sha256": SPEC_PIN, "baseline_sha256": BASELINE_PIN,
            "weight_registry_sha256": WEIGHTS_PIN, "resource_snapshot": resource_identity,
            "terminal_seals": seals,
            "p0_numerical_pass": report["p0_pass"], "numerical_result": report,
            "qualification_claim": False, "tag_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", type=Path, action="append", default=[])
    p.add_argument("--image", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    report = evaluate(args.batch, args.image, args.commit)
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return 0 if report["p0_numerical_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
