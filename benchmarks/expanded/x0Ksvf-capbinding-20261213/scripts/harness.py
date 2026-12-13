"""Pins, sealed case handling and bounded arm execution for the v17 trace.

Benchmark analysis only: the assembler receives an empty environment and read
paths alone. Truth is opened by the scoring phase after every output is sealed.
Nothing here is a production path or an integrated MiCall panel.
"""
import gzip
import hashlib
import io
import json
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
HARNESS = EVIDENCE.parent / "ivanka"
DATA = EVIDENCE.parent / "data"
OUT = EVIDENCE / "out"
LOGS = EVIDENCE / "logs"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))
if str(HARNESS / "benchmarks") not in sys.path:
    sys.path.insert(1, str(HARNESS / "benchmarks"))

BASE_TIP = "c5af403f"
PINS = {}
BINARIES = {}

WALL_TIMEOUT = 900
MAX_AS = 4_000_000_000
MAX_CPU = 2400
JOBS = 2


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint(path):
    return sha256_file(path)


def case_name(pool, molecules, seed):
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed:03d}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed:03d}"


def noumi_case_name(seed):
    return f"pcr_jackpot-s{seed:03d}"


def _verify_case(case, declared):
    manifest = json.loads((case / "manifest.json").read_text())
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"case {case} has {key}={manifest.get(key)!r}, "
                             f"declared {value!r}")
    for relative, digest in manifest["sha256"].items():
        if sha256_file(case / relative) != digest:
            raise ValueError(f"case digest mismatch: {case}/{relative}")
    return manifest


def ensure_case(root, molecules, seed, pairs, pool="jackpot",
                insert_range=None):
    """Generate one declared UMI case, or verify an existing one's digests."""
    from benchmarks.expanded.synthetic import (
        PCR_JACKPOT_UMI_MODE, generate_case)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / case_name(pool, molecules, seed)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": pool,
                "seed": seed, "umi_molecule_count": molecules, "pairs": pairs}
    if insert_range is not None:
        declared["umi_insert_range"] = list(insert_range)
    if (case / "manifest.json").is_file():
        return _verify_case(case, declared)
    if case.is_dir():
        shutil.rmtree(case)
    generate_case(root, "pcr_jackpot", seed, pairs,
                  umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                  umi_molecules=molecules, umi_insert_range=insert_range)
    return _verify_case(case, declared)


