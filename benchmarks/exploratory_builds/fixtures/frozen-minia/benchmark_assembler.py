"""One fixed assembler per branch: no selector or reference dependency."""
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
import gzip
import subprocess
from micall.utils.work_dir import WorkDir


ASSEMBLER = "/usr/local/bin/minia"
BOTH_MATES = "both_mates.fastq"
CONTIGS_FASTA = "minia.contigs.fa"
KMER_SIZE = 31
_COMPLEMENT = str.maketrans("ACGTacgtNn", "TGCAtgcaNn")


def _reader(path: Path):
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt")
    return path.open(encoding="utf-8")


def _record(source):
    header = source.readline()
    if not header:
        return None
    seq, plus, quality = (source.readline() for _ in range(3))
    if (not header.startswith("@") or not plus.startswith("+")
            or not seq or not quality
            or len(seq.rstrip("\r\n")) != len(quality.rstrip("\r\n"))):
        raise ValueError("invalid or truncated paired FASTQ")
    return header, seq, plus, quality


def interleave_pairs(left: Path, right: Path, dest: Path) -> None:
    """Interleave both source mates in original order; refuse truncation."""
    with _reader(left) as first, _reader(right) as second, dest.open("x") as out:
        while True:
            mate1, mate2 = _record(first), _record(second)
            if mate1 is None and mate2 is None:
                return
            if mate1 is None or mate2 is None:
                raise ValueError("unequal FASTQ mate counts")
            out.writelines(mate1)
            out.writelines(mate2)


def _contigs(path: Path):
    contigs = []
    current = None
    with Path(path).open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if current is not None:
                    contigs.append("".join(current))
                current = []
            else:
                if current is None:
                    raise ValueError(
                        "FASTA sequence before the first header at line %d"
                        % number)
                current.append(line)
    if current is not None:
        contigs.append("".join(current))
    return tuple(contigs)


def contig_content_multiset(path: Path):
    """Return the order-independent multiset of FASTA contig sequences.

    Each entry is ``(length, sequence)`` and duplicates are preserved, so a
    reordered or rewrapped but equal assembly compares equal while a changed
    base, a truncated contig or a missing duplicate still differs.  Headers
    and order are ignored.  Byte identity is deliberately not used to compare
    Minia output.

    Use this for controlled runs (for example one core).  In parallel runs
    Minia's scheduling-dependent graph simplification can choose different
    contig paths: on the real R001 pair, six comparisons of fresh and donor
    runs at the default thread count all had 1780 contigs and 97 318 nt with
    equal length and 31-mer multisets, yet 591 of 1780 contig sequences
    differed in every pair.  ``same_stable_assembly`` describes that case;
    exact content equality must not be claimed for it.
    """
    return tuple(sorted((len(sequence), sequence)
                        for sequence in _contigs(path)))


def same_contig_content(first: Path, second: Path) -> bool:
    """Compare two FASTA assemblies by exact content, not bytes."""
    return contig_content_multiset(first) == contig_content_multiset(second)


def _reverse_complement(sequence: str) -> str:
    return sequence.translate(_COMPLEMENT)[::-1]


def canonical_kmer_multiset(path: Path, k: int = KMER_SIZE):
    """Count canonical k-mers over all contigs, orientation-independently."""
    if k < 1:
        raise ValueError("k must be positive")
    counts = {}
    for sequence in _contigs(path):
        sequence = sequence.upper()
        for start in range(len(sequence) - k + 1):
            kmer = sequence[start:start + k]
            canonical = min(kmer, _reverse_complement(kmer))
            counts[canonical] = counts.get(canonical, 0) + 1
    return tuple(sorted(counts.items()))


def stable_assembly_content(path: Path, k: int = KMER_SIZE):
    """Return the observed parallel-run invariants of one Minia assembly.

    The sorted contig lengths and the canonical k-mer multiset at the
    assembler's k describe the assembled graph content without depending on
    how a parallel run partitioned it into contigs.  This is an empirical
    stability property, not a determinism proof.
    """
    return (tuple(sorted(map(len, _contigs(path)))),
            canonical_kmer_multiset(path, k))


def same_stable_assembly(first: Path, second: Path, k: int = KMER_SIZE) -> bool:
    """Compare parallel-run invariants (lengths and canonical k-mers)."""
    return stable_assembly_content(first, k) == stable_assembly_content(second, k)


def assemble(first: Path, second: Path, seeds: Path | None) -> Path:
    """Run the pinned minia CLI on both original paired reads.

    ``seeds`` is accepted only for the common denovo bridge signature: minia
    has no seed, reference, truth or evaluator argument, and none is passed.
    The two mates are interleaved losslessly because minia consumes one FASTQ.
    """
    parent = WorkDir.get()
    for leftover in parent.glob("assembly_*"):
        rmtree(leftover, ignore_errors=True)
    work = Path(mkdtemp(dir=parent, prefix="assembly_"))
    reads = work / BOTH_MATES
    interleave_pairs(first, second, reads)
    output = work / CONTIGS_FASTA
    argv = [ASSEMBLER, "-in", str(reads), "-kmer-size", str(KMER_SIZE),
            "-abundance-min", "3", "-out", str(work / "minia")]
    with (work / "assembler.log").open("wb") as log:
        subprocess.run(argv, check=True, cwd=work, env=None,
                       stdout=log, stderr=subprocess.STDOUT)
    if not output.is_file():
        raise RuntimeError("minia completed without the expected FASTA")
    return output
