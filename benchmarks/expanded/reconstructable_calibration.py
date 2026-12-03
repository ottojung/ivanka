"""Versioned, immutable-parent calibration proposals, not qualified samples.

Keep original read pairs as a byte-identical decompressed prefix. Add independent
uniform-background reads from the same truth and same nominal mixture proportions.
A candidate only becomes admissible after a separately verified real covered
MiCall execution. Nominal depth alone never establishes reconstructability.
"""
import argparse
import gzip
import hashlib
import json
import math
import random
import shutil
from pathlib import Path

from .synthetic import (READ_LENGTH, ACTIVE_FAMILIES, choose_fragment, fingerprint,
                        rc, read_errors, _write_gzip)

VERSION = "ivanka.synthetic.calibration.v2"
PARENT = "90990f6109553347d37f7754cde63398a4dce57c388f90c2ce4b648530bfdfe4"
REGISTRY = "08e8a033962a8c5638a8bfae8aabf30ad7e9d4077edb83e0b40dc7aec2843c25"
ORIGIN = "micall_final_max_abundant_truths_balanced_v2"
MATES = ("reads/R1.fastq.gz", "reads/R2.fastq.gz")
DEPTHS = (180, 240, 320, 480)


def read_json(path):
    return json.loads(path.read_text())


def audit(parent, registry, registry_sha):
    from .p1_admission import AdmissionRegistry, METHOD
    from .p1_full464_controller import input_fingerprint
    if fingerprint(parent / "cohort.json") != PARENT:
        raise ValueError("unexpected parent cohort")
    admission = AdmissionRegistry(registry, registry_sha)
    if admission.cohort != PARENT:
        raise ValueError("admission cohort differs")
    cohort = read_json(parent / "cohort.json")
    rows = []
    for case in cohort["cases"]:
        name, hashes = case["id"], case["sha256"]
        folder = parent / name
        manifest = read_json(folder / "manifest.json")
        if manifest["sha256"] != hashes or any(fingerprint(folder / f) != h for f, h in hashes.items()):
            raise ValueError("parent case bytes differ: " + name)
        witnesses = admission.witness({"id":name, "input_sha256":input_fingerprint(hashes),
                                       "truth_validation":{"cohort_sha256":PARENT}})
        rows.append({"id":name,"family":manifest["family"],"seed":manifest["seed"],
                     "parent_sha256":hashes,"admission_witnesses":witnesses,
                     "status":"witnessed" if witnesses else "calibrate",
                     "background_depth_ladder":list(DEPTHS)})
    if len(rows) != 464 or len({r["id"] for r in rows}) != 464:
        raise ValueError("unexpected roster")
    return {"schema":VERSION,"parent_cohort_sha256":PARENT,
            "source_registry_sha256":registry_sha,"admission_method":METHOD,"rows":rows}


def fasta(path):
    return ["".join(x.splitlines()[1:]) for x in path.read_text().split(">") if x]


def addition_counts(genomes, fractions, target):
    # Target an additional uniform background at the stated depth for each
    # >=15% truth; retain the original proportions for the rarer truths.
    total = max(math.ceil(target * len(g) / (2 * READ_LENGTH * f))
                for g, f in zip(genomes, fractions, strict=True) if f >= .15)
    exact = [f * total for f in fractions]
    counts = [int(x) for x in exact]
    for j in sorted(range(len(counts)), key=lambda j: (-(exact[j]-counts[j]), j))[:total-sum(counts)]:
        counts[j] += 1
    return counts


def neutral_records(fragments, case):
    """Never expose truth index or within-haplotype order to an assembler."""
    rng = random.Random(int.from_bytes(hashlib.sha256(
        (VERSION + ":shuffle:" + case).encode()).digest(), "big"))
    rng.shuffle(fragments)
    first, second = [], []
    for i, (a, qa, b, qb) in enumerate(fragments):
        name = f"synthetic:calibration-v2:{case}:{i:08d}"
        first.append(f"@{name} 1:N:0:1\n{a}\n+\n{qa}\n")
        second.append(f"@{name} 2:N:0:1\n{b}\n+\n{qb}\n")
    return first, second


