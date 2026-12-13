"""Generate, run and seal the declared cap-binding arms, then score.

Phases are strictly ordered: generate the declared cases, run every arm with
only read paths, seal all outputs by digest, and only then open hidden truth
for post hoc scoring and trace parsing. The assembler never receives truth,
labels, a seed argument or an environment. This is benchmark analysis, not an
integrated MiCall panel.
"""
import argparse
import hashlib
import json
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import harness as h

ARMS = ("off", "on64", "trace", "on128")
BIN = {arm: h.EVIDENCE / "bin" / f"ivanka-{arm}" for arm in ARMS}

TARGET = 17000
DEEP_SEEDS = tuple(range(17130, 17136))   # 40000 pairs, cap 64 binds broadly
REF_SEEDS = (17136, 17137)                # 20000 pairs
DENSE_SEEDS = (TARGET,) + DEEP_SEEDS + REF_SEEDS
NOUMI_SEED = 17138
MOLECULES = 520
PAIRS = {TARGET: 20000, **{seed: 40000 for seed in DEEP_SEEDS},
         **{seed: 20000 for seed in REF_SEEDS}}
TARGET_DELTA_PIN = -56.02240896358671
TARGET_PINS = {
    "reads/R1.fastq.gz": "f1ccb1969ec810e5ff6e6ad311f90ffa424b1c08dc6abc6180aa0f3663868631",
    "reads/R2.fastq.gz": "96e6070e8f777b4c9967244de214f1699857d8b999f3510d306872f721990a07",
    "hidden-truth/haplotypes.fasta": "f67f32dfbae96863cb0cf5f7ffadea3a7932577174ffd28dc5c4a16ee81456d1",
    "hidden-truth/molecule-labels.json": "c7d5530586ad117ab9c1a74d9851cce8a0cca85c987231c8389b61ab17e5d52e",
}

SOURCE_PINS = {
    "benchmarks/expanded/synthetic.py":
        "4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919",
    "benchmarks/expanded/score.py":
        "95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15",
    "benchmarks/raw_multitruth_alignment.py":
        "59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973",
    "benchmarks/expanded/pcr_jackpot_umi_molecule.py":
        "c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590",
    "Cargo.toml":
        "b8c714d5ba34701d59e381f6fb9679df29158a6b3b407bd7ec2da9a32d2c68ca",
}
BINARY_PINS = {
    "off": "19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a",
    "on64": "f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4",
    "trace": "e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65",
    "on128": "81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f",
}

RUNS = h.OUT / "runs.jsonl"
SEAL = h.OUT / "SEAL.sha256"
SUMMARY = h.OUT / "summary.json"
TRACE = h.OUT / "trace.json"

COPY = re.compile(r"^COPYDIST entries=(\d+) cap=(\d+) maxcopies=(\d+) over=(\d+)")
INSERT = re.compile(r"^INSERTTRACE .*decided=(\d+)")
SEED = re.compile(
    r"^SEEDDEC k=(\S+) reads=(\d+) cap=(\d+) entries=(\d+) molecules=(\d+) "
    r"coordinates=(\d+) maxcopies=(\d+) over=(\d+) reason=(\S+)")
EXT = re.compile(
    r"^EXTDEC cap=(\d+) entries=(\d+) molecules=(\d+) coordinates=(\d+) "
    r"maxcopies=(\d+) over=(\d+) reason=(\S+)")


def case_for(panel, seed):
    if panel == "noumi":
        return h.DATA / "noumi" / h.noumi_case_name(seed)
    return h.DATA / "dense" / h.case_name("jackpot", MOLECULES, seed)


def arms_for(panel, seed):
    if panel == "noumi":
        return ("off", "on64")
    return ARMS


def tasks():
    for seed in DENSE_SEEDS:
        for arm in arms_for("dense", seed):
            yield arm, "dense", seed
    for arm in arms_for("noumi", NOUMI_SEED):
        yield arm, "noumi", NOUMI_SEED


def phase_pins():
    checks = {}
    for relative, digest in SOURCE_PINS.items():
        actual = h.sha256_file(h.HARNESS / relative)
        checks[f"source:{relative}"] = {"declared": digest, "actual": actual,
                                        "ok": actual == digest}
    for arm, digest in BINARY_PINS.items():
        actual = h.sha256_file(BIN[arm])
        checks[f"binary:{arm}"] = {"declared": digest, "actual": actual,
                                   "ok": actual == digest}
    path = h.OUT / "pins.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(checks, indent=1, sort_keys=True) + "\n")
    failed = [name for name, check in checks.items() if not check["ok"]]
    print(f"pins: {len(checks) - len(failed)}/{len(checks)} ok"
          + (f"; FAILED {failed}" if failed else ""))
    return not failed


