# Anchored input-depth diagnostic (2026-12-08)

Evaluation-only follow-up to the 19 still-unwitnessed cross-virus parent
cases in the 445/464 selection. This answers a narrower question than
admission: whether the actual input reads contain substantial high-quality
matching support across each generating sequence.

## Method and boundaries

Index 31-mers on both strands of every known generating sequence, excluding
nonunique oriented anchors. For each read end, require at least two consistent
nonoverlapping unique anchors on a fixed 31-base grid, in-bounds placement,
and at least 90% full-read ungapped exact identity. Count only matching bases
with FASTQ Phred >=15, reversing coordinates when appropriate. Count both
read ends, including overlaps; these counts are not deduplicated molecule
depth. Reject conflicting placements, not force them to an arbitrary truth.
This is a conservative anchored observation, not a general mapper or an
exact upper bound on usable support. It excludes some genuine reads and
does not model MiCall alignment, clipping, filtering, stitching, or consensus.
Known truth is never supplied to assembly. No admission, qualification,
release, or new execution claim follows from this diagnostic.

The reader checks paired FASTQ identifiers and counts, original and candidate
manifest/read/truth pins using the existing calibration plan validator,
and input hashes again after analysis. Outputs are exclusively created at a
new path; the selection and plan remain unchanged.

## Actual results

Pinned selection SHA-256:
`49a4382a7187c98520322c1c1bda5523558c7f667ebe1139d1a1242d3600beee`.
Pinned bg180 execution plan SHA-256:
`15bd5745a49799ee3e23d63bbb02d77259305c543beb30d2060f2ae50f0f049c`.

| Input | Placed / total read ends | Both truths >=90% positions at depth >=100 |
|---|---:|---:|
| Original | 379480 / 380000 | 0 / 19 |
| bg180 | 1399545 / 1424788 | 19 / 19 |

All 38 calibrated truths have >=97.279% of positions at diagnostic depth 100.
Minority mean depths for 15% mixtures are approximately 46–48 original,
220–222 calibrated; for 30% mixtures 90–95 original, 264–269 calibrated.
The stricter paired-reader replay produced exactly the same case records as
the first independent-end iteration.

The calibrated inputs therefore provide strong evidence against a simple
explanation based solely on globally inadequate matching read-end depth.
They do NOT prove that a specific assembler or MiCall will recover 90% of
either truth. Prefer diagnosing loss at raw assembly, remapping and covered
consensus stages of exact retained successful executions over automatically
escalating the calibration depth or changing the admission predicate.

## Reproduction

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.expanded.anchored_input_depth \
  --parent /workspace/ivanka-synthetic-abundance15-464-20261117 \
  --plan /workspace/ivanka-calibration-execution-v2-20261202T0150Z.json \
  --plan-sha256 15bd5745a49799ee3e23d63bbb02d77259305c543beb30d2060f2ae50f0f049c \
  --selection /workspace/ivanka-canonical-calibration-20261208T0353Z/selection-20261208T1025Z/selection.json \
  --selection-sha256 49a4382a7187c98520322c1c1bda5523558c7f667ebe1139d1a1242d3600beee \
  --out NEW.json
```

The full reproducible evidence is retained on marceline-dev at
`/workspace/ivanka-continuation-20261208T2014Z/anchored-input-depth-verified.json`
(SHA-256 `8ca6363d2ba5168d4bd557bef6db07dc765123b6aee4a9637b39171c1314ae39`).
