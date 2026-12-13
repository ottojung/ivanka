"""Seed-1082 cap-64 mechanism discrimination (v5).

Executes exactly the predeclaration in
benchmarks/expanded/x0Ksvf-v5/PREDECLARATION-v5.md (sha256
8f8ad71fb97b899fb9967ac3d353ce47dbfb2616535325f541fc94e21fc2f48b):
regenerate the v4 seed-1082 dense case, derive reference-blind UMI
perturbations and harder width panels, run the sealed v4 binaries with
reads-only argv, seal every output before opening truth, then score the
canonical and rotation-normalized metrics and evaluate gates G1-G8.

This is benchmark analysis of a default-off experiment feature, not an
integrated MiCall panel. Truth is opened only in the scoring phase.
"""
import argparse
import gzip
import hashlib
import json
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

from benchmarks.expanded.pcr_jackpot_umi_cap import score_output
from benchmarks.expanded.pcr_jackpot_umi_cap_boundary import ensure_case
from benchmarks.expanded.pcr_jackpot_umi_molecule import run_arm, seal_outputs
from benchmarks.expanded.score import read_fasta, reference_truths
from benchmarks.expanded.synthetic import fingerprint
from benchmarks.raw_multitruth_alignment import score_panel

CAPS = (16, 32, 64, 96, 128)
PRIMARY = 64
EXACT_CASE = "pcr_jackpot-jackpot-m520-s1082"
PREDECLARATION_SHA256 = (
    "8f8ad71fb97b899fb9967ac3d353ce47dbfb2616535325f541fc94e21fc2f48b")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_fastq(path):
    records = []
    with gzip.open(path, "rt", encoding="ascii") as stream:
        while True:
            header = stream.readline()
            if not header:
                break
            seq, plus, qual = (stream.readline() for _ in range(3))
            if not (seq and plus and qual):
                raise ValueError(f"truncated FASTQ record in {path}")
            records.append((header.rstrip("\n"), seq.rstrip("\n"),
                            plus.rstrip("\n"), qual.rstrip("\n")))
    return records


def write_fastq(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="ascii") as stream:
        for header, seq, plus, qual in records:
            stream.write(f"{header}\n{seq}\n{plus}\n{qual}\n")


def umi_of(header):
    tokens = [token for token in header.split() if token.startswith("UB:Z:")]
    if len(tokens) != 1:
        raise ValueError(f"expected one UB:Z token: {header!r}")
    return tokens[0][len("UB:Z:"):]


def with_umi(header, umi):
    tokens = header.split()
    replaced = [f"UB:Z:{umi}" if token.startswith("UB:Z:") else token
                for token in tokens]
    return " ".join(replaced)


def manifest_sha(case):
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    return manifest


def derived_case(source, destination, r1_records, r2_records, transform):
    """Write a derived case with copied truth and an updated source manifest."""
    source = Path(source)
    destination = Path(destination)
    if (destination / "manifest.json").is_file():
        manifest = json.loads((destination / "manifest.json").read_text())
        if (manifest.get("transform") != transform
                or manifest.get("source_manifest_sha256")
                != fingerprint(source / "manifest.json")):
            raise ValueError(f"existing derived case differs: {destination}")
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            if fingerprint(destination / relative) != manifest["sha256"][relative]:
                raise ValueError(f"derived read digest mismatch: {destination}")
        return destination
    write_fastq(destination / "reads" / "R1.fastq.gz", r1_records)
    write_fastq(destination / "reads" / "R2.fastq.gz", r2_records)
    truth_dir = destination / "hidden-truth"
    truth_dir.mkdir(parents=True, exist_ok=True)
    for name in ("haplotypes.fasta", "molecule-labels.json"):
        src = source / "hidden-truth" / name
        (truth_dir / name).write_bytes(src.read_bytes())
    manifest = manifest_sha(source)
    manifest.update({
        "pairs": len(r1_records),
        "umi_molecule_count": len({umi_of(row[0]) for row in r1_records}),
        "transform": transform,
        "source": source.name,
        "source_manifest_sha256": fingerprint(source / "manifest.json"),
        "hidden_truth_file": "hidden-truth/haplotypes.fasta",
        "molecule_labels_file": "hidden-truth/molecule-labels.json",
        "sha256": {
            "reads/R1.fastq.gz": fingerprint(destination / "reads" / "R1.fastq.gz"),
            "reads/R2.fastq.gz": fingerprint(destination / "reads" / "R2.fastq.gz"),
        },
    })
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return destination