def phase_generate():
    manifests = {}
    for seed in DENSE_SEEDS:
        manifest = h.ensure_case(h.DATA / "dense", MOLECULES, seed, PAIRS[seed],
                                 pool="jackpot")
        manifests[f"dense/{case_for('dense', seed).name}"] = manifest
    manifest = h.ensure_noumi_case(h.DATA / "noumi", NOUMI_SEED)
    manifests[f"noumi/{case_for('noumi', NOUMI_SEED).name}"] = manifest
    target = manifests[f"dense/{case_for('dense', TARGET).name}"]["sha256"]
    for relative, digest in TARGET_PINS.items():
        if target.get(relative) != digest:
            raise SystemExit(f"target pin mismatch {relative}: {target.get(relative)}")
    path = h.OUT / "case-manifests.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifests, indent=1, sort_keys=True) + "\n")
    print(f"generated/verified {len(manifests)} cases; seed-17000 pins match")
    return True


def phase_run(jobs=2):
    h.OUT.mkdir(parents=True, exist_ok=True)
    recorded = {h.record_key(record): record for record in h.read_records(RUNS)}
    todo = []
    for arm, panel, seed in tasks():
        case = case_for(panel, seed)
        key = (arm, panel, case.name)
        if key in recorded:
            record = recorded[key]
            current = {rel: h.sha256_file(case / rel)
                       for rel in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
            if (current == record["reads_sha256"]
                    and record["binary_sha256"] == h.sha256_file(BIN[arm])):
                continue
        todo.append((arm, panel, seed))
    print(f"run: {len(todo)} pending, {len(recorded)} recorded")
    lock = threading.Lock()

    def execute(task):
        arm, panel, seed = task
        case = case_for(panel, seed)
        output = h.OUT / arm / panel / f"{case.name}.fasta"
        log_path = h.OUT / "logs" / arm / panel / f"{case.name}.log"
        record = h.run_arm(BIN[arm], case, output, log_path)
        record.update({"arm": arm, "panel": panel, "seed": seed})
        with lock:
            h.append_record(RUNS, record)
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for record in pool.map(execute, todo):
            print(f"  {record['arm']:5s} {record['panel']:7s} "
                  f"{record['case']:34s} rc={record['rc']} "
                  f"{record['elapsed_seconds']:8.3f}s {record['output_sha256']}")
    records = h.read_records(RUNS)
    return len(records) == len(list(tasks())) and all(r["rc"] == 0 for r in records)


def phase_seal():
    records = h.read_records(RUNS)
    expected = {(arm, panel, case_for(panel, seed).name)
                for arm, panel, seed in tasks()}
    got = {h.record_key(record) for record in records}
    if expected - got:
        raise SystemExit(f"seal: missing arms {sorted(expected - got)}")
    if len(got) != len(records):
        raise SystemExit("seal: duplicate run records")
    lines = []
    for record in sorted(records, key=h.record_key):
        if record["rc"] != 0 or not record["output_sha256"]:
            raise SystemExit(f"seal: failed arm {h.record_key(record)}")
        path = h.OUT / record["arm"] / record["panel"] / f"{record['case']}.fasta"
        if h.sha256_file(path) != record["output_sha256"]:
            raise SystemExit(f"seal: digest mismatch {path}")
        lines.append(f"{record['output_sha256']}  {record['arm']}/"
                     f"{record['panel']}/{record['case']}.fasta")
    SEAL.write_text("\n".join(lines) + "\n")
    print(f"sealed {len(lines)} outputs")
    return True


def score_output(case, output):
    from benchmarks.expanded.pcr_jackpot_umi_molecule import canonical_kmers
    from benchmarks.expanded.score import read_fasta
    from benchmarks.raw_multitruth_alignment import score_panel
    case = Path(case)
    panel = h.readonly_truth(case)
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    truth_words = canonical_kmers(panel[0][1])
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0),
            "truth31_union_recovery": (
                len(truth_words & covered) / len(truth_words)
                if truth_words else 0.0),
            "truth31_lost": len(truth_words - covered),
            "truth31_gained": len(covered - truth_words),
            "contig_31mers": len(covered),
            "contig_31mers_sha256": hashlib.sha256(
                "\n".join(sorted(covered)).encode()).hexdigest()}


