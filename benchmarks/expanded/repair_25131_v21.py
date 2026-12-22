"""Bounded v21 fresh-seed generalization and amplification control.

The binding design is PREDECLARATION-25131-repair-v21-20261222.md
(sha256 79a4a74b...). Phases are strictly ordered: generate and verify the
declared cases, run the declared arms with reads only, seal every output
digest, and only then open hidden truth for post hoc canonical scoring.

The questions are (1) whether the assigned-denominator supplementary rule
repairs clamp truncations on fresh dense seeds, (2) whether it preserves
healthy seeds, and (3) whether it mistakes amplification strata for
independent evidence on mixture cases.
"""
import argparse
import concurrent.futures
import hashlib
import json
import resource
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .pcr_jackpot_umi_molecule import (canonical_kmers, clear_partial,
                                      score_output)
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

DENSE_SEEDS = tuple(range(25400, 25496))
MIXTURE_SEEDS = tuple(range(25496, 25502))
NOUMI_SEED = 25502
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
MIXTURE_PAIRS = 12441
MIXTURE_MOLECULES = 520
NOUMI_PAIRS = 2000
ARMS = ("off", "clamp", "retain2")
BASELINE = "clamp"
FIXED = "retain2"
RECOVERY = 0.9
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
TRUTH_SUPPORT_FLOOR = 0.5
MOLECULE_OVERLAP = 50
MAX_MOLECULE_SHARE = 0.9
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
WORKERS = 4
PINNED_BINARIES = {
    "off": "565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7",
    "clamp": "1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32",
    "retain2": "678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57",
}
AMPLIFIED_MOLECULES = 39


def journal(out_dir, event):
    stamp = datetime.now(timezone.utc).isoformat()
    with (Path(out_dir) / "journal.log").open("a") as handle:
        handle.write(f"{stamp} {event}\n")


def case_name(pool, molecules, seed):
    if pool is None:
        return f"pcr_jackpot-s{seed}"
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def declared_cases():
    cases = {}
    for seed in DENSE_SEEDS:
        name = case_name("jackpot", DENSE_MOLECULES, seed)
        cases[name] = {"kind": "dense", "seed": seed, "pool": "jackpot",
                       "molecules": DENSE_MOLECULES, "pairs": DENSE_PAIRS}
    for seed in MIXTURE_SEEDS:
        name = case_name("mixture", MIXTURE_MOLECULES, seed)
        cases[name] = {"kind": "mixture", "seed": seed, "pool": "mixture",
                       "molecules": MIXTURE_MOLECULES, "pairs": MIXTURE_PAIRS}
    name = case_name(None, None, NOUMI_SEED)
    cases[name] = {"kind": "noumi", "seed": NOUMI_SEED, "pool": None,
                   "molecules": None, "pairs": NOUMI_PAIRS}
    return cases


def declared_arms():
    arms = []
    for seed in DENSE_SEEDS:
        for arm in ARMS:
            arms.append((f"{arm}-s{seed}", arm, "dense", seed))
    for seed in MIXTURE_SEEDS:
        for arm in ARMS:
            arms.append((f"{arm}-mix-s{seed}", arm, "mixture", seed))
    for arm in ARMS:
        arms.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    arms.append((f"clamp-r-s{DENSE_SEEDS[0]}", "clamp", "repeat",
                 DENSE_SEEDS[0]))
    arms.append((f"retain2-r-s{DENSE_SEEDS[0]}", "retain2", "repeat",
                 DENSE_SEEDS[0]))
    return arms


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_arm(binary, case, output, log_path):
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(
            [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
             "--reads2", str(case / "reads" / "R2.fastq.gz"),
             "--output", str(output)],
            env={}, capture_output=True, text=True, check=False,
            timeout=WALL_SECONDS, preexec_fn=limits)
        rc, stderr, stdout = result.returncode, result.stderr, result.stdout
    except subprocess.TimeoutExpired as error:
        rc = "timeout"
        stderr = error.stderr if isinstance(error.stderr, str) else ""
        stdout = error.stdout if isinstance(error.stdout, str) else ""
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(stderr + stdout)
    record = {"rc": rc,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": hashlib.sha256(
                  Path(log_path).read_bytes()).hexdigest()}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


def read_fasta(path):
    contigs, name, chunks = [], None, []
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if name is not None:
                contigs.append((name, "".join(chunks)))
            name, chunks = line[1:], []
        else:
            chunks.append(line.strip())
    if name is not None:
        contigs.append((name, "".join(chunks)))
    return contigs


