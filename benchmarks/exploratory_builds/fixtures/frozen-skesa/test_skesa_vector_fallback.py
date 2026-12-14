"""Bounded vector-detection retry for the pinned SKESA adapter.

The unmodified upstream adapter tests run unchanged alongside these
retry tests.
"""
from pathlib import Path
import subprocess

import pytest

from micall.core import benchmark_assembler as adapter
from micall.utils.work_dir import WorkDir


TOO_SHORT = b"Reads are too short for selected minimal kmer length"
NO_CONTIGS = b"Was not able to assemble anything"


def sample_reads(tmp_path):
    first, second = tmp_path / "R1.fastq", tmp_path / "R2.fastq"
    for path, mate in ((first, 1), (second, 2)):
        path.write_text(f"@sample/{mate}\n" + "ACGT" * 40
                        + "\n+\n" + "I" * 160 + "\n")
    return first, second


def scripted(calls, script, preexisting_output=None):
    def run(argv, **kwargs):
        calls.append((list(map(str, argv)), kwargs))
        action = script.pop(0)
        if action == "too-short":
            kwargs["stdout"].write(b"some log\n" + TOO_SHORT + b"\n")
            raise subprocess.CalledProcessError(1, argv)
        if action == "no-contigs":
            kwargs["stdout"].write(b"some log\n" + NO_CONTIGS + b"\n")
            raise subprocess.CalledProcessError(1, argv)
        if action == "other-error":
            kwargs["stdout"].write(b"some log\nother failure\n")
            raise subprocess.CalledProcessError(1, argv)
        output = Path(kwargs["cwd"]) / adapter.CONTIGS_FASTA
        if preexisting_output is not None:
            output.write_text(preexisting_output)
        if action == "collision":
            raise subprocess.CalledProcessError(1, argv)
        output.write_text(action)
        return subprocess.CompletedProcess(argv, 0)
    return run


def test_too_short_retries_once_with_vector_detection_disabled(
        tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run",
        scripted(calls, ["too-short", ">contig\nACGT\n"]))
    with WorkDir.using(tmp_path):
        output = adapter.assemble(first, second, None)
    assert len(calls) == 2
    assert "--vector_percent" not in calls[0][0]
    assert calls[1][0][-2:] == ["--vector_percent", "1.0"]
    assert output.read_text() == ">contig\nACGT\n"
    log = (Path(calls[1][1]["cwd"]) / "assembler.log").read_bytes()
    assert TOO_SHORT in log
    assert b"RETRY" in log


def test_other_error_is_not_retried(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run", scripted(calls, ["other-error"]))
    with WorkDir.using(tmp_path), pytest.raises(
            subprocess.CalledProcessError):
        adapter.assemble(first, second, None)
    assert len(calls) == 1


def test_too_short_with_existing_output_is_not_retried(
        tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run",
        scripted(calls, ["collision"], preexisting_output="invalid"))
    with WorkDir.using(tmp_path), pytest.raises(
            subprocess.CalledProcessError):
        adapter.assemble(first, second, None)
    assert len(calls) == 1


def test_too_short_retry_failure_is_fatal(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run", scripted(calls, ["too-short", "other-error"]))
    with WorkDir.using(tmp_path), pytest.raises(
            subprocess.CalledProcessError):
        adapter.assemble(first, second, None)
    assert len(calls) == 2


def test_at_most_one_retry(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run",
        scripted(calls, ["too-short", "too-short"]))
    with WorkDir.using(tmp_path), pytest.raises(
            subprocess.CalledProcessError):
        adapter.assemble(first, second, None)
    assert len(calls) == 2


def test_retry_zero_contig_is_valid_empty_fasta(tmp_path, monkeypatch):
    first, second = sample_reads(tmp_path)
    calls = []
    monkeypatch.setattr(
        adapter.subprocess, "run", scripted(calls, ["too-short", "no-contigs"]))
    with WorkDir.using(tmp_path):
        output = adapter.assemble(first, second, None)
    assert output.is_file()
    assert output.read_bytes() == b""
    assert len(calls) == 2
