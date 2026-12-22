"""Binding v28 endpoint-multiplicity experiment.

Implements the cases, readback gates, aggregation and decision rule of
PREDECLARATION-endpoint-multiplicity-v28-20261222.md
(sha256 52112b61...). The sealed v27 verdict is read-only input; no
assembler runs. Each regenerated case is deleted after its analysis.
"""
import argparse
import gzip
import json
import shutil
from collections import Counter
from pathlib import Path

from .mixture_discriminate_v26 import category_v26, overlap, support_breakdown
from .molecule_discriminate_v22 import OVERLAP, classify, molecule_span
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent
CASES = WORK / "cases-v28"
SEALED = (ROOT / "benchmarks" / "expanded"
          / "x0Ksvf-boundary-semantics-v27-20261222")
EVIDENCE = (ROOT / "benchmarks" / "expanded"
            / "x0Ksvf-endpoint-multiplicity-v28-20261222")
VERDICT = EVIDENCE / "verdict-v28.json"
REPORT = EVIDENCE / "REPORT.md"

MIXTURE_SEEDS = (26007, 26008, 26009, 26010, 26012,
                 26013, 26014, 26015, 26016, 26018)
REGIONS = {
    **{seed: (0, 1500) for seed in (26007, 26008, 26009, 26010, 26012)},
    **{seed: (4000, 5500) for seed in (26013, 26014, 26015, 26016, 26018)},
}
CONTROLS = (("clonal", 26019), ("independent", 26020))
MIXTURE_PAIRS = 12441
CONTROL_PAIRS = 40000
MOLECULES = 520
K_PRIMARY = 20
K_DESCRIPTIVE = (12, 16, 25)
D_HI = 10
DUP_FLOOR = 5
LADDER_MOLECULES = 39

PINNED = {
    "verdict-v27.json":
        "9c6080fe31ed2db432d0d7ad4a36808ee8bd1f1c56b3d9dea80a06bb43006219",
    "cases-manifests.json":
        "c72b6e081ff3b2ff16847ddf285bbb7b597dd9e305e4fc03125d18524048b91e",
    "SHA256SUMS":
        "9869d727e751af6ec0d0380190871ddf312ff0b8e6dfbfebe763396e76a45e69",
    "SEAL.sha256":
        "a7d1b496b36565e716d6183de116eaf7a6e9cf0049d16708cbeed7091fb7583d",
}
RUNNER_HISTORY = (
    "The first runner execution stopped INVALID on a runner-side metadata "
    "check that compared the requested pairs to the generated pairs; the "
    "independent pool caps its library at its 520 molecules, so that check "
    "(not part of the predeclared V1 digest gate) was false. Every "
    "predeclared digest and row-replay comparison matched in that execution. "
    "The binding rerun keeps the predeclared gates and thresholds unchanged.")
REPLAY_FIELDS = (
    "molecules", "total_reads", "max_molecule_reads", "max_molecule_share",
    "greedy_tiling", "tiling_reaches", "min_molecule_depth",
    "ladder_support", "independent_support", "ladder_reads",
    "independent_reads", "copies_support", "pair_abundance", "abundance",
)


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_sealed():
    return (json.loads((SEALED / "verdict-v27.json").read_text()),
            json.loads((SEALED / "cases-manifests.json").read_text()))


def verify_sealed_inputs():
    """V0: the sealed v27 evidence verifies and matches the pinned digests."""
    problems = []
    for name, expected in PINNED.items():
        got = sha256(SEALED / name)
        if got != expected:
            problems.append(f"{name}: {got} != {expected}")
    seal = [line.split() for line in
            (SEALED / "SEAL.sha256").read_text().splitlines() if line.strip()]
    for expected, name in seal:
        path = SEALED / "out" / name
        if not path.is_file() or sha256(path) != expected:
            problems.append(f"SEAL mismatch: {name}")
    if len(seal) != 30:
        problems.append(f"SEAL entries {len(seal)} != 30")
    for line in (SEALED / "SHA256SUMS").read_text().splitlines():
        if not line.strip():
            continue
        expected, name = line.split(maxsplit=1)
        path = SEALED / name.lstrip("*").removeprefix("./")
        if not path.is_file() or sha256(path) != expected:
            problems.append(f"SHA256SUMS mismatch: {name}")
    return problems