def contig_sequences(path):
    return [seq for _, seq in read_fasta(path)]


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical(sequence):
    return min(sequence, reverse_complement(sequence))


def canonical_multiset(sequences):
    counts = {}
    for sequence in sequences:
        key = canonical(sequence)
        counts[key] = counts.get(key, 0) + 1
    return counts


def added_contigs(base_path, fixed_path):
    base = canonical_multiset(contig_sequences(base_path))
    added = []
    for sequence in contig_sequences(fixed_path):
        key = canonical(sequence)
        if base.get(key, 0) > 0:
            base[key] -= 1
        else:
            added.append(sequence)
    return added


def truth_sequence(case):
    return "".join(seq for _, seq in
                   read_fasta(Path(case) / "hidden-truth" / "haplotypes.fasta"))


def truth_support(sequence, words):
    kmers = canonical_kmers(sequence)
    if not kmers:
        return 0.0
    return sum(word in words for word in kmers) / len(kmers)


def truth_kmer_index(truth, k=31):
    index = {}
    for j in range(len(truth) - k + 1):
        word = truth[j:j + k]
        if set(word) - set("ACGT"):
            continue
        index.setdefault(canonical(word), []).append(j)
    return index


def map_to_truth(sequence, truth):
    """Plurality canonical 31-mer offset in either orientation.

    Returns (start, end) on the forward truth, or None when no 31-mer
    anchors. Reverse-complement hits are transformed back to forward
    truth coordinates, so the span is orientation-correct.
    """
    index = truth_kmer_index(truth)
    reverse = truth_kmer_index(reverse_complement(truth))
    forward_votes, reverse_votes = {}, {}
    k = 31
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) - set("ACGT"):
            continue
        key = canonical(word)
        for j in index.get(key, ()):
            forward_votes[j - i] = forward_votes.get(j - i, 0) + 1
        for j in reverse.get(key, ()):
            reverse_votes[j - i] = reverse_votes.get(j - i, 0) + 1
    best_forward = max(forward_votes.values(), default=0)
    best_reverse = max(reverse_votes.values(), default=0)
    if not best_forward and not best_reverse:
        return None
    length = len(truth)
    if best_forward >= best_reverse:
        offset = max(forward_votes, key=forward_votes.get)
        return max(0, offset), min(length, offset + len(sequence))
    offset = max(reverse_votes, key=reverse_votes.get)
    return (max(0, length - (offset + len(sequence))),
            min(length, length - offset))


def read_umi_counts(case):
    import gzip
    counts = {}
    with gzip.open(Path(case) / "reads" / "R1.fastq.gz", "rt") as stream:
        while True:
            header = stream.readline()
            if not header:
                break
            stream.readline()
            stream.readline()
            stream.readline()
            for token in header.split():
                if token.startswith("UB:Z:"):
                    umi = token[5:]
                    counts[umi] = counts.get(umi, 0) + 1
    return counts


def molecule_labels(case):
    document = json.loads(
        (Path(case) / "hidden-truth" / "molecule-labels.json").read_text())
    return document["molecules"]


def molecule_support(case, sequence, truth, kind):
    span = map_to_truth(sequence, truth)
    if span is None:
        return {"mapped": False, "supporting_molecules": 0,
                "independent_molecules": 0, "amplified_molecules": 0,
                "max_molecule_share": 1.0, "independent": False}
    start, end = span
    molecules = molecule_labels(case)
    counts = read_umi_counts(case)
    supporting = []
    for index, molecule in enumerate(molecules):
        left = molecule["fragment_start"]
        right = left + molecule["fragment_insert"]
        overlap = max(0, min(right, end) - max(left, start))
        if overlap >= MOLECULE_OVERLAP:
            supporting.append((index, molecule["umi"]))
    reads = [counts.get(umi, 0) for _, umi in supporting]
    total = sum(reads)
    share = (max(reads) / total) if total else 1.0
    independent_count = sum(1 for index, _ in supporting
                           if index >= AMPLIFIED_MOLECULES) if kind == "mixture" \
        else len(supporting)
    amplified_count = sum(1 for index, _ in supporting
                          if index < AMPLIFIED_MOLECULES) if kind == "mixture" \
        else 0
    if kind == "mixture":
        independent = independent_count >= 2 and \
            independent_count >= amplified_count
    else:
        independent = len(supporting) >= 2 and share <= MAX_MOLECULE_SHARE
    return {"mapped": True, "span": [start, end],
            "supporting_molecules": len(supporting),
            "independent_molecules": independent_count,
            "amplified_molecules": amplified_count,
            "max_molecule_share": share, "independent": independent}


