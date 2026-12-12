"""Seed-1082 mechanism isolation for the strand copy-multiplicity rule.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring and stderr-only copy-trace classification. The
assembler never receives a truth, label, seed, audit or cap argument: cap and
trace variants are separate default-off builds of the same source. This is
benchmark analysis of an experiment feature, not an integrated MiCall panel.
"""
import argparse
import json
import re
import time
from pathlib import Path

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_cap_boundary import case_name, ensure_case
from .pcr_jackpot_umi_molecule import canonical_kmers, run_arm, seal_outputs
from .synthetic import fingerprint

CAPS = (16, 32, 64, 96, 128)
TRACE_CAP = 64
KNOWN_SEEDS = (1082, 1072)
FRESH_SEEDS = tuple(range(1104, 1112))
SOLID = 15
PREDECLARATION_SHA256 = (
    "da752c909ac166f6369475f4f831e1f7bb72e5468d1e01f6552d0190dc6d8656")
# The v4 sealed manifests for the two known seeds; regeneration must be exact.
V4_DIGESTS = {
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
TRACE_LINE = re.compile(
    r"COPYTRACE (seed|ext) (.*) entries=(\d+) molecules=(\d+) "
    r"coordinates=(\d+) maxcopies=(\d+) groups=(.*)")


def manifest_digests(case):
    """Read digests from one generated case manifest."""
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    return manifest["sha256"]


def verify_known(case, seed):
    """Fail closed unless a regenerated known case matches the v4 manifest."""
    digests = manifest_digests(case)
    for relative, expected in V4_DIGESTS[seed].items():
        if digests.get(relative) != expected:
            raise ValueError(f"v4 digest mismatch for seed {seed}: {relative}")


def trace_records(log_path):
    """Parse and deduplicate COPYTRACE records from one arm log."""
    records = {}
    for line in Path(log_path).read_text().splitlines():
        match = TRACE_LINE.match(line)
        if not match:
            continue
        site, label, entries, molecules, coordinates, maxcopies, groups = (
            match.groups())
        reads = int(re.search(r"reads=(\d+)", label).group(1))
        records[line] = {
            "site": site, "label": label, "reads": reads,
            "entries": int(entries), "molecules": int(molecules),
            "coordinates": int(coordinates), "maxcopies": int(maxcopies),
            "groups": groups,
        }
    return list(records.values())


def primary_class(record):
    """Fixed priority: cap overflow, then single molecule, then one coordinate."""
    if record["maxcopies"] > TRACE_CAP:
        return "cap"
    if record["molecules"] == 1:
        return "single"
    if record["coordinates"] == 1:
        return "coord"
    return "multi"


def classify(records):
    """Count classes for solid seed records and report every other record."""
    solid = [r for r in records if r["site"] == "seed" and r["reads"] >= SOLID]
    low = [r for r in records if r["site"] == "seed" and r["reads"] < SOLID]
    ext = [r for r in records if r["site"] == "ext"]

    def counts(rows):
        result = {name: 0 for name in ("cap", "single", "coord", "multi")}
        for row in rows:
            result[primary_class(row)] += 1
        return result

    return {
        "seed_solid": {"total": len(solid), **counts(solid)},
        "seed_low": {"total": len(low), **counts(low)},
        "ext": {"total": len(ext), **counts(ext),
                "reads": sorted({row["reads"] for row in ext})},
        "seed_solid_maxcopies": max((r["maxcopies"] for r in solid), default=0),
        "seed_solid_examples": sorted(
            ({"reads": r["reads"], "molecules": r["molecules"],
              "coordinates": r["coordinates"], "maxcopies": r["maxcopies"],
              "groups": r["groups"]}
             for r in solid if primary_class(r) == "coord"),
            key=lambda row: -row["reads"])[:3],
    }


def structural_ok(classification):
    """V2/V5: no cap overflow and at least one structural rejection."""
    solid = classification["seed_solid"]
    return solid["cap"] == 0 and solid["single"] + solid["coord"] >= 1


def fasta_sequences(path):
    sequences, current = [], None
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if current is not None:
                sequences.append(current)
            current = []
        elif current is not None:
            current.append(line.strip())
    if current is not None:
        sequences.append(current)
    return ["".join(parts) for parts in sequences if parts]


def kmers_of(path):
    words = set()
    for sequence in fasta_sequences(path):
        words |= canonical_kmers(sequence)
    return words


def rotation_offset(reference, rotated, width=200):
    """Offset of `rotated`'s exact prefix in `reference`+`reference`, if any."""
    if not reference or not rotated:
        return None
    prefix = rotated[:width]
    offset = (reference + reference).find(prefix)
    return offset if offset >= 0 else None


def decide(summary):
    """Binding V1-V5 rule, exactly as predeclared."""
    reasons = []
    if not summary["v1_identity"]:
        reasons.append("v1-identity-or-exit-failed")
    if not summary["v2_classification"]:
        reasons.append("v2-k-no-structural-or-cap-overflow")
    if not summary["v3_cap_invariance"]:
        reasons.append("v3-k-cap-score-differs")
    if not summary["v4_content_equivalence"]:
        reasons.append("v4-k-kmer-content-differs")
    if not summary["v5_replication"]:
        reasons.append("v5-replication-classification-failed")
    return (not reasons, reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    for cap in CAPS:
        parser.add_argument(f"--on-bin-{cap}", type=Path, required=True)
    args = parser.parse_args()

    started = time.monotonic()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {"off": args.off_bin, "trace": args.trace_bin}
    for cap in CAPS:
        binaries[f"on{cap}"] = getattr(args, f"on_bin_{cap}")

    # Phase A: regenerate the declared cases and verify the known digests.
    cases = {}
    for seed in KNOWN_SEEDS + FRESH_SEEDS:
        case = ensure_case(args.data_root, "jackpot-dense", seed)
        if seed in KNOWN_SEEDS:
            verify_known(case, seed)
        cases[seed] = case
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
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
        name = case_name("jackpot-dense", seed)
        if (arm, name) in records:
            return
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], cases[seed], output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    for seed in cases:
        for arm in ("off", "on64", "trace"):
            run(arm, seed)
    for cap in CAPS:
        if cap != TRACE_CAP:
            run(f"on{cap}", 1082)

    # Phase B: seal every output before scoring anything.
    seal_outputs(out_dir, records)

    # Phase C: identity comparisons on digests alone.
    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity = {}
    for seed in cases:
        name = case_name("jackpot-dense", seed)
        identity[name] = {
            "on64": digest("on64", name),
            "trace": digest("trace", name),
            "equal": digest("on64", name) == digest("trace", name)
            and digest("on64", name) is not None,
        }
    arms_ok = all(record["rc"] == 0 for record in records.values())
    v1_identity = arms_ok and all(row["equal"] for row in identity.values())

    # Phase D: open truth post hoc, score, and classify sealed trace logs.
    scores = {}
    for seed, case in sorted(cases.items()):
        name = case_name("jackpot-dense", seed)
        scores[name] = {}
        for arm in ("off", "on64", "trace"):
            key = (arm, name)
            scores[name][arm] = (score_output(
                case, out_dir / arm / f"{name}.fasta") if records[key]["rc"] == 0
                else {"score": 0.0})
        for cap in CAPS:
            arm = f"on{cap}"
            if (arm, name) in records:
                scores[name][arm] = (score_output(
                    case, out_dir / arm / f"{name}.fasta")
                    if records[(arm, name)]["rc"] == 0 else {"score": 0.0})

    traces = {}
    for seed in cases:
        name = case_name("jackpot-dense", seed)
        log = out_dir / "logs" / "trace" / f"{name}.log"
        traces[name] = classify(trace_records(log))

    k_name = case_name("jackpot-dense", 1082)
    k_scores = scores[k_name]
    cap_scores = {cap: k_scores[f"on{cap}"]["score"] for cap in CAPS}
    off_kmers = kmers_of(out_dir / "off" / f"{k_name}.fasta")
    on_kmers = kmers_of(out_dir / "on64" / f"{k_name}.fasta")
    off_sequence = "".join(fasta_sequences(out_dir / "off" / f"{k_name}.fasta"))
    on_sequence = "".join(fasta_sequences(out_dir / "on64" / f"{k_name}.fasta"))
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-mechanism-native.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "known_seeds": list(KNOWN_SEEDS), "fresh_seeds": list(FRESH_SEEDS),
        "caps": list(CAPS), "trace_cap": TRACE_CAP, "solid": SOLID,
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "arms_ok": arms_ok,
        "scores": scores,
        "deltas": {name: {arm: scores[name][arm]["score"]
                          - scores[name]["off"]["score"]
                          for arm in ("on64", "trace")}
                   for name in scores},
        "cap_scores": {str(cap): cap_scores[cap] for cap in CAPS},
        "cap_deltas": {str(cap): cap_scores[cap] - k_scores["off"]["score"]
                       for cap in CAPS},
        "trace": traces,
        "kmer_content_equal": off_kmers == on_kmers,
        "kmer_counts": {"off": len(off_kmers), "on64": len(on_kmers)},
        "rotation_offset": rotation_offset(off_sequence, on_sequence),
        "v1_identity": v1_identity,
        "v2_classification": structural_ok(traces[k_name]),
        "v3_cap_invariance": (cap_scores[64] == cap_scores[96]
                              == cap_scores[128]),
        "v4_content_equivalence": off_kmers == on_kmers,
        "v5_replication": all(structural_ok(value)
                              for value in traces.values()),
    }
    summary["elapsed_seconds"] = round(time.monotonic() - started, 3)
    summary["go"], summary["reasons"] = decide(summary)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "go": summary["go"], "reasons": summary["reasons"],
        "deltas": summary["deltas"], "cap_deltas": summary["cap_deltas"],
        "k_solid": traces[k_name]["seed_solid"],
        "k_ext": traces[k_name]["ext"],
        "kmer_content_equal": summary["kmer_content_equal"],
        "rotation_offset": summary["rotation_offset"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
