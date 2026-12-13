"""Mate-overlap decidability and internal copy distribution at the seed-1082
dense cap-64 PCR-jackpot regression.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring and stderr-only trace classification. The
assembler never receives a truth, label, seed or cap argument: cap and trace
variants are separate default-off builds of the same source. This is benchmark
analysis of an experiment feature, not an integrated MiCall panel.
"""
import argparse
import json
import re
import time
from pathlib import Path
from statistics import mean

from benchmarks.expanded.score import read_fasta, reference_truths

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_cap_boundary import (
    case_name, ensure_case, ensure_noumi_case)
from .pcr_jackpot_umi_molecule import canonical_kmers, run_arm, seal_outputs
from .synthetic import fingerprint

TARGET_SEED = 1082
FRESH_SEEDS = tuple(range(16000, 16006))
NOUMI_SEED = 16006
CAPS = (64, 128)
TRACE_CAP = 64
SOLID = 15
# Read digests only before any arm; truth and label digests are checked after
# sealing, never used to steer an arm.
PINNED_READS = {
    "reads/R1.fastq.gz":
        "7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
    "reads/R2.fastq.gz":
        "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8",
}
PINNED_POST = {
    "hidden-truth/haplotypes.fasta":
        "3c02ee0371d2accc4cb5513362d41a7bba8505888604866cbe1195fb3fbad51e",
    "hidden-truth/molecule-labels.json":
        "6c0b4b5c982fbda8531ed7aaf875d298e8e5f0b3066aee6b5a6a3f2a8c146e8e",
}
INSERT_LINE = re.compile(
    r"INSERTTRACE first=(\d+) second=(\d+) decided=(\d+) insert=(\d+)")
COPYDIST_LINE = re.compile(r"COPYDIST entries=(\d+) groups=(.*)")
COPYTRACE_LINE = re.compile(
    r"COPYTRACE (seed|ext) (.*) entries=(\d+) molecules=(\d+) "
    r"coordinates=(\d+) maxcopies=(\d+) groups=(.*)")


def manifest_digests(case):
    return json.loads((Path(case) / "manifest.json").read_text())["sha256"]


def verify_reads(case):
    digests = manifest_digests(case)
    for relative, expected in PINNED_READS.items():
        if digests.get(relative) != expected:
            raise ValueError(f"target read digest mismatch: {relative}")


def verify_post(case):
    """Truth and label identity, checked only after every output is sealed."""
    digests = manifest_digests(case)
    for relative, expected in PINNED_POST.items():
        if digests.get(relative) != expected:
            raise ValueError(f"target post digest mismatch: {relative}")


def parse_insert(lines):
    """Count decidable and undecidable mate-overlap insert estimates."""
    rows = [INSERT_LINE.match(line) for line in lines]
    rows = [row for row in rows if row]
    decided = sum(int(row.group(3)) for row in rows)
    return {"calls": len(rows), "decided": decided,
            "undecided": len(rows) - decided}


def parse_copydist(lines):
    """The full sealed per-placement copy distribution, one dump per arm."""
    rows = [COPYDIST_LINE.match(line) for line in lines]
    rows = [row for row in rows if row]
    if len(rows) != 1:
        return {"dumps": len(rows), "entries": 0, "max": 0, "over_cap": 0,
                "hist": {}}
    groups = [entry.split(":") for entry in rows[0].group(2).split(",") if entry]
    copies = [int(group[2]) for group in groups]
    hist = {}
    for value in copies:
        hist[str(value)] = hist.get(str(value), 0) + 1
    return {"dumps": 1, "entries": int(rows[0].group(1)),
            "max": max(copies, default=0),
            "over_cap": sum(value > TRACE_CAP for value in copies),
            "hist": hist}


def parse_copytrace(lines):
    """Classify rejected seed/extension admissibility decisions."""
    records = []
    for line in lines:
        match = COPYTRACE_LINE.match(line)
        if not match:
            continue
        site, label, entries, molecules, coordinates, maxcopies, groups = (
            match.groups())
        reads = int(re.search(r"reads=(\d+)", label).group(1))
        records.append({
            "site": site, "label": label, "reads": reads,
            "entries": int(entries), "molecules": int(molecules),
            "coordinates": int(coordinates), "maxcopies": int(maxcopies),
            "groups": groups})
    unique = {row["label"] + row["groups"]: row for row in records}
    records = list(unique.values())
    solid = [r for r in records if r["site"] == "seed" and r["reads"] >= SOLID]
    ext = [r for r in records if r["site"] == "ext"]

    def primary(row):
        if row["maxcopies"] > TRACE_CAP:
            return "cap"
        if row["molecules"] == 1:
            return "single"
        if row["coordinates"] == 1:
            return "coord"
        return "multi"

    def counts(rows):
        result = {name: 0 for name in ("cap", "single", "coord", "multi")}
        for row in rows:
            result[primary(row)] += 1
        return result

    return {"seed_solid": {"total": len(solid), **counts(solid)},
            "seed_low": {"total": len(records) - len(solid) - len(ext),
                         **counts([r for r in records
                                   if r["site"] == "seed"
                                   and r["reads"] < SOLID])},
            "ext": {"total": len(ext), **counts(ext)},
            "seed_solid_maxcopies": max(
                (r["maxcopies"] for r in solid), default=0)}


