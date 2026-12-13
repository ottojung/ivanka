#!/usr/bin/env python3
"""v5 readback: regenerate declared cases and rescore sealed outputs.

Executes no assembler arm. Verifies the pinned source bundles, regenerates
exactly the 62 declared cases, checks every read digest against the sealed
manifests, rescores the 141 declared sealed FASTA outputs with the canonical
single-truth scorer, and applies the predeclared GO/NO-GO rule.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "ivanka"
DATA = ROOT / "data"
EV = ROOT / "evidence"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.pcr_jackpot_umi_cap import score_output
from benchmarks.expanded.pcr_jackpot_umi_cap_boundary import copy_scale
from benchmarks.expanded.score import read_fasta  # noqa: E402
from benchmarks.expanded.synthetic import generate_case  # noqa: E402

HOME = Path("/workspace")
A = HOME / "6pLRGyQ1OslnekTNKrfiYi-x0Ksvf-cunning-20261213/verify"
B = HOME / "jcDc7kAV8fgD7RCNVUkZ7M-x0Ksvf-seed-gate-20261213/evidence"
C = HOME / "k091G7t08bIbeRZOQEU0Tb-hinges-x0Ksvf-repeat-20261213/evidence"

PINNED = {
    "A/SHA256SUMS": "b9df925d86357b0af0139cf717493c88ee2e0cc99832961d35adf5623a565fc0",
    "B/SHA256SUMS": "a78b0b8ad9fa3137155d2f68e5b84ef447859fba89c481e0d6681b452c92bf93",
    "B/out-v8/SEAL.sha256": "97e674e69afed117ceb2609c8c35fd8e07260a43b248b652917f464b6cda4450",
    "B/out-v8/summary.json": "3a5103d5bcf77082ea9912fded1b132487c5e05ce5b563ba3d12b615acc4f75d",
    "B/analysis-v8.txt": "1f33bd76c2847b975f1ae0746226de0ffa522355a895fc07430591c50dc23d81",
    "C/SHA256SUMS": "88a47dca3a35af647a1cffc940989c1dd1ea857656a5500960110f5a479f7be5",
    "C/out-v5/SEAL.sha256": "9f3add39f160b5d2779c644ea5e74b1538ea3019b082485993ef32f4ba99cd2e",
    "C/out-v5/summary.json": "88a6c28b4624dd6ed6ef4798b08ad09fe6320c5b329a5337c23c6e244918715d",
}
SOURCE_ROOTS = {"A": A, "B": B, "C": C}

# S1 recorded sealed digests and scores (v4 seed-1082 dense, as published).
S1_ARMS = ("off", "on32", "on64", "on96", "on128")
S1_DIGESTS = {
    "off": "d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367",
    "on32": "ab546b63160e67fad7523331f38bbb6e71b728b6c4ffc59c0edd7732ee26dde6",
    "on64": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
    "on96": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
    "on128": "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31",
}
S1_SCORES = {
    "off": 8247.986785050589,
    "on32": 8454.470369605617,
    "on64": 6449.514763576296,
    "on96": 6449.514763576296,
    "on128": 6449.514763576296,
}
S1_READS = {
    "reads/R1.fastq.gz": "7e29e0cfd945b95f8a131011a394dc00a78d1d295369377360b2a3cc473f51c6",
    "reads/R2.fastq.gz": "f937c3ad1620bfbfb95544d75bd3cc45c9dd8571ad98395f6bb661f5af08def8",
}
S2_DENSE = list(range(8192, 8204))
S3_SEEDS = list(range(1104, 1152))
TOL = 1e-6


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_checksum_file(checksum_file, base):
    problems = []
    for line in Path(checksum_file).read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        path = base / rel
        if not path.is_file():
            problems.append(f"missing {rel}")
        elif sha256(path) != digest:
            problems.append(f"digest {rel}")
    return problems


def case_name(seed):
    return f"pcr_jackpot-jackpot-m520-s{seed:03d}"


def ensure(seed):
    name = case_name(seed)
    case = DATA / name
    if (case / "manifest.json").is_file():
        return case
    DATA.mkdir(parents=True, exist_ok=True)
    generate_case(DATA, "pcr_jackpot", seed, 20000,
                  umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot",
                  umi_molecules=520)
    return case


def kmers(sequence, k=31):
    comp = str.maketrans("ACGTN", "TGCAN")
    seq = sequence.upper()
    found = set()
    for i in range(len(seq) - k + 1):
        word = seq[i:i + k]
        if any(base not in "ACGT" for base in word):
            continue
        found.add(min(word, word.translate(comp)[::-1]))
    return found


def read_kmers(case, k=31):
    found = set()
    for name in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        text = subprocess.run(["gzip", "-dc", str(case / name)],
                              capture_output=True, text=True, check=True).stdout
        lines = text.splitlines()
        for i in range(1, len(lines), 4):
            found |= kmers(lines[i], k)
    return found


def truth_sequence(case):
    manifest = json.loads((case / "manifest.json").read_text())
    return read_fasta(case / manifest["hidden_truth_file"])[0]


def main():
    problems = []
    report = {"preconditions": {}, "observables": {}}

    # P1: pinned source bundles.
    p1 = []
    for name, expected in PINNED.items():
        source, rel = name.split("/", 1)
        path = SOURCE_ROOTS[source] / rel
        if sha256(path) != expected:
            p1.append(f"pinned {name}")
    p1 += [f"A: {x}" for x in verify_checksum_file(A / "SHA256SUMS", A)]
    p1 += [f"B: {x}" for x in verify_checksum_file(B / "SHA256SUMS", B)]
    p1 += [f"C: {x}" for x in verify_checksum_file(C / "SHA256SUMS", C)]
    p1 += [f"B seal: {x}" for x in verify_checksum_file(B / "out-v8/SEAL.sha256", B / "out-v8")]
    p1 += [f"C seal: {x}" for x in verify_checksum_file(C / "out-v5/SEAL.sha256", C / "out-v5")]
    report["preconditions"]["P1"] = {"ok": not p1, "problems": p1[:20]}
    problems += [f"P1 {x}" for x in p1]

    # P2: regenerate every declared case and compare sealed manifest digests.
    sealed_b = json.loads((B / "out-v8/case-manifests.json").read_text())
    sealed_c = json.loads((C / "out-v5/case-manifests.json").read_text())
    cases = {}
    p2 = []
    for seed in sorted({1082, *S2_DENSE, *S3_SEEDS}):
        case = ensure(seed)
        cases[seed] = case
        manifest = json.loads((case / "manifest.json").read_text())
        if seed in S2_DENSE or seed == 1082:
            sealed = sealed_b[f"dense/{seed}"] if seed in S2_DENSE else sealed_b["control/1082"]
        else:
            sealed = sealed_c[case_name(seed)]
        for key in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            if manifest["sha256"][key] != sealed["sha256"][key]:
                p2.append(f"seed {seed} {key}")
    for seed in (1082,):
        manifest = json.loads((cases[seed] / "manifest.json").read_text())
        for key, digest in S1_READS.items():
            if manifest["sha256"][key] != digest:
                p2.append(f"S1 seed 1082 {key}")
    report["preconditions"]["P2_reads"] = {"ok": not p2, "problems": p2[:20],
                                           "cases": len(cases)}
    problems += [f"P2 {x}" for x in p2]

    # P4: S1 output identity.
    p4 = [arm for arm in S1_ARMS
          if sha256(A / f"diag-1082/{arm}.fasta") != S1_DIGESTS[arm]]
    report["preconditions"]["P4"] = {"ok": not p4, "mismatched_arms": p4}
    problems += [f"P4 {arm}" for arm in p4]

    # Scoring.
    scored = {}

    def score(arm, seed, source):
        key = (arm, seed)
        if key not in scored:
            if source == "A":
                output = A / f"diag-1082/{arm}.fasta"
            elif source == "B":
                name = "control-1082" if seed == 1082 else f"dense-{seed}"
                output = B / f"out-v8/{arm}/{name}.fasta"
            else:
                output = C / f"out-v5/{arm}/{case_name(seed)}.fasta"
            scored[key] = score_output(cases[seed], output)
        return scored[key]

    # P3: score reproduction.
    p3 = []
    summary_b = json.loads((B / "out-v8/summary.json").read_text())
    summary_c = json.loads((C / "out-v5/summary.json").read_text())
    b_scores = summary_b["scores"]
    c_rows = {row["case"]: row for row in summary_c["cases"]}

    def check(label, mine, recorded):
        if abs(mine - recorded) > TOL:
            p3.append(f"{label}: {mine!r} != {recorded!r}")

    s1_scores = {arm: score(arm, 1082, "A")["score"] for arm in S1_ARMS}
    for arm in S1_ARMS:
        check(f"S1/{arm}", s1_scores[arm], S1_SCORES[arm])
    s2_scores = {}
    for arm in ("off", "on32", "on64", "fix"):
        s2_scores[(arm, 1082)] = score(arm, 1082, "B")["score"]
        check(f"S2/1082/{arm}", s2_scores[(arm, 1082)], b_scores[f"{arm}/control-1082"]["score"])
    for seed in S2_DENSE:
        for arm in ("off", "on64", "fix"):
            s2_scores[(arm, seed)] = score(arm, seed, "B")["score"]
            check(f"S2/{seed}/{arm}", s2_scores[(arm, seed)], b_scores[f"{arm}/dense-{seed}"]["score"])
    s3_scores = {}
    for seed in S3_SEEDS:
        row = c_rows[case_name(seed)]
        for arm in ("off", "on64"):
            s3_scores[(arm, seed)] = score(arm, seed, "C")["score"]
            check(f"S3/{seed}/{arm}", s3_scores[(arm, seed)], row[arm]["score"])
    report["preconditions"]["P3"] = {"ok": not p3, "problems": p3[:20],
                                     "outputs_scored": len(scored)}
    problems += [f"P3 {x}" for x in p3]

    # Post-hoc truth/label identity (part of P2, after scoring).
    p2b = []
    for seed, case in cases.items():
        manifest = json.loads((case / "manifest.json").read_text())
        if seed in S2_DENSE or seed == 1082:
            sealed = sealed_b[f"dense/{seed}"] if seed in S2_DENSE else sealed_b["control/1082"]
        else:
            sealed = sealed_c[case_name(seed)]
        for key in ("hidden-truth/haplotypes.fasta", "hidden-truth/molecule-labels.json"):
            if manifest["sha256"][key] != sealed["sha256"][key]:
                p2b.append(f"seed {seed} {key}")
    report["preconditions"]["P2_truth_labels"] = {"ok": not p2b, "problems": p2b[:20]}
    problems += [f"P2b {x}" for x in p2b]

    preconditions_ok = not problems

    # Observables, evaluated only after the preconditions.
    obs = report["observables"]
    obs["O1"] = {"scores": s1_scores,
                 "delta_on64": s1_scores["on64"] - s1_scores["off"],
                 "delta_on32": s1_scores["on32"] - s1_scores["off"]}
    case1082 = cases[1082]
    truth = truth_sequence(case1082)
    off_seq = read_fasta(A / "diag-1082/off.fasta")
    on64_seq = read_fasta(A / "diag-1082/on64.fasta")
    t = kmers(truth)
    off_k = set().union(*(kmers(s) for s in off_seq))
    on_k = set().union(*(kmers(s) for s in on64_seq))
    reads_k = read_kmers(case1082)
    kept = t & off_k & on_k
    lost = (t & off_k) - on_k
    gained = (t & on_k) - off_k
    obs["O2"] = {
        "truth_kmers": len(t), "off_recovered": len(t & off_k),
        "on_recovered": len(t & on_k), "kept": len(kept), "lost": len(lost),
        "gained": len(gained), "off_only": len(off_k - on_k),
        "on_only": len(on_k - off_k),
        "f_kept": (len(kept & reads_k) / len(kept)) if kept else None,
        "f_lost": (len(lost & reads_k) / len(lost)) if lost else None,
        "unsupported": len(t - reads_k) / len(t),
    }
    comp = str.maketrans("ACGTN", "TGCAN")

    def canonical(seq):
        seq = seq.upper()
        return min(seq, seq.translate(comp)[::-1])

    off_raw, on_raw = sorted(off_seq), sorted(on64_seq)
    off_can, on_can = sorted(map(canonical, off_seq)), sorted(map(canonical, on64_seq))
    differing = off_raw != on_raw
    orientation_equal = off_can == on_can
    kmer_equal = off_k == on_k
    obs["O3"] = {"differing": differing, "orientation_equal": orientation_equal,
                 "kmer_equal": kmer_equal,
                 "exchange": differing and kmer_equal and not orientation_equal,
                 "off_lengths": [len(s) for s in off_seq],
                 "on_lengths": [len(s) for s in on64_seq]}
    obs["O4"] = {
        "on64": s2_scores[("on64", 1082)] - s2_scores[("off", 1082)],
        "fix": s2_scores[("fix", 1082)] - s2_scores[("off", 1082)],
        "fix_score": s2_scores[("fix", 1082)],
        "fix_digest_differs_from_on64":
            sha256(B / "out-v8/fix/control-1082.fasta")
            != sha256(B / "out-v8/on64/control-1082.fasta"),
    }
    dense_fix = [s2_scores[("fix", s)] - s2_scores[("off", s)] for s in S2_DENSE]
    dense_on64 = [s2_scores[("on64", s)] - s2_scores[("off", s)] for s in S2_DENSE]
    obs["O5"] = {"fix_deltas": dense_fix, "on64_deltas": dense_on64,
                 "mean_fix": sum(dense_fix) / len(dense_fix),
                 "min_fix": min(dense_fix),
                 "mean_on64": sum(dense_on64) / len(dense_on64)}
    deltas64 = [s3_scores[("on64", s)] - s3_scores[("off", s)] for s in S3_SEEDS]
    obs["O6"] = {"deltas": deltas64,
                 "all_zero": all(abs(d) <= 1e-9 for d in deltas64),
                 "differing": sum(1 for s in S3_SEEDS
                                  if sha256(C / f"out-v5/off/{case_name(s)}.fasta")
                                  != sha256(C / f"out-v5/on64/{case_name(s)}.fasta")),
                 "max_abs": max(abs(d) for d in deltas64)}
    pairs = copy_scale(case1082)
    obs["O7"] = {"per_molecule_pair_max": max(pairs),
                 "per_molecule_pair_median": sorted(pairs)[len(pairs) // 2],
                 "molecules": len(pairs)}

    # Mechanism classification.
    m1 = (not all(S1_DIGESTS[a] == S1_DIGESTS["on64"] for a in ("on64", "on96", "on128"))) \
        or obs["O7"]["per_molecule_pair_max"] > 64
    m2 = (obs["O2"]["lost"] > 0
          or obs["O2"]["on_recovered"] < obs["O2"]["off_recovered"]
          or obs["O2"]["unsupported"] > 0.2)
    m3 = (not m1) and (not m2) and kmer_equal and obs["O3"]["exchange"]
    m4 = (obs["O4"]["on64"] <= -100 and obs["O4"]["fix"] >= -50
          and obs["O4"]["fix_digest_differs_from_on64"])
    report["mechanism"] = {"M1_cap_count": m1, "M2_evidence_loss": m2,
                           "M3_path_exchange": m3, "M4_extension_attribution": m4}
    reasons = []
    if problems:
        reasons.append("precondition-failed")
    if m1:
        reasons.append("M1-cap-count-supported")
    if m2:
        reasons.append("M2-evidence-loss-supported")
    if not m3:
        reasons.append("M3-path-exchange-not-supported")
    if not m4:
        reasons.append("M4-extension-attribution-not-supported")
    if not obs["O6"]["all_zero"]:
        reasons.append("S3-control-not-neutral")
    report["go"] = not reasons
    report["reasons"] = reasons
    report["scoring_code_sha256"] = sha256(REPO / "benchmarks/raw_multitruth_alignment.py")

    (EV / "summary-v5.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

    # Artifact emission only: one record per declared reused output.
    records = []
    seal = []

    def emit(arm, seed, source, output, recorded, baseline):
        digest = sha256(output)
        result = score_output(cases[seed], output)
        rel = output.relative_to(SOURCE_ROOTS[source]).as_posix()
        records.append({"arm": arm, "seed": seed, "source": source,
                        "source_path": rel, "output_sha256": digest,
                        "score": result["score"], "recorded_score": recorded,
                        "delta": result["score"] - baseline,
                        "recorded_delta": recorded - baseline})
        seal.append(f"{digest}  {source}:{rel}")

    for arm in S1_ARMS:
        emit(arm, 1082, "A", A / f"diag-1082/{arm}.fasta", S1_SCORES[arm], S1_SCORES["off"])
    for arm in ("off", "on32", "on64", "fix"):
        emit(arm, 1082, "B", B / f"out-v8/{arm}/control-1082.fasta",
             b_scores[f"{arm}/control-1082"]["score"], b_scores["off/control-1082"]["score"])
    for seed in S2_DENSE:
        for arm in ("off", "on64", "fix"):
            emit(arm, seed, "B", B / f"out-v8/{arm}/dense-{seed}.fasta",
                 b_scores[f"{arm}/dense-{seed}"]["score"], b_scores[f"off/dense-{seed}"]["score"])
    for seed in S3_SEEDS:
        row = c_rows[case_name(seed)]
        for arm in ("off", "on64"):
            emit(arm, seed, "C", C / f"out-v5/{arm}/{case_name(seed)}.fasta",
                 row[arm]["score"], row["off"]["score"])
    (EV / "runs.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records))
    (EV / "SEAL.sha256").write_text("".join(line + "\n" for line in sorted(seal)))
    print(json.dumps({"preconditions": {k: v["ok"] for k, v in report["preconditions"].items()},
                      "mechanism": report["mechanism"], "go": report["go"],
                      "reasons": reasons,
                      "O1": obs["O1"], "O4": obs["O4"],
                      "O5": {k: obs["O5"][k] for k in ("mean_fix", "min_fix", "mean_on64")},
                      "O6": {k: obs["O6"][k] for k in ("all_zero", "differing", "max_abs")},
                      "O7": obs["O7"],
                      "O2": {k: obs["O2"][k] for k in
                             ("truth_kmers", "off_recovered", "on_recovered", "lost",
                              "gained", "unsupported")},
                      "O3": obs["O3"]}, indent=2))
    return 0 if report["go"] else 1


if __name__ == "__main__":
    sys.exit(main())