def relabel_case(source, destination, transform, transform_name,
                 keep=lambda index: True):
    """Apply transform(index, umi) -> new_umi (or None to drop) to both mates."""
    first = read_fastq(Path(source) / "reads" / "R1.fastq.gz")
    second = read_fastq(Path(source) / "reads" / "R2.fastq.gz")
    if len(first) != len(second):
        raise ValueError(f"mate length mismatch in {source}")
    out_first, out_second = [], []
    for index, (left, right) in enumerate(zip(first, second)):
        if not keep(index):
            continue
        umi = umi_of(left[0])
        if umi_of(right[0]) != umi:
            raise ValueError(f"mate UMI mismatch at pair {index}")
        new_umi = transform(index, umi)
        if new_umi is None:
            continue
        out_first.append((with_umi(left[0], new_umi), *left[1:]))
        out_second.append((with_umi(right[0], new_umi), *right[1:]))
    return derived_case(source, destination, out_first, out_second,
                        transform_name)


def encode_umi(index):
    chars = []
    for _ in range(12):
        chars.append("ACGT"[index % 4])
        index //= 4
    return "".join(chars)


def rotate_contig(contig, offset):
    return contig[offset:] + contig[:offset]


def rotation_score(case, fasta):
    """Predeclared R: per-contig best-origin score, then joint panel score."""
    contigs = read_fasta(fasta) if Path(fasta).is_file() else []
    if not contigs:
        return 0.0, []
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    panel = reference_truths(manifest, Path(case) / manifest["hidden_truth_file"])
    rotated = []
    origins = []
    for contig in contigs:
        n = len(contig)
        if n < 2:
            rotated.append(contig)
            origins.append(0)
            continue
        best = None
        for k in range(0, n, 10):
            value = score_panel(panel, [rotate_contig(contig, k)])["score"]
            if best is None or value > best[1]:
                best = (k, value)
        k0 = best[0]
        for step in range(-9, 10):
            k = (k0 + step) % n
            value = score_panel(panel, [rotate_contig(contig, k)])["score"]
            if value > best[1]:
                best = (k, value)
        origins.append(best[0])
        rotated.append(rotate_contig(contig, best[0]))
    return score_panel(panel, rotated)["score"], origins


def canonical_kmers(sequence, k=31):
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            reverse = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            words.add(min(word, reverse))
    return words