def ensure_noumi_case(root, seed, pairs=2000):
    from benchmarks.expanded.synthetic import generate_case
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / noumi_case_name(seed)
    declared = {"family": "pcr_jackpot", "seed": seed, "pairs": pairs}
    if (case / "manifest.json").is_file():
        return _verify_case(case, declared)
    if case.is_dir():
        shutil.rmtree(case)
    generate_case(root, "pcr_jackpot", seed, pairs)
    return _verify_case(case, declared)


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
    """Deterministic gzip (mtime 0, no filename) of the transformed records."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        with gzip.GzipFile(fileobj=handle, filename="", mode="wb",
                          mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="ascii", newline="\n") as out:
                for header, seq, plus, qual in records:
                    out.write(f"{header}\n{seq}\n{plus}\n{qual}\n")


def umi_of(header):
    tokens = [token for token in header.split() if token.startswith("UB:Z:")]
    if len(tokens) != 1:
        raise ValueError(f"expected one UB:Z token: {header!r}")
    return tokens[0][len("UB:Z:"):]


def without_umi(header):
    return " ".join(token for token in header.split()
                    if not token.startswith("UB:Z:"))


def with_umi(header, umi):
    tokens = header.split()
    replaced = [f"UB:Z:{umi}" if token.startswith("UB:Z:") else token
                for token in tokens]
    return " ".join(replaced)


def encode_umi(index):
    chars = []
    for _ in range(12):
        chars.append("ACGT"[index % 4])
        index //= 4
    return "".join(chars)


def split_labels(originals):
    """Injectively relabel every pair, avoiding every original UMI."""
    used = set(originals)

    def label(index, _umi):
        candidate = encode_umi(index)
        if candidate in used:
            candidate = encode_umi(index + 1000000)
        if candidate in used:
            raise ValueError(f"split UMI collision at pair {index}")
        used.add(candidate)
        return candidate
    return label


def source_umis(source):
    return {umi_of(row[0]) for row in
            read_fastq(Path(source) / "reads" / "R1.fastq.gz")}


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
        return manifest
    if destination.is_dir():
        shutil.rmtree(destination)
    write_fastq(destination / "reads" / "R1.fastq.gz", r1_records)
    write_fastq(destination / "reads" / "R2.fastq.gz", r2_records)
    truth_dir = destination / "hidden-truth"
    truth_dir.mkdir(parents=True, exist_ok=True)
    for name in ("haplotypes.fasta", "molecule-labels.json"):
        (truth_dir / name).write_bytes((source / "hidden-truth" / name).read_bytes())
    manifest = json.loads((source / "manifest.json").read_text())
    manifest.update({
        "pairs": len(r1_records),
        "umi_molecule_count": len({umi_of(row[0]) for row in r1_records}),
        "transform": transform,
        "transform_note": ("UB:Z UMI header token only; read names, sequences "
                           "and qualities unchanged; source molecule labels "
                           "describe the pre-transform labels"),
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
    return manifest


def relabel_case(source, destination, transform, transform_name):
    """Apply transform(index, umi) -> new_umi to the UB token of both mates."""
    first = read_fastq(Path(source) / "reads" / "R1.fastq.gz")
    second = read_fastq(Path(source) / "reads" / "R2.fastq.gz")
    if len(first) != len(second):
        raise ValueError(f"mate length mismatch in {source}")
    out_first, out_second = [], []
    for index, (left, right) in enumerate(zip(first, second)):
        umi = umi_of(left[0])
        if umi_of(right[0]) != umi:
            raise ValueError(f"mate UMI mismatch at pair {index}")
        new_umi = transform(index, umi)
        out_first.append((with_umi(left[0], new_umi), left[1], left[2], left[3]))
        out_second.append((with_umi(right[0], new_umi), right[1], right[2], right[3]))
    return derived_case(source, destination, out_first, out_second,
                        transform_name)


def verify_split(source, destination):
    """Prove the derived case differs from its source in UB:Z tokens only."""
    source = Path(source)
    destination = Path(destination)
    manifest = json.loads((destination / "manifest.json").read_text())
    if manifest.get("transform") != "SPLIT":
        raise ValueError(f"not a SPLIT case: {destination}")
    if manifest.get("source") != source.name:
        raise ValueError(f"wrong source recorded: {destination}")
    if manifest.get("source_manifest_sha256") != fingerprint(source / "manifest.json"):
        raise ValueError(f"source manifest digest mismatch: {destination}")
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if manifest["sha256"][relative] != fingerprint(destination / relative):
            raise ValueError(f"derived read digest mismatch: {destination}/{relative}")
    for name in ("haplotypes.fasta", "molecule-labels.json"):
        if ((source / "hidden-truth" / name).read_bytes()
                != (destination / "hidden-truth" / name).read_bytes()):
            raise ValueError(f"hidden truth changed by transform: {destination}/{name}")
    originals = source_umis(source)
    src1 = read_fastq(source / "reads" / "R1.fastq.gz")
    src2 = read_fastq(source / "reads" / "R2.fastq.gz")
    dst1 = read_fastq(destination / "reads" / "R1.fastq.gz")
    dst2 = read_fastq(destination / "reads" / "R2.fastq.gz")
    if not (len(src1) == len(src2) == len(dst1) == len(dst2)):
        raise ValueError(f"record count changed by transform: {destination}")
    seen = set()
    for index, (a, b, c, d) in enumerate(zip(src1, src2, dst1, dst2)):
        if without_umi(c[0]) != without_umi(a[0]) or c[1:] != a[1:]:
            raise ValueError(f"R1 record {index} changed beyond UB:Z: {destination}")
        if without_umi(d[0]) != without_umi(b[0]) or d[1:] != b[1:]:
            raise ValueError(f"R2 record {index} changed beyond UB:Z: {destination}")
        umi = umi_of(c[0])
        if umi_of(d[0]) != umi:
            raise ValueError(f"mate UMI mismatch after transform: {destination}")
        if umi in originals or umi in seen:
            raise ValueError(f"UMI not fresh at pair {index}: {destination}")
        seen.add(umi)
    if len(seen) != len(dst1):
        raise ValueError(f"UMIs not unique per pair: {destination}")
    return manifest


def run_arm(binary, case, output, log_path, *, wall_timeout=WALL_TIMEOUT,
            max_as=MAX_AS, max_cpu=MAX_CPU):
    """Run one arm with an empty environment and the frozen resource limits."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    argv = [str(binary),
            "--reads1", str(Path(case) / "reads" / "R1.fastq.gz"),
            "--reads2", str(Path(case) / "reads" / "R2.fastq.gz"),
            "--output", str(output)]

    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (max_as, max_as))
        resource.setrlimit(resource.RLIMIT_CPU, (max_cpu, max_cpu))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    started = time.monotonic()
    timed_out = False
    try:
        result = subprocess.run(argv, env={}, capture_output=True, text=True,
                                check=False, timeout=wall_timeout,
                                preexec_fn=limits)
        rc, stderr, stdout = result.returncode, result.stderr, result.stdout
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = "timeout"
        stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
    elapsed = round(time.monotonic() - started, 3)
    log_path.write_text(stderr + stdout)
    record = {
        "argv": argv,
        "binary_sha256": sha256_file(binary),
        "case": Path(case).name,
        "elapsed_seconds": elapsed,
        "reads_sha256": {
            relative: sha256_file(Path(case) / relative)
            for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")},
        "rc": rc,
        "stderr_sha256": sha256_file(log_path),
        "timed_out": timed_out,
    }
    if output.is_file():
        record["output_sha256"] = sha256_file(output)
        record["bytes"] = output.stat().st_size
    else:
        record["output_sha256"] = None
        record["bytes"] = 0
    return record


def read_records(path):
    path = Path(path)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def append_record(path, record):
    with open(path, "a") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def record_key(record):
    return (record["arm"], record["panel"], record["case"])


def readonly_truth(case):
    """Open hidden truth only from the scoring phase, after sealing."""
    from benchmarks.expanded.score import reference_truths
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    return reference_truths(manifest, case / manifest["hidden_truth_file"])
