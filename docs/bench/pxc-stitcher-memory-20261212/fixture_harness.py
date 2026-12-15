#!/usr/bin/env python3
"""Run the generated fixtures through the frozen stitcher under the bounded runner.

This is an evidence tool, not a fast unit test: it needs a read-only MiCall
checkout at the frozen pin and an interpreter whose environment can import
MiCall's dependencies.  It starts no container, takes no worker lock and
writes no PX state; the bounded runner only samples and limits this one child
process tree.

The exact invocation is MiCall's own CLI:
``python -m micall.core.contig_stitcher without-references INPUT OUTPUT``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bounded_stitcher as bs
import fixture_validation as fv

STITCHER_RELATIVE = Path("micall/utils/referenceless_contig_stitcher.py")
EXPECTED_STITCHER_SHA256 = (
    "4ad49cba96e83522c78c77ba87b5e433c519b4ce6a893e9d63e8b152eec5315b"
)


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def output_stats(path: Path) -> dict:
    if not path.is_file():
        return {"exists": False}
    records = fv.read_fasta(path)
    return {
        "exists": True,
        "bytes": path.stat().st_size,
        "sha256": file_sha256(path),
        "contigs": len(records),
        "total_bases": sum(len(sequence) for _name, sequence in records),
    }


def seal(directory: Path) -> Path:
    """Write SHA256SUMS over every regular file except SHA256SUMS itself."""
    lines = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        if path.name == "SHA256SUMS":
            continue
        lines.append(f"{file_sha256(path)}  {path.relative_to(directory)}")
    sums = directory / "SHA256SUMS"
    sums.write_text("\n".join(lines) + "\n")
    return sums


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--python", required=True,
                        help="interpreter that runs MiCall's stitcher CLI")
    parser.add_argument("--micall", type=Path, required=True,
                        help="read-only MiCall checkout at the frozen pin")
    parser.add_argument("--site-packages", type=Path, action="append", default=[],
                        help="extra dependency directory for the child")
    parser.add_argument("--sampler-interval", type=float, default=0.02)
    parser.add_argument("--no-idle-gate", action="store_true",
                        help="run at low priority beside an active arm")
    args = parser.parse_args(argv)

    micall = args.micall.resolve()
    stitcher = micall / STITCHER_RELATIVE
    if not stitcher.is_file():
        parser.error(f"stitcher not found: {stitcher}")
    stitcher_sha = file_sha256(stitcher)
    if stitcher_sha != EXPECTED_STITCHER_SHA256:
        parser.error(f"stitcher identity mismatch: {stitcher_sha}")

    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error(f"refusing to overwrite non-empty evidence directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    paths = fv.write_fixtures(out / "fixtures")

    env = dict(os.environ)
    pythonpath = [str(micall), *(str(path) for path in args.site_packages)]
    if env.get("PYTHONPATH"):
        pythonpath.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)

    profile = bs.Profile(fv.DECLARED_HARD_LIMIT, fv.DECLARED_SOFT_LIMIT,
                         fv.DECLARED_ADDRESS_SPACE, fv.DECLARED_WALL_SECONDS)
    idle_check = None if args.no_idle_gate else bs.px_idle
    cases: dict[str, dict] = {}
    for name, fixture in fv.generate_fixtures().items():
        run_dir = out / "runs" / name
        stitched = run_dir / "stitched.fasta"
        identity_sha = bs.verify_input_identity(paths[name], fixture.sha256)
        record = bs.run_bounded(
            [args.python, "-m", "micall.core.contig_stitcher",
             "without-references", str(paths[name]), str(stitched)],
            profile, run_dir,
            sampler_interval=args.sampler_interval,
            env=env,
            idle_check=idle_check,
            input_identity={
                "path": str(paths[name]),
                "sha256": identity_sha,
                "expected_sha256": fixture.sha256,
                "verified": True,
            },
        )
        cases[name] = {
            "fixture": {
                "sha256": fixture.sha256,
                "contigs": fixture.contigs,
                "total_bases": fixture.total_bases,
                "tags": list(fixture.tags),
            },
            "record": record,
            "output": output_stats(stitched),
            "memory_within_declared_bound": (
                record["sampled_tree_peak_rss_bytes"] <= fv.DECLARED_HARD_LIMIT
            ),
        }

    # Absent artifact: the runner refuses before launch when asked to verify
    # identity, and MiCall's own CLI must fail rather than assemble nothing.
    absent = out / "fixtures" / fv.ABSENT_FIXTURE
    try:
        bs.verify_input_identity(absent, "0" * 64)
        refusal = None
    except ValueError as exc:
        refusal = str(exc)
    absent_dir = out / "runs" / "absent"
    absent_record = bs.run_bounded(
        [args.python, "-m", "micall.core.contig_stitcher", "without-references",
         str(absent), str(absent_dir / "stitched.fasta")],
        profile, absent_dir,
        sampler_interval=args.sampler_interval,
        env=env,
        idle_check=idle_check,
    )
    cases["absent"] = {
        "fixture": {"sha256": None, "contigs": None, "total_bases": 0,
                    "tags": ["absent"]},
        "identity_refusal": refusal,
        "record": absent_record,
        "output": output_stats(absent_dir / "stitched.fasta"),
    }

    summary = {
        "host": platform.node(),
        "python": sys.version,
        "child_python": args.python,
        "micall": str(micall),
        "stitcher": {"path": str(STITCHER_RELATIVE), "sha256": stitcher_sha},
        "site_packages": [str(path) for path in args.site_packages],
        "declared_profile": profile.as_dict(),
        "declared_profile_effective_wall_seconds": profile.realizable_wall_seconds(),
        "idle_gate": "disabled" if args.no_idle_gate else "px_idle",
        "cases": cases,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    sums = seal(out)
    print(json.dumps({
        "summary": str(out / "summary.json"),
        "sha256sums": str(sums),
        "cases": {name: {
            "classification": case["record"]["classification"],
            "exit_code": case["record"]["exit_code"],
            "peak_rss": case["record"]["sampled_tree_peak_rss_bytes"],
            "peak_vsz": case["record"]["sampled_tree_peak_vsz_bytes"],
            "output_contigs": case["output"].get("contigs"),
        } for name, case in cases.items()},
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