def generate(root, pool, seed, pairs, ladder_region=None):
    target = root / case_name(pool, seed)
    if target.exists():
        raise FileExistsError(f"refusing to reuse {target}")
    return generate_case(root, "pcr_jackpot", seed, pairs,
                         umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                         umi_molecules=MOLECULES,
                         umi_ladder_region=ladder_region)


def read_pair_keys(case, lengths):
    """Return per-length endpoint keys and the pair count, with V5 pairing."""
    path1 = case / "reads" / "R1.fastq.gz"
    path2 = case / "reads" / "R2.fastq.gz"
    keys = {length: [] for length in lengths}
    with gzip.open(path1, "rt") as first, gzip.open(path2, "rt") as second:
        while True:
            header1 = first.readline()
            header2 = second.readline()
            if not header1 or not header2:
                break
            r1 = first.readline().strip()
            first.readline()
            first.readline()
            r2 = second.readline().strip()
            second.readline()
            second.readline()
            name1, name2 = header1.split()[0], header2.split()[0]
            if name1 != name2:
                raise ValueError(f"unpaired reads {name1} {name2}")
            for length in lengths:
                left, right = r1[:length], r2[:length]
                keys[length].append((min(left, right), max(left, right)))
    sizes = {len(keys[length]) for length in lengths}
    if len(sizes) != 1:
        raise ValueError("inconsistent read counts")
    return keys, sizes.pop()


def endpoint_stats(keys, supporting, length):
    counts = Counter(keys[length][index] for index in supporting)
    multiplicities = [counts[keys[length][index]] for index in supporting]
    return {
        "pairs": len(supporting),
        "distinct_keys": len(counts),
        "max_multiplicity": max(multiplicities, default=0),
        "dup5_fraction": (sum(1 for value in multiplicities
                              if value >= DUP_FLOOR) / len(supporting)
                          if supporting else 0.0),
        "top_key_share": (max(multiplicities, default=0) / len(supporting)
                          if supporting else 0.0),
    }


def close(left, right):
    if isinstance(left, str) or isinstance(right, str):
        return left == right
    if isinstance(left, bool) or isinstance(right, bool):
        return left == right
    if isinstance(left, int) and isinstance(right, int):
        return left == right
    return abs(left - right) <= 1e-12


def replay_row(case, row):
    """V2: reproduce one sealed v27 row with the unchanged classifier."""
    span = [row["start"], row["end"]]
    measured = classify(case, span)
    breakdown = support_breakdown(case, span)
    replayed = {**measured, **breakdown}
    replayed["category"] = category_v26(
        replayed["molecules"], replayed["max_molecule_share"],
        replayed["greedy_tiling"], replayed["tiling_reaches"],
        replayed["min_molecule_depth"], replayed["ladder_support"])
    problems = [field for field in (*REPLAY_FIELDS, "category")
                if not close(replayed[field], row[field])]
    return replayed, problems


