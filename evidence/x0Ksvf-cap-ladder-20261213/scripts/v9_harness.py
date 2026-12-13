"""Pins, sealed case handling and bounded arm execution for the v6 matrix.

Benchmark analysis only: the assembler receives an empty environment and read
paths alone. Truth is opened by the scoring phase after every output is sealed.
Nothing here is a production path or an integrated MiCall panel.
"""
import hashlib
import json
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
HARNESS = EVIDENCE.parent / "ivanka"
MAIN = EVIDENCE.parent / "ivanka-main"
DATA = EVIDENCE.parent / "data"
OUT = EVIDENCE / "out-v6"
LOGS = EVIDENCE / "logs"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))
if str(HARNESS / "benchmarks") not in sys.path:
    sys.path.insert(1, str(HARNESS / "benchmarks"))

V4_TIP = "b78b17df4952137f083ee7e81e422a1f4582ceee"
MAIN_COMMIT = "fa6db03c77c28711d7d73b92b8b975c6466f81b0"

# Input pins: current main identity documents and the exact v4 harness.
PINS = {
    "main:AGENTS.md":
        "75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f",
    "main:docs/intents/021-alignment-ram-qualification.md":
        "9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747",
    "v4:AGENTS.md":
        "552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d",
    "v4:docs/intents/021-alignment-ram-qualification.md":
        "9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747",
    "v4:Cargo.toml":
        "ab6f8251601e1c5dee6fa8c1e7e2321caf640de24b8db7b9b47ebde0ffb2d717",
    "v4:benchmarks/expanded/synthetic.py":
        "4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919",
    "v4:benchmarks/expanded/pcr_jackpot_umi_cap.py":
        "c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee",
    "v4:benchmarks/expanded/pcr_jackpot_umi_molecule.py":
        "c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590",
    "v4:src/assembler/reads/load/seed_counts/strand/support.rs":
        "5e4afc2843b7d6d64e4f6c75e1cea19b69583519f54b9ca58e037c301350a6b4",
    "v4:src/assembler/extension_helpers/choose/molecule/admissible.rs":
        "4c138eb2409652a8947977e66abd0905c98c30eb08adde646ee565d24c3aedaa",
}

# Sealed v4 binaries, re-hashed from the verified v4 bundle.
SEALED_BINARIES = {
    "base": "7211e21ae4d0185420283f8ffa963178e0afc5ce0af327abd1ed8ff02eec3258",
    "off": "3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd",
    "on16": "18b7da7c12cbe70b73308a9abea26873568f0fa8e65020e30bbd7d93dff661e7",
    "on32": "a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7",
    "on64": "bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83",
    "on96": "5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664",
    "on128": "f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694",
}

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


def case_name(pool, molecules, seed):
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


def ensure_case(root, molecules, seed, pairs, pool="jackpot"):
    """Generate one declared UMI case, or verify an existing one's digests."""
    from benchmarks.expanded.synthetic import (
        PCR_JACKPOT_UMI_MODE, generate_case)
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / case_name(pool, molecules, seed)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": pool,
                "seed": seed, "umi_molecule_count": molecules}
    if pool == "independent":
        declared["pairs"] = molecules
    else:
        declared["pairs"] = pairs
    if (case / "manifest.json").is_file():
        return _verify_case(case, declared)
    if case.is_dir():
        # A case without a manifest is an interrupted generation of
        # regenerable data; never resumed and never counted as evidence.
        shutil.rmtree(case)
    generate_case(root, "pcr_jackpot", seed, pairs,
                  umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                  umi_molecules=molecules)
    return _verify_case(case, declared)


def ensure_noumi_case(root, seed, pairs=2000):
    from benchmarks.expanded.synthetic import generate_case
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    case = root / noumi_case_name(seed)
    declared = {"family": "pcr_jackpot", "seed": seed, "pairs": pairs}
    if (case / "manifest.json").is_file():
        return _verify_case(case, declared)
    generate_case(root, "pcr_jackpot", seed, pairs)
    return _verify_case(case, declared)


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
