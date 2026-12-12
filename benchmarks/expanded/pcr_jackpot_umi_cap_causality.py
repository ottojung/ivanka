"""Cap causality on the recurring dense-jackpot ON64 path effect (v7).

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel. The sealed v4 harness is reused unchanged; the fixed
rule is PREDECLARATION-v7.md (sha256 below).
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
    "80f32cccc131d0bd4feba41e6a03e08d1a71f523004ba2a24bd2be49b0f59201")
PAIRS = 20000
MOLECULES = 520
EFFECT_SEEDS = (1082, 1163, 1169, 1191, 1206)
ZERO_SEED = 1072
FRESH_SEEDS = tuple(range(1212, 1228))
CAP_MARGIN = -50
MATERIAL_DELTA = 50
E_ARMS = ("off", "on32", "on64", "on64-repeat", "on96", "on1024")
Z_ARMS = ("off", "on64", "on1024")
F_ARMS = ("off", "on64")
V4_SEALED = {
    "off": "d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367",
    "on64": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
}
# Sealed dense-jackpot case digests: E from v6 case-manifests, 1072 from v4.
PRIOR_DIGESTS = {
    1082: {
        "hidden-truth/haplotypes.fasta":
            "3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e",
        "hidden-truth/molecule-labels.json":
            "6c0b4b5c982fbda8531ed7aaf875d298e8e5f0b3066aee6b5a6a3f2a8c146e8e",
        "reads/R1.fastq.gz":
            "7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
        "reads/R2.fastq.gz":
            "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8",
    },
    1163: {
        "hidden-truth/haplotypes.fasta":
            "7b4df9c8fda91b04158b1ed607a0e37a46e7d12d7b0b3b7863731e80430dc719",
        "hidden-truth/molecule-labels.json":
            "900d4eaba566a2a5d659299904a0ebe6eeb944e799d4dd296220146aefa28907",
        "reads/R1.fastq.gz":
            "51cf731c504bb70241d358f0b4965f9543a9152daf849436e9d7a24e6c3e6356",
        "reads/R2.fastq.gz":
            "db8640238678ab645305a1326a5e2c9865282d46a6bf1af4de9012f43e2ee992",
    },
    1169: {
        "hidden-truth/haplotypes.fasta":
            "1c970d20a5077c2d1d3426f27a2f5ff5d2c45b189a136f33849360ba9f44c6c9",
        "hidden-truth/molecule-labels.json":
            "5bf8b9182caaf717c4d8a85a6b96bd2e136e82144f96dc92261f89b22f5de628",
        "reads/R1.fastq.gz":
            "d01e8ea4191f1443dbea2920c0313a593a69fdcf47558a94a68ee68ddd9d3c3f",
        "reads/R2.fastq.gz":
            "14f816c630f4b8422ef5dd43a4a44b9029ae9d0be28d27fdc847aecdc2df47b3",
    },
    1191: {
        "hidden-truth/haplotypes.fasta":
            "2c66aa6ba239a8abe44cac5fb46e6dca133594b6f8dd6f88f915d1296a9cb3eb",
        "hidden-truth/molecule-labels.json":
            "85e3db4a0fc7149abb8c891ea6305e7e0cf6aeb5db9752e37d8481884072b56a",
        "reads/R1.fastq.gz":
            "f8c20e4691a016ad3b5e1a9c3f09ce079a808ea51767f8e72a6d899a36c93909",
        "reads/R2.fastq.gz":
            "a4eee3b085b914a1fedee0b4cb0b7b22ce4e9aad436c11739b1468cf611d88f0",
    },
    1206: {
        "hidden-truth/haplotypes.fasta":
            "805efd4540aa5d8f8dedc2bd116325496e041935eceb8d71f39a3eda3b7c5c4d",
        "hidden-truth/molecule-labels.json":
            "5db6967f91f85a159576d758377e0d4072040012d1bc619d18ff5b82604f328f",
        "reads/R1.fastq.gz":
            "e28e2857395f5a2247165825ac5a5ec22d94e8b2f662ce627f28a046350fa119",
        "reads/R2.fastq.gz":
            "88de0aa27fe015a733811851455a7002b067bdc4848822ec820e021e2c95d448",
    },
    1072: {
        "hidden-truth/haplotypes.fasta":
            "85e8330c924d53ce64d3a2869c28adf64164583ba8bf1abefc83e0b6f13e1465",
        "hidden-truth/molecule-labels.json":
            "0d9cf759bb4bbfafc14305b2884bc3435995169d8c32a6527114b5d945ea4d1d",
        "reads/R1.fastq.gz":
            "232e0e0e28676ad58615157d5ddbb623c521d33de615b06bdf367a75984bb26f",
        "reads/R2.fastq.gz":
            "1b43e6884250c60d345cf29d0081a1b077982eab4b4b0ec32e1c5a9d59ddc2d3",
    },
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


def verify_prior(case, seed):
    """Fail closed unless the regenerated case matches a sealed prior manifest."""
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    for relative, expected in PRIOR_DIGESTS[seed].items():
        if manifest["sha256"].get(relative) != expected:
            raise ValueError(f"prior digest mismatch for seed {seed}: {relative}")


def material_cap(on64_digest, on1024_digest, d64, d1024):
    """True when cap 1024 changes the output materially against cap 64."""
    return (on64_digest != on1024_digest
            and abs(d1024 - d64) >= MATERIAL_DELTA)


def cap_outcome(rows):
    """Binding cap-causality outcome over the effect-seed rows."""
    material = [seed for seed, row in rows.items()
                if material_cap(row["on64"]["digest"], row["on1024"]["digest"],
                                row["d64"], row["d1024"])]
    if material:
        return "cap-64-mechanism", material
    cap_free = [seed for seed, row in rows.items()
                if row["on64"]["digest"] == row["on1024"]["digest"]]
    if len(cap_free) == len(rows):
        return "cap-independent", []
    return "cap-effect-immaterial", []


def fresh_outcome(rows):
    """Descriptive fresh-panel recurrence label; not the binding discriminator."""
    k = sum(row["d64"] <= CAP_MARGIN for row in rows.values())
    return ("fresh-effect-observed" if k >= 1
            else "fresh-effect-not-observed"), k


def verify_seal(out_dir):
    """Check SEAL.sha256 against the files on disk after it was written."""
    for line in (Path(out_dir) / "SEAL.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = Path(out_dir) / name
        if not path.is_file() or fingerprint(path) != expected:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on32-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on96-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--on1024-bin", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin,
                "on32": args.on32_bin, "on64": args.on64_bin,
                "on64-repeat": args.on64_bin, "on96": args.on96_bin,
                "on128": args.on128_bin, "on1024": args.on1024_bin}
    started = time.monotonic()

    # Phase A: generate every case. Truth stays sealed inside the case tree.
    seeds = EFFECT_SEEDS + (ZERO_SEED,) + FRESH_SEEDS
    cases = {seed: ensure_case(args.data_root, seed) for seed in seeds}
    for seed in EFFECT_SEEDS + (ZERO_SEED,):
        verify_prior(cases[seed], seed)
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

    # Phase B: fixed arms.
    jobs = [("base", 1082)]
    jobs += [(arm, seed) for seed in EFFECT_SEEDS for arm in E_ARMS]
    jobs += [(arm, ZERO_SEED) for arm in Z_ARMS]
    jobs += [(arm, seed) for seed in FRESH_SEEDS for arm in F_ARMS]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda job: run(*job), jobs))
    # Conditional arms are keyed on output digests, never on truth.
    conditional_1024 = [seed for seed in FRESH_SEEDS
                        if records[("on64", case_name(seed))]["sha256"]
                        != records[("off", case_name(seed))]["sha256"]]
    conditional_128 = [seed for seed in EFFECT_SEEDS
                       if records[("on64", case_name(seed))]["sha256"]
                       != records[("on1024", case_name(seed))]["sha256"]]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda seed: run("on1024", seed), conditional_1024))
        list(pool.map(lambda seed: run("on128", seed), conditional_128))

    # Phase C: seal every output before opening any truth.
    seal_outputs(out_dir, records)

    # Phase D: open truth post hoc and score.
    def scored(seed, arm):
        record = records[(arm, case_name(seed))]
        if record["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0}
        return score_output(cases[seed], out_dir / arm / f"{case_name(seed)}.fasta")

    def cell(seed, arm):
        result = scored(seed, arm)
        return {**result, "digest": records[(arm, case_name(seed))]["sha256"]}

    e_rows = {}
    for seed in EFFECT_SEEDS:
        row = {arm.replace("-", "_"): cell(seed, arm) for arm in E_ARMS}
        row["d32"] = row["on32"]["score"] - row["off"]["score"]
        row["d64"] = row["on64"]["score"] - row["off"]["score"]
        row["d96"] = row["on96"]["score"] - row["off"]["score"]
        row["d1024"] = row["on1024"]["score"] - row["off"]["score"]
        if ("on128", case_name(seed)) in records:
            row["on128"] = cell(seed, "on128")
            row["d128"] = row["on128"]["score"] - row["off"]["score"]
        e_rows[seed] = row
    z_row = {arm: cell(ZERO_SEED, arm) for arm in Z_ARMS}
    f_rows = {}
    for seed in FRESH_SEEDS:
        row = {"off": cell(seed, "off"), "on64": cell(seed, "on64")}
        row["d64"] = row["on64"]["score"] - row["off"]["score"]
        if ("on1024", case_name(seed)) in records:
            row["on1024"] = cell(seed, "on1024")
            row["d1024"] = row["on1024"]["score"] - row["off"]["score"]
        f_rows[seed] = row

    # Binding decisions.
    controls = {
        "C1": True,  # verify_prior raised on any mismatch
        "C2": (e_rows[1082]["off"]["digest"] == V4_SEALED["off"]
               and e_rows[1082]["on64"]["digest"] == V4_SEALED["on64"]
               and abs(e_rows[1082]["d64"] + 1798.472021) < 1e-3
               and records[("base", case_name(1082))]["sha256"]
               == e_rows[1082]["off"]["digest"]),
        "C3": (all(record["rc"] == 0 and record["sha256"]
                   for record in records.values())
               and verify_seal(out_dir)),
        "C4": z_row["on64"]["digest"] == z_row["on1024"]["digest"],
        "C5": all(row["on64_repeat"]["digest"] == row["on64"]["digest"]
                  for row in e_rows.values()),
    }
    outcome, material_seeds = (cap_outcome(e_rows) if all(controls.values())
                               else ("control-failed", []))
    fresh_label, fresh_k = fresh_outcome(f_rows)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-causality-native.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "effect_seeds": list(EFFECT_SEEDS), "zero_seed": ZERO_SEED,
        "fresh_seeds": list(FRESH_SEEDS),
        "sealed_binaries": {arm: fingerprint(path)
                            for arm, path in binaries.items()},
        "controls": controls, "e_rows": {str(k): v for k, v in e_rows.items()},
        "z_row": z_row, "f_rows": {str(k): v for k, v in f_rows.items()},
        "material_cap_seeds": material_seeds,
        "conditional_on1024_seeds": conditional_1024,
        "conditional_on128_seeds": conditional_128,
        "outcome": outcome, "fresh_outcome": fresh_label, "fresh_k": fresh_k,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"controls": controls, "outcome": outcome,
                      "material_cap_seeds": material_seeds,
                      "fresh_outcome": fresh_label, "fresh_k": fresh_k,
                      "conditional_on1024_seeds": conditional_1024,
                      "conditional_on128_seeds": conditional_128},
                     sort_keys=True))


if __name__ == "__main__":
    main()