def process_case(root, pool, seed, pairs, sealed, rows, ladder_region=None):
    """Generate one case, verify it, replay its rows, measure, then delete."""
    target = root / case_name(pool, seed)
    if target.exists():
        raise FileExistsError(f"refusing to reuse {target}")
    lengths = (K_PRIMARY, *K_DESCRIPTIVE) if rows else (K_PRIMARY,)
    created = False
    try:
        manifest = generate(root, pool, seed, pairs, ladder_region)
        created = True
        entry = sealed[target.name]
        checks = {"seed": manifest["seed"] == entry["seed"],
                  "pairs": manifest["pairs"] == entry["pairs"],
                  "pool": manifest.get("umi_pool") == entry["umi_pool"]}
        digests = {name: manifest["sha256"].get(name) == entry["sha256"][name]
                   for name in entry["sha256"]}
        labels = json.loads(
            (target / "hidden-truth" / "molecule-labels.json").read_text())
        tokens = [molecule["umi"] for molecule in labels["molecules"]]
        collisions = len(tokens) - len(set(tokens))
        checks["umi_collisions"] = (
            collisions == entry["umi_collisions"] == 0)
        if ladder_region is not None:
            inside = all(
                ladder_region[0] <= molecule["fragment_start"]
                and molecule["fragment_start"] + molecule["fragment_insert"]
                <= ladder_region[1]
                for molecule in labels["molecules"][:LADDER_MOLECULES])
            checks["ladder_containment"] = (
                inside and manifest.get("umi_ladder_region") == list(ladder_region))
        else:
            checks["ladder_containment"] = (
                manifest.get("umi_ladder_region") is None)
        keys, count = read_pair_keys(target, lengths)
        checks["read_pairs"] = count == len(labels["pairs"])
        replayed = {}
        for index, row in enumerate(rows):
            replayed[index] = replay_row(target, row)
        results = []
        for index, row in enumerate(rows):
            span = [row["start"], row["end"]]
            supporting = [pair["pair"] for pair in labels["pairs"]
                          if overlap(pair, span) >= OVERLAP]
            stats = {length: endpoint_stats(keys, supporting, length)
                     for length in (K_PRIMARY, *K_DESCRIPTIVE)}
            results.append({
                "seed": seed, "kind": row["kind"], "span": span,
                "sealed_category": row["category"],
                "replayed_category": replayed[index][0]["category"],
                "replay_problems": replayed[index][1],
                "supporting_pairs": len(supporting),
                "stats": {str(length): value
                          for length, value in stats.items()},
                "endpoint_amplified":
                    stats[K_PRIMARY]["max_multiplicity"] >= D_HI,
            })
        span = molecule_span(target)
        supporting = [pair["pair"] for pair in labels["pairs"]
                      if overlap(pair, span) >= OVERLAP]
        control = {str(length): endpoint_stats(keys, supporting, length)
                   for length in lengths}
        return {"case": target.name, "checks": checks, "digests": digests,
                "rows": results, "control_span": span,
                "control_stats": control}, target
    finally:
        if created and target.exists():
            shutil.rmtree(target)


