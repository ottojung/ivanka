"""Minia adapter tests: fixed, reference-blind commands on exact paired reads."""
from pathlib import Path
import gzip
import subprocess

import pytest

from micall.core import benchmark_assembler as adapter
from micall.core.denovo import denovo
from micall.utils.work_dir import WorkDir


TOOL = "/usr/local/bin/minia"
BANNED = ("--seeds", "--sra_run", "--targets", "--reference", "--ref",
          "--genome")


def sample_reads(tmp_path):
    first, second = tmp_path / "R1.fastq", tmp_path / "R2.fastq"
    for path, mate in ((first, 1), (second, 2)):
        path.write_text(f"@sample/{mate}\n" + "ACGT" * 40
                        + "\n+\n" + "I" * 160 + "\n")
    return first, second


def fake_minia(calls, content=">contig\nACGT\n", write_output=True):
    def run(argv, **kwargs):
        calls.append((list(map(str, argv)), kwargs))
        if write_output:
            output = Path(kwargs["cwd"]) / adapter.CONTIGS_FASTA
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(content)
        return subprocess.CompletedProcess(argv, 0)
    return run


def test_only_fixed_minia_command_is_invoked(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia(calls))
    with WorkDir.using(tmp_path):
        output = adapter.assemble(first, second, None)
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv == [TOOL, "-in", str(Path(kwargs["cwd"]) / adapter.BOTH_MATES),
                    "-kmer-size", "31", "-abundance-min", "3",
                    "-out", str(Path(kwargs["cwd"]) / "minia")]
    assert output == Path(kwargs["cwd"]) / adapter.CONTIGS_FASTA
    assert output.read_text() == ">contig\nACGT\n"
    assert kwargs["check"] is True
    assert kwargs["env"] is None
    assert kwargs["stdout"] is not None
    assert (Path(kwargs["cwd"]) / "assembler.log").is_file()


def test_both_mates_are_interleaved_in_original_order(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia([]))
    with WorkDir.using(tmp_path):
        output = adapter.assemble(first, second, None)
    reads = (output.parent / adapter.BOTH_MATES).read_text().splitlines()
    assert [line for line in reads if line.startswith("@")] == [
        "@sample/1", "@sample/2"]


def test_gzipped_mates_are_read_without_truncation(tmp_path, monkeypatch):
    first, second = tmp_path / "R1.fastq.gz", tmp_path / "R2.fastq.gz"
    with gzip.open(first, "wt") as out:
        out.write("@r1/1\nACGT\n+\nIIII\n")
    with gzip.open(second, "wt") as out:
        out.write("@r1/2\nACGT\n+\nIIII\n")
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia([]))
    with WorkDir.using(tmp_path):
        adapter.assemble(first, second, None)
    work = max(tmp_path.glob("assembly_*"))
    assert (work / adapter.BOTH_MATES).read_text().count("@") == 2


def test_unequal_mate_counts_fail_closed(tmp_path):
    first, second = sample_reads(tmp_path)
    with second.open("a") as out:
        out.write("@extra/2\nACGT\n+\nIIII\n")
    with WorkDir.using(tmp_path), pytest.raises(
        ValueError, match="unequal FASTQ mate counts"
    ):
        adapter.interleave_pairs(first, second, tmp_path / "joined.fastq")


def test_seeded_contigs_never_reach_the_command(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    seeds = tmp_path / "merged.csv"
    seeds.write_text("contig\nSECRET_TRUTH_CONTIG\n")
    plain, seeded = [], []
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia(plain))
    with WorkDir.using(tmp_path):
        adapter.assemble(first, second, None)
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia(seeded))
    with WorkDir.using(tmp_path):
        adapter.assemble(first, second, seeds)
    def without_workdir(argv):
        return [arg.replace(str(Path(argv[2]).parent), "<work>") for arg in argv]

    assert without_workdir(seeded[0][0]) == without_workdir(plain[0][0])
    command = " ".join(seeded[0][0]).lower()
    assert not any(banned in command for banned in BANNED)
    assert "SECRET_TRUTH_CONTIG" not in command


def test_zero_contig_assembly_is_a_valid_empty_fasta(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia([], content=""))
    with WorkDir.using(tmp_path):
        output = adapter.assemble(first, second, None)
    assert output.is_file()
    assert output.read_text() == ""


def test_content_multiset_accepts_reordered_and_rewrapped_contigs(tmp_path):
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">one\nACGT\n>two\nTTAA\n")
    second.write_text(">two\nTT\nAA\n>one\nACGT\n")
    assert first.read_bytes() != second.read_bytes()
    assert adapter.contig_content_multiset(first) == ((4, "ACGT"), (4, "TTAA"))
    assert adapter.same_contig_content(first, second)