def ensure_case(data_root, name, declared):
    case = Path(data_root) / name
    if (case / "manifest.json").is_file():
        manifest = json.loads((case / "manifest.json").read_text())
    else:
        clear_partial(case)
        if declared["pool"] is None:
            generate_case(data_root, "pcr_jackpot", declared["seed"],
                          declared["pairs"])
        else:
            generate_case(data_root, "pcr_jackpot", declared["seed"],
                          declared["pairs"],
                          umi_mode=PCR_JACKPOT_UMI_MODE,
                          umi_pool=declared["pool"],
                          umi_molecules=declared["molecules"])
        manifest = json.loads((case / "manifest.json").read_text())
    expected = {"seed": declared["seed"], "pairs": declared["pairs"]}
    if declared["pool"] is None:
        expected["synthetic_mode"] = None
    else:
        expected["synthetic_mode"] = PCR_JACKPOT_UMI_MODE
        expected["umi_pool"] = declared["pool"]
        expected["umi_molecule_count"] = declared["molecules"]
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError(f"case {name} field {key}: "
                             f"{manifest.get(key)!r} != {value!r}")
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                     "hidden-truth/haplotypes.fasta"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"case digest mismatch: {name}/{relative}")
    return case


def build_case_manifests(data_root, cases):
    manifests = {}
    for name, declared in sorted(cases.items()):
        case = Path(data_root) / name
        manifest = json.loads((case / "manifest.json").read_text())
        manifests[name] = {
            "declared": declared,
            "manifest_sha256": fingerprint(case / "manifest.json"),
            "files": {relative: manifest["sha256"][relative]
                      for relative in ("reads/R1.fastq.gz",
                                       "reads/R2.fastq.gz",
                                       "hidden-truth/haplotypes.fasta")},
        }
    return manifests


def seal_outputs(out_dir, records):
    lines = []
    for label, row in sorted(records.items()):
        record = row["record"]
        if record["sha256"]:
            lines.append(f"{record['sha256']}  {label}/{row['case']}.fasta")
    seal = Path(out_dir) / "SEAL.sha256"
    seal.write_text("\n".join(lines) + "\n")
    return seal