def decide(validity, f_rows, z_rows):
    if not all(validity.values()):
        return "INVALID", {}
    fE = (sum(1 for row in f_rows if row["endpoint_amplified"]) / len(f_rows)
          if f_rows else 0.0)
    zE = (sum(1 for row in z_rows if row["endpoint_amplified"]) / len(z_rows)
          if z_rows else 0.0)
    scores = {"fE": fE, "zE": zE, "sepE": zE - fE}
    if zE == 1.0 and fE == 0.0:
        return "ENDPOINT-SEPARATES", scores
    if zE - fE >= 0.5:
        return "ENDPOINT-PARTIAL", scores
    if zE - fE <= 0.0:
        return "ENDPOINT-NOT-SEPARATES", scores
    return "ENDPOINT-MIXED", scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("all",), default="all")
    parser.parse_args()
    problems = verify_sealed_inputs()
    if problems:
        print(json.dumps({"verdict": "INVALID", "V0": problems}))
        return 1
    verdict_v27, sealed = load_sealed()
    f_rows = [row for row in verdict_v27["spans"]
              if row["kind"] == "FREE" and row["category"] == "INDEPENDENT"]
    z_rows = verdict_v27["zone_probes"]
    by_seed = {}
    for row in f_rows:
        by_seed.setdefault(row["seed"], []).append({**row, "kind": "F"})
    for row in z_rows:
        by_seed.setdefault(row["seed"], []).append({**row, "kind": "Z"})
    CASES.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    cases = []
    for seed in MIXTURE_SEEDS:
        result, _ = process_case(CASES, "mixture", seed, MIXTURE_PAIRS,
                                 sealed, by_seed[seed], REGIONS[seed])
        cases.append(result)
        print(json.dumps({"case": result["case"],
                          "checks": result["checks"]}), flush=True)
    for pool, seed in CONTROLS:
        result, _ = process_case(CASES, pool, seed, CONTROL_PAIRS,
                                 sealed, [], None)
        cases.append(result)
        print(json.dumps({"case": result["case"],
                          "checks": result["checks"]}), flush=True)
    rows = [row for case in cases for row in case["rows"]]
    f_results = [row for row in rows if row["kind"] == "F"]
    z_results = [row for row in rows if row["kind"] == "Z"]
    control_results = {case["case"].rsplit("-s", 1)[0]: case
                       for case in cases if not case["rows"]}
    validity = {
        "V0_sealed_inputs": True,
        "V1_case_identity": all(all(case["digests"].values())
                                for case in cases),
        "V2_row_replay": all(not row["replay_problems"] for row in rows),
        "V3_umi_identity": all(case["checks"]["umi_collisions"]
                              for case in cases),
        "V4_stratum_structure": all(
            case["checks"]["ladder_containment"] for case in cases),
        "V5_read_pairing": all(case["checks"]["read_pairs"]
                              for case in cases),
        "V6_controls": (
            control_results["pcr_jackpot-clonal-m520"][
                "control_stats"][str(K_PRIMARY)]["max_multiplicity"] >= D_HI
            and control_results["pcr_jackpot-independent-m520"][
                "control_stats"][str(K_PRIMARY)]["max_multiplicity"] < D_HI),
    }
    decision, scores = decide(validity, f_results, z_results)
    repair = [row for row in z_results
              if row["sealed_category"] == "INDEPENDENT"]
    result = {
        "predeclaration_sha256":
            "52112b613c30e21c41da2e0aa604fa9889e35badeac6d6965a20e66a38788602",
        "sealed": {"verdict-v27.json": PINNED["verdict-v27.json"],
                   "cases-manifests.json": PINNED["cases-manifests.json"]},
        "validity": validity,
        "K_F": len(f_results), "K_Z": len(z_results),
        "scores": scores,
        "decision": decision,
        "repair_subset": {
            "rows": len(repair),
            "endpoint_amplified": sum(1 for row in repair
                                      if row["endpoint_amplified"]),
        },
        "runner_history": RUNNER_HISTORY,
        "rows": rows,
        "controls": {name: {"span": case["control_span"],
                            "stats": case["control_stats"]}
                     for name, case in control_results.items()},
        "cases": [{"case": case["case"], "checks": case["checks"],
                   "digests": case["digests"]} for case in cases],
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    VERDICT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_report(result)
    print(json.dumps({"decision": decision, "scores": scores,
                      "repair": result["repair_subset"],
                      "validity": validity}, sort_keys=True))
    return 0 if decision != "INVALID" else 1


def write_report(result):
    rows = result["rows"]
    f_rows = [row for row in rows if row["kind"] == "F"]
    z_rows = [row for row in rows if row["kind"] == "Z"]

    def table(subset):
        lines = ["| seed | span | sealed category | pairs | D20 | dup5 | D12 | D25 |",
                 "|---|---|---|---|---|---|---|---|"]
        for row in subset:
            stats = row["stats"]
            lines.append(
                f"| {row['seed']} | {row['span'][0]}-{row['span'][1]} | "
                f"{row['sealed_category']} | {row['supporting_pairs']} | "
                f"{stats['20']['max_multiplicity']} | "
                f"{stats['20']['dup5_fraction']:.4f} | "
                f"{stats['12']['max_multiplicity']} | "
                f"{stats['25']['max_multiplicity']} |")
        return "\n".join(lines)

    controls = "\n".join(
        f"- `{name}` span {value['span']}: D20 "
        f"{value['stats']['20']['max_multiplicity']}, dup5 "
        f"{value['stats']['20']['dup5_fraction']:.4f}"
        for name, value in sorted(result["controls"].items()))
    text = f"""# v28: UMI-free pair-identity multiplicity on the sealed v27 probes

Binding predeclaration
`benchmarks/expanded/PREDECLARATION-endpoint-multiplicity-v28-20261222.md`
sha256 `{result['predeclaration_sha256']}`. This report summarizes; the
hashed file governs.

## Recovery-first

No assembler arm ran. The sealed v27 verdict
(`{result['sealed']['verdict-v27.json']}`) and manifests
(`{result['sealed']['cases-manifests.json']}`) are read-only inputs; the 12
declared cases were regenerated one at a time and accepted only on exact
read/truth digest equality with those manifests (V1), then deleted.

Runner history: {result['runner_history']}

## Validity

{json.dumps(result['validity'], indent=2, sort_keys=True)}

## Results

F probes (K_F = {result['K_F']}):

{table(f_rows)}

Z probes (K_Z = {result['K_Z']}):

{table(z_rows)}

Scores: {json.dumps(result['scores'], sort_keys=True)}

Repair subset (v27-`INDEPENDENT` Z rows): {result['repair_subset']['endpoint_amplified']}/{result['repair_subset']['rows']} endpoint-AMPLIFIED.

Controls:

{controls}

## Binding verdict

**`{result['decision']}`**

No Rust, gate, cap, threshold, boundary, default, MiCall, main or
maxloop/next change was made. The feature stays default-off.
"""
    REPORT.write_text(text)


if __name__ == "__main__":
    raise SystemExit(main())
