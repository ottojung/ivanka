"""Output lock (Intent 027, milestone 1): the assembler's exact output on a corpus.

Regenerates the corpus (generate.py), runs a release ivanka binary on every
case with no options (the way MiCall runs it; a targeted case uses the
options in its args.txt), on the plain-FASTQ copies, and
with eight option sets on the 2,000-pair seed-0 cases, and compares the exit
code and the SHA-256 of every output file with manifest.tsv. Any difference
fails. The produced outputs stay in the work folder for inspection.

    python -m benchmarks.output_lock.lock --binary target/release/ivanka [--update]
"""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchmarks.output_lock.generate import generate

MANIFEST = Path(__file__).resolve().parent / "manifest.tsv"
HEADER = ("# Ivanka output lock. Generated; see benchmarks/output_lock/README.md.\n"
          "# input<TAB>case<TAB>file<TAB>sha256\n"
          "# run<TAB>case<TAB>variant<TAB>exit code<TAB>output=sha256[,output=sha256]\n")
VARIANTS = {"audit": ["--unphased-snv-audit", "AUDIT"], "seeds": ["--seeds", "SEEDS"],
            "seeds-mas": ["--seeds", "SEEDS", "--mas-anchor"], "mas": ["--mas-anchor"],
            "contigs1": ["--max-contigs", "1"], "contigs3": ["--max-contigs", "3"],
            "pairs400": ["--max-pairs", "400"], "pairs120": ["--max-pairs", "120"]}


def plan(inputs):
    """(case, variant) runs in a fixed order."""
    cases = sorted({line.split("\t")[1] for line in inputs})
    plain = {line.split("\t")[1] for line in inputs if line.split("\t")[2] == "R1.fastq"}
    runs = []
    for case in cases:
        runs.append((case, "standard"))
        if case in plain:
            runs.append((case, "plain"))
        if case.endswith("-s000-p02000"):
            runs.extend((case, variant) for variant in VARIANTS)
    return runs


def run(binary, corpus, case, variant, out, timeout=600):
    """Run one locked case; return its manifest line. Outputs stay in OUT."""
    reads = Path(corpus) / case
    r1, r2 = ("R1.fastq", "R2.fastq") if variant == "plain" else ("R1.fastq.gz", "R2.fastq.gz")
    fasta = Path(out) / f"{case}.{variant}.fasta"
    audit = Path(out) / f"{case}.{variant}.audit.tsv"
    extra = VARIANTS.get(variant, [])
    if variant == "standard" and (reads / "args.txt").exists():
        # A targeted case carries its own options (benchmarks/output_lock/targeted.py).
        extra = (reads / "args.txt").read_text().split()
    options = [str(audit) if o == "AUDIT" else str(reads / "seeds.fasta") if o == "SEEDS" else o
               for o in extra]
    try:
        code = subprocess.run([binary, "--reads1", str(reads / r1), "--reads2", str(reads / r2),
                               "--output", str(fasta), *options], capture_output=True, env={},
                              timeout=timeout).returncode
        code = str(code) if code >= 0 else "signal"
    except subprocess.TimeoutExpired:
        code = "timeout"
    digests = [f"fasta={hashlib.sha256(fasta.read_bytes() if fasta.exists() else b'').hexdigest()}"]
    if audit.exists():
        digests.append(f"audit={hashlib.sha256(audit.read_bytes()).hexdigest()}")
    return f"run\t{case}\t{variant}\t{code}\t{','.join(digests)}"


def differences(expected, actual):
    """Lines only in the lock and lines only in this run, input changes first."""
    old, new = set(expected), set(actual)
    changed_inputs = sorted(line for line in new - old if line.startswith("input\t"))
    return changed_inputs, sorted(old - new), sorted(new - old)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--binary", required=True, help="a release build of ivanka")
    parser.add_argument("--work", help="folder for the corpus and outputs (default: temporary)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--update", action="store_true", help="rewrite the manifest")
    args = parser.parse_args(argv)
    work = Path(args.work or tempfile.mkdtemp(prefix="ivanka-output-lock-"))
    corpus, out = work / "corpus", work / "outputs"
    inputs = generate(corpus, args.jobs)
    out.mkdir(parents=True)
    binary = str(Path(args.binary).resolve())
    runs = plan(inputs)
    with ThreadPoolExecutor(args.jobs) as pool:
        lines = list(pool.map(lambda r: run(binary, corpus, *r, out), runs))
    actual = inputs + lines
    if args.update:
        MANIFEST.write_text(HEADER + "".join(line + "\n" for line in actual))
        print(f"wrote {len(lines)} locked runs and {len(inputs)} input digests to {MANIFEST}")
        return 0
    expected = [line for line in MANIFEST.read_text().splitlines() if not line.startswith("#")]
    changed_inputs, locked, now = differences(expected, actual)
    if changed_inputs:
        print("The corpus generator changed, so the lock no longer tests the same inputs:")
        print("\n".join("  " + line for line in changed_inputs))
        return 1
    if locked or now:
        print(f"Assembler output changed on {len(now)} locked runs (outputs kept in {out}).")
        print("Locked:\n" + "".join(f"  {line}\n" for line in locked))
        print("Now:\n" + "".join(f"  {line}\n" for line in now))
        print("If the change is intended, rerun with --update and commit manifest.tsv.")
        return 1
    print(f"{len(lines)} locked runs and {len(inputs)} inputs match the output lock")
    return 0


if __name__ == "__main__":
    sys.exit(main())
