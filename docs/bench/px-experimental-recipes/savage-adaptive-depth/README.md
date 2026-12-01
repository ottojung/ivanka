# Development recipe: read-derived SAVAGE patch count

This is an unpromoted candidate layered on the independently attested
streaming-overlap, orientation, converter, and splitter corrections.
The frozen MiCall adapter passes paired FASTQ and `--split 1`.
SAVAGE's pinned source (HaploConduct 24e4d9fc) recommends splitting
so each patch has approximately 500–1000-fold coverage. High-occupancy
reads can make one-patch all-overlaps computation quadratic and exceed
the existing resource limits.

The external launcher computes a deterministic estimate from the actual
paired FASTQs supplied to SAVAGE, never truth or an alignment score.
It reservoir-samples up to 1024 read-derived anchors at each of k=15 and
k=31, counts a matching canonical anchor at most once per read,
and uses the 90th percentile with a bounded error-survival correction.
The patch count is ceil(estimated depth / 1000), bounded to 1–64 to
limit per-patch metadata overhead for extreme repeats. The estimate is
not a guarantee of coverage or resource consumption. Explicit split
counts other than the frozen default 1 are unchanged.

The wrapper uses the existing image's Python 3 environment for the
small estimator and execs the existing Python 2 native SAVAGE entrypoint
with the required --revcomp flag and the unchanged remaining arguments.
No MiCall source or image base is modified. No sample truth is mounted.

Reproduce hermetic development checks in this directory with
`python3 -m unittest test_depth -v`. Artificial 1200-nt read populations
at nominal depths 100, 500, 1500 (mixed, 1% errors), and 3000 (mixed,
3% errors) choose 1, 1, 2, and 3 patches, respectively. Repetitive
reads, empty/ambiguous input, plain/gzip FASTQ, malformed FASTQ, and
adapter argument preservation are covered. These tests validate
only the estimator and argument transformation, not biological
assembly. A guarded native image build and two-cohort pilot remain
required before any version promotion. Existing benchmark receipts
remain immutable; no historical rerun solely for metrics.
