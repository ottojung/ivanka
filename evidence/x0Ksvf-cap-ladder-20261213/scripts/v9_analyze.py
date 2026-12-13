"""Apply the binding v9 G1-G5 rule to the sealed, post hoc summary.

Reads out-v9/summary.json, runs.jsonl and SEAL.sha256 only; never runs the
assembler or changes hidden truth. Every predicate is the literal text of
PREDECLARATION-v9.md.
"""
import json
import math
from pathlib import Path

import v9_harness as h

OUT = h.OUT
DENSE_SEEDS = tuple(range(12000, 12008))
WIDTH_SEEDS = tuple(range(12008, 12016))
ARMS = ("off", "on16", "on32", "on64", "on96", "on128")
CAPS = {"on16": 16, "on32": 32, "on64": 64, "on96": 96, "on128": 128}


def case_name(pool, molecules, seed):
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed:03d}"


def independent_improved(deltas):
    n = len(deltas)
    return (sum(deltas) / n >= 50 and all(d >= 0 for d in deltas)
            and sum(d > 0 for d in deltas) >= math.ceil(0.875 * n))


def non_regressing(deltas):
    return sum(deltas) / len(deltas) >= -50 and all(d > -100 for d in deltas)


def seal_hashes():
    hashes = {}
    for line in (OUT / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        arm, panel, name = relative.split("/")
        hashes[(arm, panel, name.removesuffix(".fasta"))] = digest
    return hashes


def jaccard(a, b):
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def main():
    summary = json.loads((OUT / "summary.json").read_text())
    records = [json.loads(line) for line in
               (OUT / "runs.jsonl").read_text().splitlines() if line]
    seal = seal_hashes()
    lines, verdict = [], {}

    def emit(text):
        lines.append(text)
        print(text)

    emit("# v9 analysis (literal G1-G5 from PREDECLARATION-v9.md)")
    emit("")

    # G1 identity byte-exact and all arms rc 0.
    rc_ok = all(record["rc"] == 0 for record in records)
    identity = {}
    for seed in WIDTH_SEEDS[:2]:
        name = h.noumi_case_name(seed)
        off = seal.get(("off", "noumi", name))
        on64 = seal.get(("on64", "noumi", name))
        identity[seed] = off is not None and off == on64
    g1 = rc_ok and all(identity.values())
    verdict["G1"] = g1
    emit(f"G1 identity: arms rc0 {rc_ok} ({len(records)} records); "
         f"no-UMI byte identity {identity} -> {'PASS' if g1 else 'FAIL'}")

    # Dense deltas per cap.
    dense = {}
    for arm in ARMS[1:]:
        rows = []
        for seed in DENSE_SEEDS:
            key = f"dense40000/{case_name('jackpot', 520, seed)}"
            entry = summary[key]
            rows.append({"seed": seed, "delta": entry["arms"][arm]["delta"],
                         "score": entry["arms"][arm]["score"],
                         "pmax": entry["copy_scale"]["max"],
                         "sha": seal[(arm, "dense40000",
                                     case_name("jackpot", 520, seed))]})
        dense[arm] = rows
    dense64 = [row["delta"] for row in dense["on64"]]
    g2 = non_regressing(dense64)
    verdict["G2"] = g2
    emit("")
    emit(f"G2 dense cap-64 non-regression: mean {sum(dense64)/8:+.2f}, "
         f"min {min(dense64):+.2f} -> {'PASS' if g2 else 'FAIL'}")
    for row in dense["on64"]:
        emit(f"  seed {row['seed']}: D64 {row['delta']:+10.2f} "
             f"OFF->ON64 {row['score']:.2f} Pmax {row['pmax']}")

    mean16 = sum(row["delta"] for row in dense["on16"]) / 8
    all16_empty = all(
        (OUT / "on16" / "dense40000" /
         f"{case_name('jackpot', 520, seed)}.fasta").stat().st_size == 0
        for seed in DENSE_SEEDS)
    neg16 = sum(row["delta"] <= -100 for row in dense["on16"])
    sep16 = (all16_empty or mean16 <= -1000) or neg16 >= 7
    safe = {arm: non_regressing([row["delta"] for row in dense[arm]])
            for arm in ("on32", "on64", "on96", "on128")}
    g3 = sep16 and all(safe.values())
    verdict["G3"] = g3
    emit("")
    emit(f"G3 dense cap separation: cap16 mean {mean16:+.2f}, "
         f"empty {all16_empty}, <=-100 {neg16}/8 -> separated {sep16}; "
         f"safe caps {safe} -> {'PASS' if g3 else 'FAIL'}")
    for arm in ARMS[1:]:
        ds = [row["delta"] for row in dense[arm]]
        emit(f"  {arm:5s} mean {sum(ds)/8:+10.2f} min {min(ds):+10.2f} "
             f"max {max(ds):+10.2f}")

    # Width deltas.
    width = {}
    for arm in ARMS:
        width[arm] = [
            summary[f"width520/{case_name('independent', 520, seed)}"]
            ["arms"][arm] for seed in WIDTH_SEEDS]
    wd64 = [row["delta"] for row in width["on64"]]
    g4 = independent_improved(wd64)
    verdict["G4"] = g4
    emit("")
    emit(f"G4 width cap-64 independent-improved: mean "
         f"{sum(wd64)/8:+.2f}, min {min(wd64):+.2f}, positive "
         f"{sum(d > 0 for d in wd64)}/8 -> {'PASS' if g4 else 'FAIL'}")
    for seed, row in zip(WIDTH_SEEDS, width["on64"]):
        emit(f"  seed {seed}: D64 {row['delta']:+10.2f} "
             f"OFF recovery {row['truth31_union_recovery']:.4f}")

    flat = 0
    for seed in WIDTH_SEEDS:
        name = case_name("independent", 520, seed)
        hashes = {seal[(arm, "width520", name)] for arm in ARMS[1:]}
        flat += len(hashes) == 1
    g5 = flat >= 7
    verdict["G5"] = g5
    emit("")
    emit(f"G5 width cap flatness: {flat}/8 seeds have all ON caps "
         f"byte-identical -> {'PASS' if g5 else 'FAIL'}")

    # Diagnostics: cap-bound contradiction on dense.
    violations = []
    for arm in ARMS[1:]:
        cap = CAPS[arm]
        for row in dense[arm]:
            if row["pmax"] <= cap and row["sha"] != dense["on64"][DENSE_SEEDS.index(row["seed"])]["sha"]:
                violations.append((arm, row["seed"], row["pmax"]))
    emit("")
    emit(f"diagnostic dense cap-bound contradictions: {violations or 'none'}")

    # Diagnostics: dense ON64 content versus OFF.
    from benchmarks.expanded.pcr_jackpot_umi_molecule import canonical_kmers
    from benchmarks.expanded.score import read_fasta
    emit("diagnostic dense ON64 vs OFF canonical 31-mer Jaccard / "
         "truth31 recovery:")
    for seed in DENSE_SEEDS:
        name = case_name("jackpot", 520, seed)
        base = OUT / "off" / "dense40000" / f"{name}.fasta"
        on = OUT / "on64" / "dense40000" / f"{name}.fasta"
        ka = set().union(*(canonical_kmers(c) for c in read_fasta(base))) if base.stat().st_size else set()
        kb = set().union(*(canonical_kmers(c) for c in read_fasta(on))) if on.stat().st_size else set()
        entry = summary[f"dense40000/{name}"]
        emit(f"  seed {seed}: J {jaccard(ka, kb):.4f} "
             f"OFF recovery {entry['arms']['off']['truth31_union_recovery']:.4f} "
             f"ON64 recovery {entry['arms']['on64']['truth31_union_recovery']:.4f} "
             f"OFF contigs {entry['arms']['off']['contig_count']} "
             f"ON64 contigs {entry['arms']['on64']['contig_count']}")

    pmax = {panel: [summary[f"{panel}/{case_name(pool, 520, seed)}"]
                    ["copy_scale"]["max"]
                    for seed in seeds]
            for panel, pool, seeds in (("dense40000", "jackpot", DENSE_SEEDS),
                                       ("width520", "independent", WIDTH_SEEDS))}
    emit("")
    emit(f"Pmax dense40000: median {sorted(pmax['dense40000'])[4]} "
         f"max {max(pmax['dense40000'])}; width520 max {max(pmax['width520'])}")

    go = all(verdict.values())
    emit("")
    emit(f"VERDICT: {'GO' if go else 'NO-GO'} {json.dumps(verdict, sort_keys=True)}")
    (OUT / "analysis-v9.txt").write_text("\n".join(lines) + "\n")
    (OUT / "verdict.json").write_text(json.dumps(verdict, indent=1,
                                                sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
