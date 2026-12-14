"""One fixed assembler per branch: no selector or reference dependency."""
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
import subprocess
from micall.utils.work_dir import WorkDir


ASSEMBLER = "/usr/local/bin/skesa"
CONTIGS_FASTA = "skesa-contigs.fa"
# Exact terminal diagnostics of the pinned SKESA CLI (2.5.1).
NO_CONTIGS = b"Was not able to assemble anything"
TOO_SHORT = b"Reads are too short for selected minimal kmer length"
VECTOR_RETRY = ("--vector_percent", "1.0")


def _last_line(log_path: Path) -> bytes:
    with log_path.open("rb") as log:
        log.seek(max(0, log.seek(0, 2) - 512))
        lines = log.read().splitlines()
    return lines[-1].strip() if lines else b""


def _run(argv, work: Path, log_path: Path) -> None:
    with log_path.open("ab") as log:
        subprocess.run(argv, check=True, cwd=work, env=None,
                       stdout=log, stderr=subprocess.STDOUT)


def assemble(first: Path, second: Path, seeds: Path | None) -> Path:
    """Run the pinned skesa CLI on the current paired reads.

    ``seeds`` is accepted only for the common denovo bridge signature: skesa
    has no seed, reference, truth or evaluator argument, and none is passed.
    The comma-separated --reads value preserves the two mates in order.
    """
    # ``seeds`` is deliberately ignored: the assembly must not depend on
    # contigs derived from any reference or prior/truth information.
    parent = WorkDir.get()
    for leftover in parent.glob("assembly_*"):
        rmtree(leftover, ignore_errors=True)
    work = Path(mkdtemp(dir=parent, prefix="assembly_"))
    output = work / CONTIGS_FASTA
    argv = [ASSEMBLER, "--reads", f"{first},{second}",
            "--contigs_out", str(output), "--cores", "2", "--memory", "4"]
    log_path = work / "assembler.log"
    while True:
        try:
            _run(argv, work, log_path)
            break
        except subprocess.CalledProcessError as exc:
            diagnostic = _last_line(log_path)
            if (exc.returncode == 1 and not output.exists()
                    and diagnostic == NO_CONTIGS):
                # The pinned SKESA source throws this exact error for zero
                # contigs. Its CLI exits 1 without producing the requested
                # FASTA in that case. Any other failure, output collision or
                # truncated diagnostic is fatal.
                output.touch()
                break
            if (exc.returncode == 1 and not output.exists()
                    and diagnostic == TOO_SHORT
                    and VECTOR_RETRY[0] not in argv):
                # SKESA's own vector detection can clip every read of an
                # already-trimmed amplicon input to nothing. One bounded
                # retry with vector detection disabled is recorded in the
                # same log; all other failures stay fatal.
                with log_path.open("ab") as log:
                    log.write(b"RETRY: " + diagnostic + b"\n"
                              b"RETRY: rerunning with --vector_percent 1.0\n")
                argv = argv + list(VECTOR_RETRY)
                continue
            raise
    if not output.is_file():
        raise RuntimeError("skesa completed without the expected FASTA")
    return output
