"""Adequately powered recurrence test for the dense-jackpot ON64 path effect.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel. The sealed v4 harness is reused unchanged; the fixed
rule is PREDECLARATION-v6.md (sha256 below).
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

PREDECLARATION_SHA256 = (
    "8a3bf06974f27186e9df78cbd747929981d492e771c11e60ef87a07c49a4019c")
PAIRS = 20000
MOLECULES = 520
FRESH_SEEDS = tuple(range(1116, 1212))
LOW_CAP_SEEDS = tuple(range(1116, 1132))
KNOWN_SEED = 1082
REG_MARGIN = -50
CAPS = (32, 64, 96)
V4_DIGESTS = {
    "hidden-truth/haplotypes.fasta":
        "3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e",
    "hidden-truth/molecule-labels.json":
        "6c0b4b5c982fbda8531ed7aaf875d298e8e5f0b3066aee6b5a6a3f2a8c146e8e",
    "reads/R1.fastq.gz":
        "7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
    "reads/R2.fastq.gz":
        "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8",
}
V4_SEALED = {
    "off": "d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367",
    "on64": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
}


def case_name(seed):
    """Mirror the generator's dense-pool UMI case naming."""
    return f"pcr_jackpot-jackpot-m{MOLECULES}-s{seed:03d}"


def ensure_case(data_root, seed):
    """Generate one dense jackpot case, or verify an existing one's digests."""
    case = Path(data_root) / case_name(seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "jackpot",
                    "seed": seed, "pairs": PAIRS,
                    "umi_molecule_count": MOLECULES}
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
            umi_molecules=MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def verify_known(case):
    """Fail closed unless the regenerated known case matches the v4 manifest."""
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    for relative, expected in V4_DIGESTS.items():
        if manifest["sha256"].get(relative) != expected:
            raise ValueError(f"v4 digest mismatch: {relative}")


def classify(k):
    """Binding primary outcome for the fresh-panel regression count."""
    if k >= 3:
        return "recurring-mechanism"
    if k <= 1:
        return "one-seed-artifact"
    return "inconclusive"


def cap_attribution(binding, deltas):
    """Secondary attribution from seeds whose ON64 differs from ON96."""
    if not binding:
        return "rule-level"
    if any(abs(deltas[seed]["on64"] - deltas[seed]["on96"]) >= 50
           for seed in binding):
        return "cap-64-specific-recurrence"
    return "cap-64-binding"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on32-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on96-bin", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on32": args.on32_bin,
                "on64": args.on64_bin, "on96": args.on96_bin}
    started = time.monotonic()

    # Phase A: generate every case. Truth stays sealed inside the case tree.
    seeds = FRESH_SEEDS + (KNOWN_SEED,)
    cases = {seed: ensure_case(args.data_root, seed) for seed in seeds}
    verify_known(cases[KNOWN_SEED])
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[(row["arm"], row["name"])] = record

    def run(arm, seed):
        name = case_name(seed)
        if (arm, name) in records:
            return
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], cases[seed], output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    # Phase B: fixed arms. ON32 is the declared low-cap control subset.
    jobs = [("off", seed) for seed in seeds]
    jobs += [("on64", seed) for seed in seeds]
    jobs += [("on32", seed) for seed in LOW_CAP_SEEDS]
    jobs += [("on32", KNOWN_SEED), ("on96", KNOWN_SEED)]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda job: run(*job), jobs))
    # Conditional ON96: only where ON64 changed the output (digest, not truth).
    conditional = [seed for seed in FRESH_SEEDS
                   if records[("on64", case_name(seed))]["sha256"]
                   != records[("off", case_name(seed))]["sha256"]]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda seed: run("on96", seed), conditional))

    # Phase C: seal every output before opening any truth.
    seal_outputs(out_dir, records)

    # Phase D: open truth post hoc and score.
    def scored(seed, arm):
        record = records[(arm, case_name(seed))]
        if record["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0}
        return score_output(cases[seed], out_dir / arm / f"{case_name(seed)}.fasta")

    rows = {}
    for seed in FRESH_SEEDS:
        row = {"seed": seed, "off": scored(seed, "off"),
               "on64": scored(seed, "on64")}
        row["d64"] = row["on64"]["score"] - row["off"]["score"]
        row["binding"] = (records[("on64", case_name(seed))]["sha256"]
                          != records[("off", case_name(seed))]["sha256"])
        if ("on96", case_name(seed)) in records:
            row["on96"] = scored(seed, "on96")
            row["d96"] = row["on96"]["score"] - row["off"]["score"]
            row["cap_binds"] = (records[("on96", case_name(seed))]["sha256"]
                                != records[("on64", case_name(seed))]["sha256"])
        if ("on32", case_name(seed)) in records:
            row["on32"] = scored(seed, "on32")
            row["d32"] = row["on32"]["score"] - row["off"]["score"]
        rows[seed] = row
    known = {"off": scored(KNOWN_SEED, "off"),
             "on32": scored(KNOWN_SEED, "on32"),
             "on64": scored(KNOWN_SEED, "on64"),
             "on96": scored(KNOWN_SEED, "on96")}
    known["d64"] = known["on64"]["score"] - known["off"]["score"]
    known["d96"] = known["on96"]["score"] - known["off"]["score"]
    known["d32"] = known["on32"]["score"] - known["off"]["score"]

    # Binding decisions.
    k = sum(row["d64"] <= REG_MARGIN for row in rows.values())
    binding = [seed for seed, row in rows.items() if row.get("cap_binds")]
    deltas = {seed: {"on64": row["on64"]["score"], "on96": row.get("on96", {}).get("score", row["on64"]["score"])}
              for seed, row in rows.items()}
    controls = {
        "C1": True,  # verify_known already raised on any mismatch
        "C2": (records[("off", case_name(KNOWN_SEED))]["sha256"]
               == V4_SEALED["off"]
               and records[("on64", case_name(KNOWN_SEED))]["sha256"]
               == V4_SEALED["on64"]
               and abs(known["d64"] + 1798.472021) < 1e-3
               and records[("on96", case_name(KNOWN_SEED))]["sha256"]
               == records[("on64", case_name(KNOWN_SEED))]["sha256"]),
        "C3": all(record["rc"] == 0 for record in records.values()),
    }
    outcome = classify(k) if all(controls.values()) else "control-failed"
    attribution = cap_attribution(binding, deltas)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-power-native.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "fresh_seeds": list(FRESH_SEEDS), "low_cap_seeds": list(LOW_CAP_SEEDS),
        "cap_sealed_binaries": {arm: fingerprint(path)
                               for arm, path in binaries.items()},
        "controls": controls,
        "known_seed": {"seed": KNOWN_SEED, **known},
        "rows": {str(seed): row for seed, row in rows.items()},
        "k": k, "conditional_on96_seeds": conditional,
        "cap_binding_seeds": binding, "outcome": outcome,
        "attribution": attribution,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"controls": controls, "known_d64": known["d64"],
                      "k": k, "outcome": outcome, "attribution": attribution,
                      "cap_binding_seeds": binding,
                      "conditional_on96_seeds": conditional}, sort_keys=True))


if __name__ == "__main__":
    main()
