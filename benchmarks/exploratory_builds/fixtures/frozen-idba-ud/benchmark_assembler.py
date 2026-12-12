"""One fixed assembler per branch: no selector or reference dependency."""
from os import X_OK, access
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
import subprocess
from micall.utils.work_dir import WorkDir


FQ2FA = "/usr/local/bin/fq2fa"
ASSEMBLER = "/usr/local/bin/idba_ud"
DEDICATED_IMAGE = "Containerfile.assembler-bench"


def _require_tools() -> None:
    """Fail closed before any work when the fixed assembler is unavailable.

    Only the dedicated assembler-bench image provides the pinned IDBA-UD
    binaries; the generic MiCall image contains IVA instead. Never fall back
    to another assembler, swallow the error or fabricate an empty assembly.
    """
    missing = [tool
               for tool in (FQ2FA, ASSEMBLER)
               if not (Path(tool).is_file() and access(tool, X_OK))]
    if missing:
        raise RuntimeError(
            "IDBA-UD assembler tools are missing or not executable: "
            + ", ".join(missing)
            + f"; this fixed-assembler branch requires {DEDICATED_IMAGE}")


def assemble(first: Path, second: Path, seeds: Path | None) -> Path:
    """Run the pinned idba-ud CLI on the current paired reads.

    ``seeds`` is accepted only for the common denovo bridge signature:
    idba-ud has no seed, reference, truth or evaluator argument, and none is
    passed. fq2fa derives the interleaved FASTA that idba_ud consumes from
    both original mates in order.
    """
    _require_tools()
    parent = WorkDir.get()
    for leftover in parent.glob("assembly_*"):
        rmtree(leftover, ignore_errors=True)
    work = Path(mkdtemp(dir=parent, prefix="assembly_"))
    merged = work / "idba-reads.fa"
    outdir = work / "idba-out"
    output = outdir / "contig.fa"
    steps = [
        [FQ2FA, "--merge", "--filter", str(first), str(second), str(merged)],
        [ASSEMBLER, "-r", str(merged), "-o", str(outdir)],
    ]
    with (work / "assembler.log").open("wb") as log:
        for argv in steps:
            subprocess.run(argv, check=True, cwd=work, env=None,
                           stdout=log, stderr=subprocess.STDOUT)
    if not output.is_file():
        raise RuntimeError("idba-ud completed without the expected FASTA")
    return output