def exchange(off_path, on_path):
    """Path-exchange classification from sealed FASTA only."""
    off_seqs = read_fasta(off_path) if Path(off_path).is_file() else []
    on_seqs = read_fasta(on_path) if Path(on_path).is_file() else []
    off_kmers = set().union(*(canonical_kmers(s) for s in off_seqs)) \
        if off_seqs else set()
    on_kmers = set().union(*(canonical_kmers(s) for s in on_seqs)) \
        if on_seqs else set()
    orientation_equal = sorted(off_seqs) == sorted(on_seqs)
    differing = off_seqs != on_seqs
    return {"differing": differing,
            "orientation_equal": orientation_equal,
            "kmer_equal": off_kmers == on_kmers,
            "exchange": differing and off_kmers == on_kmers
                       and not orientation_equal,
            "off_contigs": len(off_seqs), "on_contigs": len(on_seqs),
            "off_kmers": len(off_kmers), "on_kmers": len(on_kmers)}


def rotation_offset(reference, rotated, width=200):
    """Offset of `rotated`'s exact prefix in `reference`+`reference`, if any."""
    if not reference or not rotated:
        return None
    offset = (reference + reference).find(rotated[:width])
    return offset if offset >= 0 else None


def contig_spans(case, output):
    """Per-contig truth-coordinate span, post hoc, from canonical 31-mers."""
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    truth = panel[0][1]
    position = {}
    for i in range(len(truth) - 30):
        word = truth[i:i + 31]
        if set(word) <= set("ACGT"):
            rc = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            position.setdefault(min(word, rc), i)
    spans = []
    for contig in (read_fasta(output) if Path(output).is_file() else []):
        hits = [position[word] for word in canonical_kmers(contig)
                if word in position]
        spans.append({"length": len(contig),
                      "truth_hits": len(hits),
                      "min": min(hits) if hits else None,
                      "max": max(hits) if hits else None})
    return spans