def rotation_offset(off, on):
    from benchmarks.expanded.score import read_fasta
    left = "".join(read_fasta(off)) if Path(off).is_file() else ""
    right = "".join(read_fasta(on)) if Path(on).is_file() else ""
    if not left or not right:
        return None
    return (left + left).find(right)


def phase_score():
    summary = {}
    for seed in DENSE_SEEDS:
        case = case_for("dense", seed)
        entry = {"panel": "dense", "seed": seed, "pairs": PAIRS[seed],
                 "arms": {}}
        for arm in arms_for("dense", seed):
            output = h.OUT / arm / "dense" / f"{case.name}.fasta"
            entry["arms"][arm] = score_output(case, output)
        off = entry["arms"]["off"]["score"]
        for value in entry["arms"].values():
            value["delta"] = value["score"] - off
        entry["contig_31mers_equal_off_on64"] = (
            entry["arms"]["off"]["contig_31mers_sha256"]
            == entry["arms"]["on64"]["contig_31mers_sha256"])
        entry["on128_equals_on64"] = (
            h.sha256_file(h.OUT / "on128" / "dense" / f"{case.name}.fasta")
            == h.sha256_file(h.OUT / "on64" / "dense" / f"{case.name}.fasta"))
        entry["on64_equals_off"] = (
            h.sha256_file(h.OUT / "on64" / "dense" / f"{case.name}.fasta")
            == h.sha256_file(h.OUT / "off" / "dense" / f"{case.name}.fasta"))
        entry["rotation_offset"] = rotation_offset(
            h.OUT / "off" / "dense" / f"{case.name}.fasta",
            h.OUT / "on64" / "dense" / f"{case.name}.fasta")
        summary[f"dense/{case.name}"] = entry
    case = case_for("noumi", NOUMI_SEED)
    entry = {"panel": "noumi", "seed": NOUMI_SEED, "arms": {}}
    for arm in arms_for("noumi", NOUMI_SEED):
        output = h.OUT / arm / "noumi" / f"{case.name}.fasta"
        entry["arms"][arm] = score_output(case, output)
    summary[f"noumi/{case.name}"] = entry
    SUMMARY.write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(f"scored {len(summary)} cases after sealing truth")
    return True


def parse_trace(path):
    seed = {"count": 0, "reasons": Counter(), "maxcopies": 0, "over": 0,
            "molecules": 0, "coordinates": 0}
    ext = {"count": 0, "reasons": Counter(), "maxcopies": 0, "over": 0,
           "molecules": 0, "coordinates": 0}
    copies = {"entries": None, "maxcopies": None, "over": None}
    insert = {"calls": 0, "decided": 0}
    for line in path.read_text().splitlines():
        if match := COPY.match(line):
            copies = {"entries": int(match[1]), "maxcopies": int(match[3]),
                      "over": int(match[4])}
        elif INSERT.match(line):
            insert["calls"] += 1
            insert["decided"] += int(INSERT.match(line)[1])
        elif match := SEED.match(line):
            seed["count"] += 1
            seed["reasons"][match[9]] += 1
            seed["maxcopies"] = max(seed["maxcopies"], int(match[7]))
            seed["over"] = max(seed["over"], int(match[8]))
            seed["molecules"] = max(seed["molecules"], int(match[5]))
            seed["coordinates"] = max(seed["coordinates"], int(match[6]))
        elif match := EXT.match(line):
            ext["count"] += 1
            ext["reasons"][match[7]] += 1
            ext["maxcopies"] = max(ext["maxcopies"], int(match[5]))
            ext["over"] = max(ext["over"], int(match[6]))
            ext["molecules"] = max(ext["molecules"], int(match[3]))
            ext["coordinates"] = max(ext["coordinates"], int(match[4]))
    for value in (seed, ext):
        value["reasons"] = dict(value["reasons"])
    return {"copy_distribution": copies, "insert": insert,
            "seed_decisions": seed, "extension_decisions": ext}


def phase_trace():
    records = h.read_records(RUNS)
    traced = [record for record in records if record["arm"] == "trace"]
    result = {}
    for record in traced:
        log = h.OUT / "logs" / record["arm"] / record["panel"] / (
            record["case"] + ".log")
        result[f"{record['panel']}/{record['case']}"] = parse_trace(log)
    TRACE.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(f"parsed {len(result)} trace logs")
    return True


PHASES = {
    "pins": phase_pins,
    "generate": phase_generate,
    "run": phase_run,
    "seal": phase_seal,
    "score": phase_score,
    "trace": phase_trace,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if args.phase == "run":
        ok = phase_run(args.jobs)
    else:
        ok = PHASES[args.phase]()
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