def test_content_multiset_rejects_a_genuine_sequence_change(tmp_path):
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">one\nACGT\n>two\nTTAA\n")
    second.write_text(">one\nACGT\n>two\nTTAT\n")
    assert not adapter.same_contig_content(first, second)


def test_content_multiset_rejects_a_missing_duplicate(tmp_path):
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">a\nACGT\n>b\nACGT\n")
    second.write_text(">a\nACGT\n")
    assert not adapter.same_contig_content(first, second)


def test_content_multiset_of_an_empty_assembly_is_empty(tmp_path):
    empty = tmp_path / "empty.fa"
    empty.write_text("")
    assert adapter.contig_content_multiset(empty) == ()


def test_content_multiset_rejects_sequence_before_a_header(tmp_path):
    malformed = tmp_path / "malformed.fa"
    malformed.write_text("ACGT\n>one\nACGT\n")
    with pytest.raises(ValueError, match="before the first header"):
        adapter.contig_content_multiset(malformed)


def test_parallel_contig_reordering_keeps_content_identity(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    raw, content = [], []
    for text in (">one\nACGT\n>two\nTTAA\n", ">two\nTTAA\n>one\nACGT\n"):
        monkeypatch.setattr(adapter.subprocess, "run",
                            fake_minia([], content=text))
        with WorkDir.using(tmp_path):
            output = adapter.assemble(first, second, None)
        raw.append(output.read_bytes())
        content.append(adapter.contig_content_multiset(output))
    # The next assemble() owns and clears the previous work directory, so
    # both values are captured before it runs.
    assert raw[0] != raw[1]
    assert content[0] == content[1]


def test_stable_assembly_accepts_reverse_complement_orientation(tmp_path):
    # An assembler may emit either orientation of the same content.  The
    # canonical k-mer multiset and the length multiset are unchanged while the
    # contig text differs, exactly as a contig-level identity cannot see.
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">a\nACGTT\n")
    second.write_text(">a\nAACGT\n")
    assert not adapter.same_contig_content(first, second)
    assert adapter.same_stable_assembly(first, second, k=3)


def test_stable_assembly_rejects_a_changed_kmer(tmp_path):
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">a\nACGTACGT\n")
    second.write_text(">a\nACGTACGA\n")
    assert not adapter.same_stable_assembly(first, second, k=3)


def test_stable_assembly_rejects_a_changed_length_multiset(tmp_path):
    first, second = tmp_path / "first.fa", tmp_path / "second.fa"
    first.write_text(">a\nACGTACGT\n")
    second.write_text(">a\nACGTAC\n>b\nGT\n")
    assert not adapter.same_stable_assembly(first, second, k=3)


def test_stable_assembly_rejects_a_nonpositive_k(tmp_path):
    contigs = tmp_path / "a.fa"
    contigs.write_text(">a\nACGT\n")
    with pytest.raises(ValueError, match="k must be positive"):
        adapter.canonical_kmer_multiset(contigs, k=0)


def test_missing_fasta_fails_closed(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    monkeypatch.setattr(adapter.subprocess, "run",
                        fake_minia([], write_output=False))
    with WorkDir.using(tmp_path), pytest.raises(
        RuntimeError, match="without the expected FASTA"
    ):
        adapter.assemble(first, second, None)


def test_failed_program_is_not_masked(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)

    def run(argv, **kwargs):
        raise subprocess.CalledProcessError(7, [TOOL])

    monkeypatch.setattr(adapter.subprocess, "run", run)
    with WorkDir.using(tmp_path), pytest.raises(subprocess.CalledProcessError):
        adapter.assemble(first, second, None)


def test_clinical_denovo_uses_the_fixed_adapter(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(adapter.subprocess, "run", fake_minia(calls))
    destination = tmp_path / "clinical-contigs.fasta"
    with WorkDir.using(tmp_path):
        denovo(first, second, destination)
    assert destination.read_text() == ">contig\nACGT\n"
    assert len(calls) == 1
    assert calls[0][0][0] == TOOL


def test_source_has_no_runtime_assembler_selector():
    root = Path(__file__).resolve().parents[2]
    for relative in ("micall/core/denovo.py", "micall/core/benchmark_assembler.py"):
        source = (root / relative).read_text()
        assert "MICALL_DENOVO_ASSEMBLER" not in source
        assert "os.environ" not in source
        assert "assembler_dispatch" not in source
