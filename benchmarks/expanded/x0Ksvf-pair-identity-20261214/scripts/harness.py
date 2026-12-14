"""Pins, sealed case handling and bounded arm execution for the low-copy panel.

Benchmark analysis only: the assembler receives an empty environment and read
paths alone.  Truth is opened by the scoring phase after every output is
sealed.  Nothing here is a production path or an integrated MiCall panel.
"""
import gzip
import hashlib
import io
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
HARNESS = Path(os.environ.get("IVANKA_SOURCE",
                             EVIDENCE.parent / "ivanka")).resolve()
DATA = EVIDENCE.parent / "data"
OUT = EVIDENCE / "out"
LOGS = EVIDENCE / "logs"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))
if str(HARNESS / "benchmarks") not in sys.path:
    sys.path.insert(1, str(HARNESS / "benchmarks"))

WALL_TIMEOUT = 900
MAX_AS = 4_000_000_000
MAX_CPU = 2400

DNA = "ACGT"
COMP = str.maketrans("ACGT", "TGCA")
UMI_LENGTH = 12


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


fingerprint = sha256_file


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
    return " ".join(f"UB:Z:{umi}" if token.startswith("UB:Z:") else token
                    for token in header.split())


def encode_umi(index):
    chars = []
    for _ in range(UMI_LENGTH):
        chars.append(DNA[index % 4])
        index //= 4
    return "".join(chars)


def dense_molecule_umis(records):
    """Reproduce the assembler's UMI-to-dense-id map: first appearance order."""
    ids = {}
    umis = []
    for header, _seq, _plus, _qual in records:
        umi = umi_of(header)
        if umi not in ids:
            ids[umi] = len(ids)
            umis.append(umi)
    return umis


def pair_rng(case_key, index, salt=""):
    digest = hashlib.sha256(f"{case_key}:{index}:{salt}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def mutate_umi(umi, value):
    position = value % len(umi)
    choices = DNA.replace(umi[position], "")
    base = choices[(value // len(umi)) % len(choices)]
    return umi[:position] + base + umi[position + 1:]


def fresh_mutation(umi, value, used, origin):
    """One-base mutation whose value is not already claimed by another origin.

    ``used`` maps every emitted UMI to its original molecule.  A repeated UMI
    within one origin is harmless (it is still that molecule); a cross-origin
    repeat would make the post hoc origin join ambiguous, so it is avoided.
    Falls back to the unchanged UMI only after all 36 single-base variants
    collide, which is recorded by the caller.
    """
    candidate = mutate_umi(umi, value)
    for step in range(36):
        candidate = mutate_umi(umi, value + step)
        owner = used.get(candidate)
        if owner is None or owner == origin:
            return candidate, True
    return umi, False


def label_case(source, destination, new_umis, transform, note, extra=None):
    """Write a derived case whose reads differ from the source only in UB:Z."""
    source = Path(source)
    destination = Path(destination)
    manifest_path = destination / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("transform") != transform
                or manifest.get("source_manifest_sha256")
                != fingerprint(source / "manifest.json")):
            raise ValueError(f"existing derived case differs: {destination}")
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            if fingerprint(destination / relative) != manifest["sha256"][relative]:
                raise ValueError(f"derived read digest mismatch: {destination}")
        return manifest
    if destination.is_dir():
        import shutil
        shutil.rmtree(destination)
    first = read_fastq(source / "reads" / "R1.fastq.gz")
    second = read_fastq(source / "reads" / "R2.fastq.gz")
    if len(first) != len(second) or len(first) != len(new_umis):
        raise ValueError(f"pair count mismatch for {source}")
    out_first, out_second = [], []
    for (left, right), umi in zip(zip(first, second), new_umis):
        if umi_of(left[0]) != umi_of(right[0]):
            raise ValueError("mate UMI mismatch in source")
        out_first.append((with_umi(left[0], umi), *left[1:]))
        out_second.append((with_umi(right[0], umi), *right[1:]))
    write_fastq(destination / "reads" / "R1.fastq.gz", out_first)
    write_fastq(destination / "reads" / "R2.fastq.gz", out_second)
    truth_out = destination / "hidden-truth"
    truth_out.mkdir(parents=True, exist_ok=True)
    for name in ("haplotypes.fasta", "molecule-labels.json"):
        (truth_out / name).write_bytes((source / "hidden-truth" / name).read_bytes())
    manifest = json.loads((source / "manifest.json").read_text())
    manifest.update({
        "pairs": len(out_first),
        "umi_molecule_count": len(set(new_umis)),
        "transform": transform,
        "transform_note": (
            "UB:Z UMI header token only; read names, sequences and qualities "
            "unchanged; hidden truth copied byte-identically; source molecule "
            "labels describe the pre-transform origin"),
        "source": source.name,
        "source_manifest_sha256": fingerprint(source / "manifest.json"),
        "hidden_truth_file": "hidden-truth/haplotypes.fasta",
        "molecule_labels_file": "hidden-truth/molecule-labels.json",
        "sha256": {
            "reads/R1.fastq.gz": fingerprint(destination / "reads" / "R1.fastq.gz"),
            "reads/R2.fastq.gz": fingerprint(destination / "reads" / "R2.fastq.gz"),
        },
        **(extra or {}),
    })
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def verify_label_case(source, destination, expected_transform):
    """Prove the derived case differs from its source in UB:Z tokens only."""
    source = Path(source)
    destination = Path(destination)
    manifest = json.loads((destination / "manifest.json").read_text())
    if manifest.get("transform") != expected_transform:
        raise ValueError(f"not a {expected_transform} case: {destination}")
    if manifest.get("source") != source.name:
        raise ValueError(f"wrong source recorded: {destination}")
    if (manifest.get("source_manifest_sha256")
            != fingerprint(source / "manifest.json")):
        raise ValueError(f"source manifest digest mismatch: {destination}")
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if manifest["sha256"][relative] != fingerprint(destination / relative):
            raise ValueError(f"derived read digest mismatch: {destination}/{relative}")
    for name in ("haplotypes.fasta", "molecule-labels.json"):
        if ((source / "hidden-truth" / name).read_bytes()
                != (destination / "hidden-truth" / name).read_bytes()):
            raise ValueError(f"hidden truth changed by transform: {destination}/{name}")
    src1 = read_fastq(source / "reads" / "R1.fastq.gz")
    src2 = read_fastq(source / "reads" / "R2.fastq.gz")
    dst1 = read_fastq(destination / "reads" / "R1.fastq.gz")
    dst2 = read_fastq(destination / "reads" / "R2.fastq.gz")
    if not (len(src1) == len(src2) == len(dst1) == len(dst2)):
        raise ValueError(f"record count changed by transform: {destination}")
    for index, (a, b, c, d) in enumerate(zip(src1, src2, dst1, dst2)):
        if without_umi(c[0]) != without_umi(a[0]) or c[1:] != a[1:]:
            raise ValueError(f"R1 record {index} changed beyond UB:Z")
        if without_umi(d[0]) != without_umi(b[0]) or d[1:] != b[1:]:
            raise ValueError(f"R2 record {index} changed beyond UB:Z")
        if umi_of(c[0]) != umi_of(d[0]):
            raise ValueError(f"mate UMI mismatch after transform at {index}")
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
