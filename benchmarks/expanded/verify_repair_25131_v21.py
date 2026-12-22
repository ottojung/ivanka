"""Independent verifier for the v21 25131-repair experiment.

Does NOT import the runner (benchmarks.expanded.repair_25131_v21). It
re-reads every record, log, output and seal entry, re-checks every case
manifest and read digest, re-scores every FASTA with the unchanged
canonical score_output, re-derives V0-V5, S, B, R, A and the binding
verdict from the text of
PREDECLARATION-25131-repair-v21-20261222.md, and reports problems.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from .pcr_jackpot_umi_molecule import canonical_kmers, score_output
from .synthetic import fingerprint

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
AMPLIFIED_MOLECULES = 39
PINNED_BINARIES = {
    "off": "565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7",
    "clamp": "1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32",
    "retain2": "678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57",
}


def case_name(pool, molecules, seed):
    if pool is None:
        return f"pcr_jackpot-s{seed}"
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def declared_cases():
    cases = {}
    for seed in DENSE_SEEDS:
        cases[case_name("jackpot", DENSE_MOLECULES, seed)] = {
            "kind": "dense", "seed": seed, "pool": "jackpot",
            "molecules": DENSE_MOLECULES, "pairs": DENSE_PAIRS}
    for seed in MIXTURE_SEEDS:
        cases[case_name("mixture", MIXTURE_MOLECULES, seed)] = {
            "kind": "mixture", "seed": seed, "pool": "mixture",
            "molecules": MIXTURE_MOLECULES, "pairs": MIXTURE_PAIRS}
    cases[case_name(None, None, NOUMI_SEED)] = {
        "kind": "noumi", "seed": NOUMI_SEED, "pool": None,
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
                    counts[token[5:]] = counts.get(token[5:], 0) + 1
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


def decide(per_case, validity_failures):
    t = lambda seed, arm: per_case[seed][arm]["truth31_union_recovery"]
    dense = list(DENSE_SEEDS)

    safety = all(
        t(seed, FIXED) >= t(seed, BASELINE) - REGRESSION_MARGIN
        and (t(seed, BASELINE) < RECOVERY or t(seed, FIXED) >= RECOVERY)
        for seed in dense)

    healthy = [seed for seed in dense if t(seed, BASELINE) >= RECOVERY]
    healthy_clean = all(
        per_case[seed][FIXED]["added_contig_count"] == 0 for seed in healthy)

    all_added = [(seed, contig) for seed in dense
                 for contig in per_case[seed][FIXED]["added_contigs"]]
    all_added += [(seed, contig) for seed in MIXTURE_SEEDS
                  for contig in per_case[seed][FIXED]["added_contigs"]]
    added_ok = all(contig["truth_support"] >= TRUTH_SUPPORT_FLOOR
                   and contig["molecule"]["independent"]
                   for _, contig in all_added)
    burden = healthy_clean and added_ok

    repair_set = [seed for seed in dense if t(seed, BASELINE) < RECOVERY]
    repaired = []
    for seed in repair_set:
        seed_added_ok = all(
            contig["truth_support"] >= TRUTH_SUPPORT_FLOOR
            and contig["molecule"]["independent"]
            for contig in per_case[seed][FIXED]["added_contigs"])
        if (t(seed, FIXED) >= RECOVERY
                and t(seed, FIXED) >= t(seed, BASELINE) + FIX_MARGIN
                and seed_added_ok):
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


def journal_events(out_dir):
    path = Path(out_dir) / "journal.log"
    events = []
    for line in path.read_text().splitlines():
        stamp, event = line.split(" ", 1)
        events.append((stamp, event))
    return events


def journal_problems(events):
    problems = []
    names = [event for _, event in events]
    indices = {name: [i for i, event in enumerate(names) if event == name]
               for name in ("cases-sealed", "arms-started", "arms-completed",
                            "seal-verified", "truth-opened", "scored")}
    for name in ("cases-sealed", "arms-started", "seal-verified",
                 "truth-opened", "scored"):
        if not indices[name]:
            problems.append(f"journal: no {name}")
    if problems:
        return problems
    if not any(i < min(indices["arms-started"])
               for i in indices["cases-sealed"]):
        problems.append("journal: arms started before cases were sealed")
    # A relaunch (for example after an interpreter/dependency failure)
    # appends another cycle. Each truth-opened must follow a seal-verified
    # that follows the arms, and the final cycle must end in scored.
    for truth in indices["truth-opened"]:
        arm = max((i for i in indices["arms-started"] if i < truth), default=None)
        seal = max((i for i in indices["seal-verified"] if i < truth), default=None)
        if arm is None or seal is None or not (arm < seal < truth):
            problems.append("journal: seal not verified between arms and truth")
            break
    if not (max(indices["truth-opened"]) < max(indices["scored"])):
        problems.append("journal: summary scored before truth was opened")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    problems = []

    cases = declared_cases()
    arms = declared_arms()
    declared_labels = {arm[0] for arm in arms}

    # V0: records, logs and binaries.
    rows = [json.loads(line) for line in
            (out_dir / "runs.jsonl").read_text().splitlines()]
    labels = [row["label"] for row in rows]
    if len(labels) != len(set(labels)):
        problems.append("V0: duplicate record label")
    if set(labels) != declared_labels:
        problems.append("V0: record labels differ from the declared arms")
    for row in rows:
        if row["record"]["rc"] != 0:
            problems.append(f"V0: rc {row['record']['rc']} for {row['label']}")
        log = out_dir / "logs" / row["label"] / f"{row['case']}.log"
        if not log.is_file():
            problems.append(f"V0: missing log for {row['label']}")
    bin_dir = Path(args.bin_dir)
    binaries = {"off": bin_dir / "ivanka-off",
                "clamp": bin_dir / "ivanka-clamp",
                "retain2": bin_dir / "ivanka-retain2"}
    for arm, binary in binaries.items():
        if not binary.is_file() or fingerprint(binary) != PINNED_BINARIES[arm]:
            problems.append(f"V0: binary digest {arm}")

    seal = {}
    for line in (out_dir / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        seal[relative] = digest
    if len(seal) != len(rows):
        problems.append(f"V0: seal entries {len(seal)} != records {len(rows)}")
    for row in rows:
        relative = f"{row['label']}/{row['case']}.fasta"
        path = out_dir / relative
        if relative not in seal:
            problems.append(f"V0: no seal entry {relative}")
        elif not path.is_file() or fingerprint(path) != seal[relative]:
            problems.append(f"V0: seal mismatch {relative}")
        elif row["record"]["sha256"] != seal[relative]:
            problems.append(f"V0: record/seal disagree {relative}")
    attempts = out_dir / "attempts.jsonl"
    if attempts.is_file():
        for line in attempts.read_text().splitlines():
            attempt = json.loads(line)
            rc = attempt["record"]["rc"]
            if rc != -9 and rc != 137:
                problems.append(f"V0: non-kill attempt rc {rc} "
                                f"for {attempt['label']}")

    # V1: exactly the declared cases and parameters.
    manifests = json.loads((out_dir / "case-manifests.json").read_text())
    if set(manifests) != set(cases):
        problems.append("V5: case-manifests keys differ from the declared cases")
    for name, declared in cases.items():
        if name not in manifests:
            continue
        case = Path(args.data_root) / name
        manifest = json.loads((case / "manifest.json").read_text())
        expected = {"seed": declared["seed"], "pairs": declared["pairs"]}
        if declared["pool"] is None:
            expected["synthetic_mode"] = None
        else:
            expected["synthetic_mode"] = "pcr_jackpot_umi_v1"
            expected["umi_pool"] = declared["pool"]
            expected["umi_molecule_count"] = declared["molecules"]
        for key, value in expected.items():
            if manifest.get(key) != value:
                problems.append(f"V1: {name} field {key}")
        entry = manifests[name]
        if entry["declared"] != declared:
            problems.append(f"V5: {name} declared parameters differ")
        if entry["manifest_sha256"] != fingerprint(case / "manifest.json"):
            problems.append(f"V5: {name} manifest digest differs")
        for relative, digest in entry["files"].items():
            if manifest["sha256"].get(relative) != digest:
                problems.append(f"V5: {name} manifest file digest {relative}")
            if fingerprint(case / relative) != digest:
                problems.append(f"V1: {name} read digest {relative}")
    for row in rows:
        kind = row["kind"]
        if kind in ("dense", "repeat"):
            expected_case = case_name("jackpot", DENSE_MOLECULES, row["seed"])
        elif kind == "mixture":
            expected_case = case_name("mixture", MIXTURE_MOLECULES, row["seed"])
        else:
            expected_case = case_name(None, None, row["seed"])
        if row["case"] != expected_case:
            problems.append(f"V1: {row['label']} case {row['case']}")

    # V2: repeats.
    for arm in ("clamp", "retain2"):
        name = case_name("jackpot", DENSE_MOLECULES, DENSE_SEEDS[0])
        repeat = out_dir / f"{arm}-r-s{DENSE_SEEDS[0]}" / f"{name}.fasta"
        original = out_dir / f"{arm}-s{DENSE_SEEDS[0]}" / f"{name}.fasta"
        if fingerprint(repeat) != fingerprint(original):
            problems.append(f"V2: repeat differs for {arm}")

    # V3: no-UMI mutual identity.
    noumi_name = case_name(None, None, NOUMI_SEED)
    noumi = [out_dir / f"{arm}-noumi" / f"{noumi_name}.fasta" for arm in ARMS]
    if len({fingerprint(path) for path in noumi}) != 1:
        problems.append("V3: no-UMI arms are not pairwise identical")

    # Re-score every FASTA with the unchanged canonical scorer.
    per_case = {}
    for seed in DENSE_SEEDS:
        case = Path(args.data_root) / case_name("jackpot", DENSE_MOLECULES, seed)
        truth = truth_sequence(case)
        words = canonical_kmers(truth)
        per_case[seed] = {}
        for arm in ARMS:
            output = out_dir / f"{arm}-s{seed}" / f"{case.name}.fasta"
            scored = score_output(case, output)
            added = []
            if arm == FIXED:
                baseline = out_dir / f"{BASELINE}-s{seed}" / f"{case.name}.fasta"
                for sequence in added_contigs(baseline, output):
                    added.append({
                        "len": len(sequence),
                        "sha256": hashlib.sha256(sequence.encode()).hexdigest(),
                        "truth_support": truth_support(sequence, words),
                        "molecule": molecule_support(case, sequence, truth,
                                                     "dense")})
            scored["added_contig_count"] = len(added)
            scored["added_contigs"] = added
            per_case[seed][arm] = scored
    for seed in MIXTURE_SEEDS:
        case = Path(args.data_root) / case_name("mixture", MIXTURE_MOLECULES, seed)
        truth = truth_sequence(case)
        words = canonical_kmers(truth)
        per_case[seed] = {}
        for arm in ARMS:
            output = out_dir / f"{arm}-mix-s{seed}" / f"{case.name}.fasta"
            scored = score_output(case, output)
            added = []
            if arm == FIXED:
                baseline = out_dir / f"{BASELINE}-mix-s{seed}" / f"{case.name}.fasta"
                for sequence in added_contigs(baseline, output):
                    added.append({
                        "len": len(sequence),
                        "sha256": hashlib.sha256(sequence.encode()).hexdigest(),
                        "truth_support": truth_support(sequence, words),
                        "molecule": molecule_support(case, sequence, truth,
                                                     "mixture")})
            scored["added_contig_count"] = len(added)
            scored["added_contigs"] = added
            per_case[seed][arm] = scored

    # V4: informative baselines.
    for seed in DENSE_SEEDS:
        if per_case[seed]["off"]["truth31_union_recovery"] < 0.5:
            problems.append(f"V4: dense {seed} off is below 0.5")
            break
    for seed in MIXTURE_SEEDS:
        if per_case[seed]["off"]["truth31_union_recovery"] < 0.3:
            problems.append(f"V4: mixture {seed} off is below 0.3")
            break

    problems.extend(journal_problems(journal_events(out_dir)))

    decision = decide(per_case, problems)
    summary = json.loads((out_dir / "summary.json").read_text())
    summary_decision = summary["decision"]["verdict"]
    for seed in per_case:
        for arm in ARMS:
            recorded = summary["per_case"][str(seed)][arm]["truth31_union_recovery"]
            rederived = per_case[seed][arm]["truth31_union_recovery"]
            if abs(recorded - rederived) > 1e-12:
                problems.append(f"T disagreement {seed}/{arm}: "
                                f"{recorded} vs {rederived}")
    decision_agrees = summary_decision == decision["verdict"]
    if not decision_agrees:
        problems.append(f"decision disagreement: summary {summary_decision} "
                        f"verifier {decision['verdict']}")
    report = {
        "schema": "ivanka.25131-repair-v21.verify.v1",
        "problems": problems,
        "problems_count": len(problems),
        "verdict": decision["verdict"],
        "summary_decision": summary_decision,
        "decision_agrees": decision_agrees,
        "conditions": decision["conditions"],
        "repair_set": decision["repair_set"],
        "repaired": decision["repaired"],
        "healthy_seeds": decision["healthy_seeds"],
        "healthy_clean": decision["healthy_clean"],
        "mixture_added_contigs": decision["mixture_added_contigs"],
        "per_case_T": {str(seed): {arm: per_case[seed][arm]["truth31_union_recovery"]
                                   for arm in ARMS}
                       for seed in per_case},
    }
    Path(args.report).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