def decided(summary):
    """Binding A1-A7 rule, exactly as predeclared."""
    reasons = []
    if not summary["a1_identity"]:
        reasons.append("a1-identity-or-exit-failed")
    if not summary["a2_regression"]:
        reasons.append("a2-target-regression-absent")
    if not summary["a7_controls"]:
        reasons.append("a7-fresh-controls-failed")
    if not summary["a3_cap_not_binding"]:
        summary["mechanism"] = "CAP"
        return (not reasons, reasons, "CAP")
    if not summary["a4_path_exchange"]:
        reasons.append("a4-no-path-exchange")
    mate = summary["a5_mate_decidability"]
    ext = summary["a6_extension_attribution"]
    if mate == ext:
        reasons.append("a5-a6-not-mutually-exclusive")
        mechanism = "INCONCLUSIVE"
    else:
        mechanism = "MATE" if mate else "EXT"
    return (not reasons, reasons, mechanism)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    args = parser.parse_args()

    started = time.monotonic()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "on128": args.on128_bin, "trace": args.trace_bin}

    cases = {}
    for seed in (TARGET_SEED,) + FRESH_SEEDS:
        cases[seed] = ensure_case(args.data_root, "jackpot-dense", seed)
    verify_reads(cases[TARGET_SEED])
    cases["noumi"] = ensure_noumi_case(args.data_root, NOUMI_SEED)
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

    def name_of(seed):
        return case_name("jackpot-dense", seed) if seed != "noumi" else \
            f"pcr_jackpot-s{NOUMI_SEED:03d}"

    def run(arm, seed):
        name = name_of(seed)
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
    run("on128", TARGET_SEED)
    run("on64", "noumi")

    seal = seal_outputs(out_dir, records)

    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    names = {seed: name_of(seed) for seed in cases}
    identity = {name: {"trace_equals_on64":
                       digest("trace", name) == digest("on64", name)
                       and digest("on64", name) is not None,
                       "on128_equals_on64":
                       digest("on128", name) == digest("on64", name)
                       if name == names[TARGET_SEED] else None}
                for name in names.values()}
    arms_ok = (all(record["rc"] == 0 for record in records.values())
               and all(record["sha256"] for record in records.values()))
    v1_identity = (arms_ok
                   and all(row["trace_equals_on64"] for row in identity.values())
                   and digest("off", names["noumi"])
                   == digest("on64", names["noumi"]))

    verify_post(cases[TARGET_SEED])

    scores = {}
    for seed, case in sorted(cases.items(), key=lambda item: str(item[0])):
        name = names[seed]
        scores[name] = {}
        for arm in ("off", "on64", "trace"):
            key = (arm, name)
            scores[name][arm] = (score_output(case, out_dir / arm /
                                             f"{name}.fasta")
                                 if records[key]["rc"] == 0 else {"score": 0.0})
        if ("on128", name) in records:
            scores[name]["on128"] = score_output(
                case, out_dir / "on128" / f"{name}.fasta")
    deltas = {name: {"on64": row["on64"]["score"] - row["off"]["score"],
                     "trace": row["trace"]["score"] - row["off"]["score"],
                     "on128": (row["on128"]["score"] - row["off"]["score"]
                               if "on128" in row else None)}
              for name, row in scores.items()}

    traces = {}
    inserts = {}
    copydist = {}
    for seed in cases:
        name = names[seed]
        log = (out_dir / "logs" / "trace" / f"{name}.log").read_text(
        ).splitlines() if (out_dir / "logs" / "trace" /
                           f"{name}.log").is_file() else []
        traces[name] = parse_copytrace(log)
        inserts[name] = parse_insert(log)
        copydist[name] = parse_copydist(log)

    target = names[TARGET_SEED]
    control_names = [names[seed] for seed in FRESH_SEEDS]
    off_seqs = read_fasta(out_dir / "off" / f"{target}.fasta")
    on_seqs = read_fasta(out_dir / "on64" / f"{target}.fasta")
    off_joined = "".join(off_seqs)
    on_joined = "".join(on_seqs)
    ex = exchange(out_dir / "off" / f"{target}.fasta",
                  out_dir / "on64" / f"{target}.fasta")
    rate = {name: (row["undecided"] / row["calls"] if row["calls"] else 0.0)
            for name, row in inserts.items()}
    control_rate = max((rate[name] for name in control_names), default=0.0)
    a5_mate = (rate[target] >= 0.10
               and rate[target] - control_rate >= 0.05)
    ext = traces[target]["ext"]
    a6_ext = (ex["exchange"]
              and traces[target]["seed_solid"]["cap"] == 0
              and ext["cap"] == 0
              and ext["single"] + ext["coord"] + ext["multi"] >= 1)
    a3_cap_not_binding = (copydist[target]["max"] <= TRACE_CAP
                          and traces[target]["seed_solid"]["cap"] == 0
                          and ext["cap"] == 0
                          and identity[target]["on128_equals_on64"])
    a7_controls = (all(deltas[name]["on64"] >= -50
                      for name in control_names)
                   and all(copydist[name]["max"] <= TRACE_CAP
                           for name in control_names))

    summary = {
        "schema": "ivanka.pcr-jackpot-umi-mate-decidable-native.summary.v1",
        "target_seed": TARGET_SEED, "fresh_seeds": list(FRESH_SEEDS),
        "noumi_seed": NOUMI_SEED, "caps": list(CAPS), "trace_cap": TRACE_CAP,
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "arms": len(records), "seal": str(seal), "identity": identity,
        "arms_ok": arms_ok, "scores": scores, "deltas": deltas,
        "inserts": inserts, "undecided_rate": rate,
        "copydist": copydist, "trace": traces,
        "exchange": ex,
        "rotation_offset": rotation_offset(off_joined, on_joined),
        "contig_spans_off": contig_spans(cases[TARGET_SEED],
                                        out_dir / "off" / f"{target}.fasta"),
        "contig_spans_on64": contig_spans(cases[TARGET_SEED],
                                         out_dir / "on64" / f"{target}.fasta"),
        "a1_identity": v1_identity,
        "a2_regression": deltas[target]["on64"] <= -100,
        "a3_cap_not_binding": a3_cap_not_binding,
        "a4_path_exchange": ex["exchange"],
        "a5_mate_decidability": a5_mate,
        "a6_extension_attribution": a6_ext,
        "a7_controls": a7_controls,
        "control_mean_undecided": mean([rate[name] for name in control_names]),
        "target_undecided": rate[target],
    }
    summary["elapsed_seconds"] = round(time.monotonic() - started, 3)
    summary["go"], summary["reasons"], summary["mechanism"] = decided(summary)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "go": summary["go"], "reasons": summary["reasons"],
        "mechanism": summary["mechanism"],
        "target_delta": deltas[target]["on64"],
        "target_copydist": copydist[target],
        "target_undecided": rate[target],
        "control_mean_undecided": summary["control_mean_undecided"],
        "seed_solid": traces[target]["seed_solid"],
        "ext": traces[target]["ext"],
        "exchange": ex,
        "rotation_offset": summary["rotation_offset"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