def content_jaccard(left, right):
    a = set().union(*(canonical_kmers(c) for c in left)) if left else set()
    b = set().union(*(canonical_kmers(c) for c in right)) if right else set()
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def molecule_support(case, fasta, window=500, step=250):
    """Distinct UMIs per window of the first contig, from reads alone."""
    contigs = read_fasta(fasta) if Path(fasta).is_file() else []
    if not contigs:
        return {"windows": [], "min": 0, "median": 0.0, "max": 0}
    contig = contigs[0]
    positions = {}
    for i in range(len(contig) - 30):
        positions.setdefault(contig[i:i + 31], set()).add(i)
    support = {}
    for mate in ("R1.fastq.gz", "R2.fastq.gz"):
        for header, seq, _, _ in read_fastq(Path(case) / "reads" / mate):
            umi = umi_of(header)
            hit = set()
            for i in range(len(seq) - 30):
                for at in positions.get(seq[i:i + 31], ()):
                    hit.add(at // window)
            for index in hit:
                support.setdefault(index, set()).add(umi)
    counts = [len(support.get(i, ()))
              for i in range(0, max(1, (len(contig) - window) // step + 1))]
    return {"windows": counts, "min": min(counts), "median": median(counts),
            "max": max(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-root", type=Path, required=True)
    parser.add_argument("--v4-evidence", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.bin_root / "ivanka-off"}
    for cap in CAPS:
        binaries[f"on{cap}"] = args.bin_root / f"ivanka-on{cap}"
    started = time.monotonic()

    # ---- Phase A: cases (generation and read-only derivation) -------------
    exact = ensure_case(args.data_root, "jackpot-dense", 1082)
    pos_dense = ensure_case(args.data_root, "independent-dense", 1082)
    neg_clonal = ensure_case(args.data_root, "clonal", 1082)
    neg_zero = ensure_case(args.data_root, "jackpot-dense", 1081)

    cases = {
        "EXACT": exact,
        "POS-DENSE": pos_dense,
        "NEG-CLONAL": neg_clonal,
        "NEG-ZERO": neg_zero,
    }

    counts = Counter(umi_of(row[0])
                     for row in read_fastq(exact / "reads" / "R1.fastq.gz"))
    top_umi = min(counts, key=lambda umi: (-counts[umi], umi))
    used = set(counts)
    spare = [candidate for candidate in
             ("ACGTACGTACGT", "TGCATGCATGCA", "AAAACCCCGGGG", "GGGGCCCCTTTT")
             if candidate not in used][:2]
    split_top = {top_umi: spare}

    cases["SPLIT"] = relabel_case(
        exact, args.data_root / "v5-split",
        lambda index, umi: encode_umi(index), "unique-umi-per-pair")
    cases["SPLIT-TOP"] = relabel_case(
        exact, args.data_root / "v5-split-top",
        lambda index, umi: split_top[umi][index % 2] if umi in split_top else umi,
        "top-molecule-two-umis")

    width_specs = {
        "POS-WIDTH-HARD": ("independent-width", (1096, 1097)),
        "NEG-WIDTH-HARD": ("jackpot-width", (1096, 1097)),
    }
    for label, (pool, seeds) in width_specs.items():
        for seed in seeds:
            source = ensure_case(args.data_root, pool, seed)
            destination = args.data_root / f"v5-{label.lower()}-s{seed}"
            keep = (lambda index: index % 4 != 3)
            cases[f"{label}-s{seed}"] = relabel_case(
                source, destination, lambda index, umi: umi,
                f"{label.lower()}-keep-3-of-4", keep=keep)

    manifests = {name: manifest_sha(case) for name, case in cases.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    # ---- Phase B: arms ----------------------------------------------------
    plan = []
    for cap in CAPS:
        plan.append((f"on{cap}", "EXACT"))
    plan.append(("off", "EXACT"))
    for name in ("SPLIT", "SPLIT-TOP", "POS-DENSE", "NEG-CLONAL", "NEG-ZERO"):
        plan.extend([("off", name), (f"on{PRIMARY}", name)])
    for label in width_specs:
        for seed in width_specs[label][1]:
            name = f"{label}-s{seed}"
            plan.extend([("off", name), (f"on{PRIMARY}", name)])

    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            output = out_dir / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if (output.is_file() and record.get("sha256")
                    and fingerprint(output) == record["sha256"]):
                records[(row["arm"], row["name"])] = record
    for arm, name in plan:
        if (arm, name) in records:
            continue
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], cases[name], output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    # ---- Phase C: seal before any truth is opened ------------------------
    seal_outputs(out_dir, records)
    arms_ok = all(r["rc"] == 0 and r.get("sha256") and r["bytes"] > 0
                  for r in records.values())

    # ---- Phase D: score post hoc ----------------------------------------
    scored = {}

    def scored_case(arm, name, rotate=False):
        key = (arm, name, rotate)
        if key not in scored:
            result = score_output(cases[name], out_dir / arm / f"{name}.fasta")
            if rotate:
                rotation, origins = rotation_score(
                    cases[name], out_dir / arm / f"{name}.fasta")
                result["rotation_score"] = rotation
                result["rotation_origins"] = origins
            scored[key] = result
        return scored[key]

    rows = {}
    for arm, name in plan:
        if arm == "off" or (arm == f"on{PRIMARY}"):
            result = scored_case(arm, name, rotate=(name == "EXACT"))
            rows.setdefault(name, {})[arm] = result
    for cap in CAPS:
        rows["EXACT"][f"on{cap}"] = scored_case(f"on{cap}", "EXACT", rotate=True)

    # ---- Gates -----------------------------------------------------------
    v4 = json.loads((args.v4_evidence / "out-v4" / "case-manifests.json").read_text())
    declared = v4[EXACT_CASE]["sha256"]
    regenerated = manifests["EXACT"]["sha256"]
    replay_case = all(regenerated[key] == declared[key] for key in declared)
    replay_outputs = {}
    for arm in ("off", "on64"):
        sealed = (args.v4_evidence / "out-v4" / arm / f"{EXACT_CASE}.fasta")
        replay_outputs[arm] = {
            "v4": fingerprint(sealed),
            "v5": records[(arm, "EXACT")]["sha256"],
            "equal": fingerprint(sealed) == records[(arm, "EXACT")]["sha256"],
        }
    g1 = replay_case and all(row["equal"] for row in replay_outputs.values())

    def canonical_delta(name, cap=PRIMARY):
        return rows[name][f"on{cap}"]["score"] - rows[name]["off"]["score"]

    g2 = (canonical_delta("NEG-CLONAL") <= -100
          and canonical_delta("NEG-ZERO") >= -50
          and canonical_delta("POS-DENSE") >= 50)
    g3 = arms_ok

    exact_rotation = {}
    for cap in CAPS:
        exact_rotation[cap] = (rows["EXACT"][f"on{cap}"]["rotation_score"]
                               - rows["EXACT"]["off"]["rotation_score"])
    exact_canonical = {cap: rows["EXACT"][f"on{cap}"]["score"]
                       - rows["EXACT"]["off"]["score"] for cap in CAPS}
    g4 = exact_rotation[PRIMARY] >= -50
    g5 = {"canonical": exact_canonical, "rotation": exact_rotation,
          "first_canonical_nonnegative": next(
              (cap for cap in CAPS if exact_canonical[cap] >= -50), None)}
    g6 = (canonical_delta("SPLIT") >= -50
          and canonical_delta("SPLIT-TOP") >= -50)
    support = molecule_support(cases["EXACT"], out_dir / "off" / "EXACT.fasta")
    g7 = support["median"] >= 4
    pos_width = [canonical_delta(f"POS-WIDTH-HARD-s{seed}") for seed in (1096, 1097)]
    neg_width = [canonical_delta(f"NEG-WIDTH-HARD-s{seed}") for seed in (1096, 1097)]
    g8 = (mean(pos_width) >= 50 and all(v >= 0 for v in pos_width)
          and all(v > 0 for v in pos_width) and mean(neg_width) >= -50)

    mechanism = ("representation" if g4 else
                 "amplification-copy-count" if g6 else
                 "independent-fragment-evidence")
    go = g1 and g3 and g2 and g8 and mechanism in (
        "representation", "amplification-copy-count")
    reasons = []
    if not g1:
        reasons.append("replay-identity-failed")
    if not g3:
        reasons.append("nonzero-arm-exit-or-empty-output")
    if not g2:
        reasons.append("control-replay-failed")
    if not g8:
        reasons.append("width-hard-panel-failed")
    if mechanism == "independent-fragment-evidence":
        reasons.append("independent-fragment-evidence-suppressed")

    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-v5.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "primary_cap": PRIMARY,
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "cases": {name: str(case) for name, case in cases.items()},
        "plan": [{"arm": arm, "case": name} for arm, name in plan],
        "identity": {"v4_case_digests": replay_case,
                     "v4_outputs": replay_outputs},
        "gates": {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5,
                  "G6": g6, "G7": g7, "G8": g8},
        "support": support,
        "mechanism": mechanism,
        "go": go,
        "no_go_reasons": reasons,
        "scores": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"go": go, "mechanism": mechanism,
                      "gates": summary["gates"], "reasons": reasons},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