def verify_seal(out_dir):
    entries = {}
    for line in (Path(out_dir) / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        entries[relative] = digest
    for relative, digest in entries.items():
        path = Path(out_dir) / relative
        if not path.is_file() or fingerprint(path) != digest:
            raise ValueError(f"seal mismatch: {relative}")
    return len(entries)


def decide(per_case, validity_failures):
    dense = [seed for seed in DENSE_SEEDS]
    t = lambda seed, arm: per_case[seed][arm]["truth31_union_recovery"]

    safety = all(
        t(seed, FIXED) >= t(seed, BASELINE) - REGRESSION_MARGIN
        and (t(seed, BASELINE) < RECOVERY or t(seed, FIXED) >= RECOVERY)
        for seed in dense)

    healthy = [seed for seed in dense if t(seed, BASELINE) >= RECOVERY]
    healthy_clean = all(
        per_case[seed][FIXED]["added_contig_count"] == 0 for seed in healthy)

    all_added = []
    for seed in dense:
        for contig in per_case[seed][FIXED]["added_contigs"]:
            all_added.append(("dense", seed, contig))
    for seed in MIXTURE_SEEDS:
        for contig in per_case[seed][FIXED]["added_contigs"]:
            all_added.append(("mixture", seed, contig))
    added_ok = all(
        contig["truth_support"] >= TRUTH_SUPPORT_FLOOR
        and contig["molecule"]["independent"]
        for _, _, contig in all_added)
    burden = healthy_clean and added_ok

    repair_set = [seed for seed in dense if t(seed, BASELINE) < RECOVERY]
    repaired = []
    for seed in repair_set:
        added_ok_seed = all(
            contig["truth_support"] >= TRUTH_SUPPORT_FLOOR
            and contig["molecule"]["independent"]
            for contig in per_case[seed][FIXED]["added_contigs"])
        if (t(seed, FIXED) >= RECOVERY
                and t(seed, FIXED) >= t(seed, BASELINE) + FIX_MARGIN
                and added_ok_seed):
            repaired.append(seed)

    mixture_added = [contig for seed in MIXTURE_SEEDS
                     for contig in per_case[seed][FIXED]["added_contigs"]]
    amplification = all(contig["molecule"]["independent"]
                        for contig in mixture_added)

    conditions = {"S-fresh-safety": safety,
                  "B-honest-burden": burden,
                  "A-amplification-control": amplification,
                  "R-repair": bool(repaired),
                  "Rset-empty": not repair_set}
    if validity_failures:
        verdict = "INVALID"
    elif not safety:
        verdict = "REGRESSION-FAILS"
    elif not burden:
        verdict = "BURDEN-FAILS"
    elif not amplification:
        verdict = "AMPLIFICATION-FAILS"
    elif not repair_set:
        verdict = "INCONCLUSIVE-NO-TRUNCATION"
    elif repaired:
        verdict = "REPAIR-OBSERVED"
    else:
        verdict = "REPAIR-NOT-OBSERVED"
    return {"conditions": conditions,
            "repair_set": repair_set,
            "repaired": repaired,
            "verdict": verdict,
            "healthy_seeds": len(healthy),
            "healthy_clean": healthy_clean,
            "mixture_added_contigs": len(mixture_added)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--retain2-bin", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=WORKERS)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {"off": args.off_bin, "clamp": args.clamp_bin,
                "retain2": args.retain2_bin}
    for arm, binary in binaries.items():
        if fingerprint(binary) != PINNED_BINARIES[arm]:
            raise ValueError(f"binary digest mismatch: {arm}")

    cases = declared_cases()
    arms = declared_arms()
    if len(arms) != 311:
        raise ValueError(f"declared arm count {len(arms)} != 311")

    # Phase 1: generate and verify every case before any arm.
    with concurrent.futures.ProcessPoolExecutor(
            max_workers=args.workers) as pool:
        futures = {pool.submit(ensure_case, args.data_root, name, declared):
                   name for name, declared in cases.items()}
        for future in concurrent.futures.as_completed(futures):
            future.result()
    manifests = build_case_manifests(args.data_root, cases)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    journal(out_dir, "cases-sealed")

    # Phase 2: run exactly the declared arms, resuming only verified records.
    runs_path = out_dir / "runs.jsonl"
    records = {}
    if runs_path.is_file():
        for line in runs_path.read_text().splitlines():
            row = json.loads(line)
            label = row["label"]
            output = out_dir / label / f"{row['case']}.fasta"
            verified = (row["record"]["rc"] == 0 and output.is_file()
                        and fingerprint(output) == row["record"]["sha256"])
            if not verified:
                raise ValueError(f"existing record {label} is not verified; "
                                 "refusing to rerun a declared arm")
            records[label] = row
    lock = threading.Lock()

    def execute(declared):
        label, arm, kind, seed = declared
        case_name_value = {
            "dense": case_name("jackpot", DENSE_MOLECULES, seed),
            "repeat": case_name("jackpot", DENSE_MOLECULES, seed),
            "mixture": case_name("mixture", MIXTURE_MOLECULES, seed),
            "noumi": case_name(None, None, seed),
        }[kind]
        case = Path(args.data_root) / case_name_value
        output = out_dir / label / f"{case_name_value}.fasta"
        log = out_dir / "logs" / label / f"{case_name_value}.log"
        with lock:
            if label in records:
                return None
        record = run_arm(binaries[arm], case, output, log)
        row = {"label": label, "arm": arm, "kind": kind, "case": case_name_value,
               "seed": seed, "record": record}
        with lock:
            if record["rc"] != 0:
                with (out_dir / "attempts.jsonl").open("a") as handle:
                    handle.write(json.dumps(row, sort_keys=True) + "\n")
                raise RuntimeError(f"arm {label} rc {record['rc']}: host kill or failure")
            records[label] = row
            with runs_path.open("a") as handle:
                handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

    journal(out_dir, "arms-started")
    with concurrent.futures.ThreadPoolExecutor(
            max_workers=args.workers) as pool:
        futures = [pool.submit(execute, declared) for declared in arms]
        for future in concurrent.futures.as_completed(futures):
            future.result()

    journal(out_dir, "arms-completed")
    labels = {row["label"] for row in records.values()}
    if labels != {declared[0] for declared in arms}:
        raise ValueError("declared arms are not exactly the completed records")

    # Phase 3: seal every output before opening truth.
    seal_outputs(out_dir, records)
    sealed = verify_seal(out_dir)
    if sealed != len(records):
        raise ValueError(f"seal count {sealed} != records {len(records)}")
    journal(out_dir, "seal-verified")

    # Phase 4: open truth only after the seal, score and decide.
    journal(out_dir, "truth-opened")
    per_case = {}
    for seed in DENSE_SEEDS:
        per_case[seed] = {}
        case = Path(args.data_root) / case_name("jackpot",
                                               DENSE_MOLECULES, seed)
        truth = truth_sequence(case)
        words = canonical_kmers(truth)
        for arm in ARMS:
            label = f"{arm}-s{seed}"
            output = out_dir / label / f"{case.name}.fasta"
            scored = score_output(case, output)
            added = []
            if arm == FIXED:
                baseline = out_dir / f"{BASELINE}-s{seed}" / f"{case.name}.fasta"
                for sequence in added_contigs(baseline, output):
                    added.append({
                        "len": len(sequence),
                        "sha256": hashlib.sha256(
                            sequence.encode()).hexdigest(),
                        "truth_support": truth_support(sequence, words),
                        "molecule": molecule_support(case, sequence, truth,
                                                     "dense")})
            scored["added_contig_count"] = len(added)
            scored["added_contigs"] = added
            per_case[seed][arm] = scored
    for seed in MIXTURE_SEEDS:
        per_case[seed] = {}
        case = Path(args.data_root) / case_name("mixture",
                                               MIXTURE_MOLECULES, seed)
        truth = truth_sequence(case)
        words = canonical_kmers(truth)
        for arm in ARMS:
            label = f"{arm}-mix-s{seed}"
            output = out_dir / label / f"{case.name}.fasta"
            scored = score_output(case, output)
            added = []
            if arm == FIXED:
                baseline = out_dir / f"{BASELINE}-mix-s{seed}" / f"{case.name}.fasta"
                for sequence in added_contigs(baseline, output):
                    added.append({
                        "len": len(sequence),
                        "sha256": hashlib.sha256(
                            sequence.encode()).hexdigest(),
                        "truth_support": truth_support(sequence, words),
                        "molecule": molecule_support(case, sequence, truth,
                                                     "mixture")})
            scored["added_contig_count"] = len(added)
            scored["added_contigs"] = added
            per_case[seed][arm] = scored

    validity_failures = []
    if len(records) != 311 or sealed != 311:
        validity_failures.append("V0-record-or-seal-count")
    if len(manifests) != len(cases):
        validity_failures.append("V5-case-manifest-count")
    noumi = [out_dir / f"{arm}-noumi" / f"{case_name(None, None, NOUMI_SEED)}.fasta"
             for arm in ARMS]
    noumi_digests = [fingerprint(path) for path in noumi]
    if len(set(noumi_digests)) != 1:
        validity_failures.append("V3-noumi-mutual-identity")
    for seed in DENSE_SEEDS:
        if per_case[seed]["off"]["truth31_union_recovery"] < 0.5:
            validity_failures.append(f"V4-dense-informative-{seed}")
            break
    for seed in MIXTURE_SEEDS:
        if per_case[seed]["off"]["truth31_union_recovery"] < 0.3:
            validity_failures.append(f"V4-mixture-informative-{seed}")
            break
    for arm in ("clamp", "retain2"):
        repeat = out_dir / f"{arm}-r-s{DENSE_SEEDS[0]}"
        original = out_dir / f"{arm}-s{DENSE_SEEDS[0]}"
        case = case_name("jackpot", DENSE_MOLECULES, DENSE_SEEDS[0])
        if fingerprint(repeat / f"{case}.fasta") != fingerprint(original / f"{case}.fasta"):
            validity_failures.append(f"V2-repeat-{arm}")

    decision = decide(per_case, validity_failures)
    summary = {
        "schema": "ivanka.25131-repair-v21.summary.v1",
        "origin_main": "2917807ef604d6b823539ee95a5dd8a24be0e657",
        "source_base": "8c701a65cbb9a2bd94eb3224107edb29cceb401a",
        "binaries": {arm: fingerprint(binary) for arm, binary in binaries.items()},
        "dense_seeds": list(DENSE_SEEDS),
        "mixture_seeds": list(MIXTURE_SEEDS),
        "noumi_seed": NOUMI_SEED,
        "declared_arms": len(arms),
        "completed_records": len(records),
        "seal_entries": sealed,
        "case_manifests_sha256": fingerprint(out_dir / "case-manifests.json"),
        "per_case": {str(seed): {arm: per_case[seed][arm] for arm in ARMS}
                     for seed in per_case},
        "validity_failures": validity_failures,
        "validity_ok": not validity_failures,
        "decision": decision,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    journal(out_dir, "scored")


if __name__ == "__main__":
    main()
