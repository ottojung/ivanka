#!/usr/bin/env python3
"""Make MiCall's assembler boundary choose IVA or Ivanka per run (blind image only).

MiCall stays frozen: the IVA function is kept byte for byte under a new name,
and the Ivanka function is the same one benchmarks/patch_micall_for_ivanka.py
installs. A dispatcher named run_subprocess picks one from the environment
variable IVANKA_BLIND_ARM ("iva" or "ivanka"); any other value is an error.

Usage (during the image build): python patch_micall_dispatch.py
"""
import ast
import importlib.util
from pathlib import Path

IVANKA = '''
@cached("denovo[ivanka]")
def _blind_ivanka_run_subprocess(fastq1: Path, fastq2: Path, merged_contigs_csv: Optional[Path]) -> Path:
    work_dir = WorkDir.get()
    for existing in work_dir.glob("assembly_*"):
        shutil.rmtree(existing, ignore_errors=True)
    tmp_dir = Path(mkdtemp(dir=work_dir, prefix="assembly_"))
    output = tmp_dir / "ivanka_contigs.fasta"
    command = ["/usr/local/bin/ivanka", "--reads1", str(fastq1),
               "--reads2", str(fastq2), "--output", str(output)]
    logger.info("Running Ivanka using paired reads only.")
    subprocess.run(command, check=True, cwd=tmp_dir, env={})
    if not output.is_file():
        raise RuntimeError("Ivanka returned success but wrote no FASTA")
    return output


def run_subprocess(fastq1: Path, fastq2: Path, merged_contigs_csv: Optional[Path]) -> Path:
    import os as _blind_os
    arm = _blind_os.environ.get("IVANKA_BLIND_ARM")
    if arm == "ivanka":
        return _blind_ivanka_run_subprocess(fastq1, fastq2, merged_contigs_csv)
    if arm == "iva":
        return _blind_iva_run_subprocess(fastq1, fastq2, merged_contigs_csv)
    raise RuntimeError("IVANKA_BLIND_ARM must be iva or ivanka")
'''


def patch(source):
    tree = ast.parse(source)
    found = [item for item in tree.body
             if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
             and item.name == "run_subprocess"]
    assert len(found) == 1, "MiCall assembler interface changed: abort patch"
    method = found[0]
    assert {"fastq1", "fastq2", "merged_contigs_csv"} == {a.arg for a in method.args.args}
    lines = source.splitlines(keepends=True)
    begin = min([method.lineno] + [d.lineno for d in method.decorator_list])
    end = method.end_lineno
    original = "".join(lines[begin - 1:end])
    assert "iva" in original.lower(), "Not an IVA assembly boundary"
    renamed = original.replace("def run_subprocess(", "def _blind_iva_run_subprocess(", 1)
    new_source = "".join(lines[:begin - 1]) + renamed + "\n" + IVANKA + "".join(lines[end:])
    compile(new_source, "denovo.py", "exec")
    return new_source


def main():
    spec = importlib.util.find_spec("micall.core.denovo")
    assert spec is not None and spec.origin is not None
    path = Path(spec.origin)
    path.write_text(patch(path.read_text()))
    print("Installed the IVA/Ivanka dispatcher in", path)


if __name__ == "__main__":
    main()