def generate(parent, dest, row, target):
    if target not in DEPTHS or row["status"] != "calibrate":
        raise ValueError("not a predeclared calibration proposal")
    src = parent / row["id"]
    dst = dest / (row["id"] + "-bg" + str(target))
    original = read_json(src / "manifest.json")
    if original["sha256"] != row["parent_sha256"] or any(
            fingerprint(src / p) != h for p, h in row["parent_sha256"].items()):
        raise ValueError("parent bytes mismatch")
    if original["family"] not in ACTIVE_FAMILIES:
        raise ValueError("unknown family")
    genomes = fasta(src / original["hidden_truth_file"])
    counts = addition_counts(genomes, original["nominal_fractions"], target)
    # Each level is reproducible and extends the underlying fragment streams.
    # The emitted neutral names and pair ordering are independently shuffled.
    dst.mkdir(parents=True, exist_ok=False)
    (dst / "reads").mkdir()
    (dst / "hidden-truth").mkdir()
    shutil.copyfile(src / original["hidden_truth_file"], dst / original["hidden_truth_file"])
    fragments = []
    coordinates = set()
    for j, (genome, n) in enumerate(zip(genomes, counts, strict=True)):
        seed = hashlib.sha256((VERSION + ":" + row["id"] + ":" + str(j)).encode()).digest()
        rng = random.Random(int.from_bytes(seed, "big"))
        for i in range(n):
            start, insert = choose_fragment(rng, genome, "clonal", reusable=[])
            coordinates.add((j, start, insert))
            a = genome[start:start+READ_LENGTH]
            b = rc(genome[start+insert-READ_LENGTH:start+insert])
            if rng.random() < .5:
                a, b = b, a
            a, qa = read_errors(a, "iid_errors", rng, mate=1, start=start)
            b, qb = read_errors(b, "iid_errors", rng, mate=2, start=start+insert-READ_LENGTH)
            fragments.append((a, qa, b, qb))
    first, second = neutral_records(fragments, row["id"])
    for mate, added in zip(MATES, (first, second), strict=True):
        # Write one gzip member; preserve original uncompressed records.
        with gzip.open(src / mate, "rt", encoding="ascii") as old:
            from itertools import chain
            _write_gzip(dst / mate, chain(old, added))
    manifest = dict(original)
    manifest.update({"pairs": original["pairs"] + sum(counts),
                     "sampled_haplotype_pairs": [a+b for a,b in zip(original["sampled_haplotype_pairs"],counts,strict=True)],
                     "unique_fragment_coordinates": None,
                     "nominal_coverage_x": round((original["pairs"]+sum(counts))*2*READ_LENGTH/len(genomes[0]),4),
                     "calibration": {"schema": VERSION, "parent_id": row["id"],
                                     "parent_sha256": row["parent_sha256"], "background_target_x": target,
                                     "background_pairs_per_truth": counts,
                                     "background_unique_coordinates": len(coordinates),
                                     "parent_unique_coordinates": original["unique_fragment_coordinates"],
                                     "status": "unwitnessed_candidate"}})
    manifest["sha256"] = {p: fingerprint(dst/p) for p in row["parent_sha256"]}
    (dst/"manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    return dst


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--registry", type=Path, required=True)
    p.add_argument("--registry-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pilot", action="store_true", help="one failing case per family, lowest seed")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    plan = audit(a.parent, a.registry, a.registry_sha256)
    (a.out/"plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True)+"\n")
    candidates = [r for r in plan["rows"] if r["status"] == "calibrate"]
    print("witnessed",464-len(candidates),"pending",len(candidates),flush=True)
    if a.pilot:
        by_family = {}
        for r in sorted(candidates, key=lambda r:r["seed"]):
            by_family.setdefault(r["family"], r)
        candidates = list(by_family.values())
    for r in candidates:
        print(generate(a.parent, a.out, r, DEPTHS[0]), flush=True)


if __name__ == "__main__":
    main()
