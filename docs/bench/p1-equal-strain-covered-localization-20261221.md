# P1 equal-strain covered-stage localization - 2026-12-21

Owner: agent-RCZZfNM2K9IjNQ92ilvp0I-becomes, marceline-dev. This is a
covered-MiCall readback diagnostic on already-retained sealed outputs: no
assembly was rerun, no sealed campaign or P1 grant was consumed, and no
source, gate, roster, RAM rule, MiCall or frozen data was changed.

## Finding

For the five severe equal-strain cases (s007/s009/s011/s012/s013), assembly
and the first stitching step already recover both generating truths at
0.995-1.000 (repository scorer, `benchmarks/expanded/score.py`). The final
reference-based MiCall stitcher then keeps exactly one of the two collinear
haplotypes, so the other truth falls to 0.63-0.72. The downstream remap and
consensus inherit that single contig unchanged.

Retained covered runs at candidate source
`49807814f0e7d64b72640804b0910b961ba22238` (an ancestor of current main):

| stage | s007 | s009 | s011 | s012 | s013 |
|---|---|---|---|---|---|
| `unstitched_contigs.csv` (assembly) | 0.996 / 0.999 | 0.995 / 0.999 | 0.996 / 1.000 | 0.995 / 1.000 | 0.996 / 0.999 |
| `stitched_contigs.csv` | 0.996 / 0.999 | 0.995 / 0.999 | 0.996 / 1.000 | 0.995 / 1.000 | 0.996 / 0.999 |
| `contigs.csv` (final stitch) | **0.680** / 0.999 | **0.721** / 0.999 | **0.722** / 1.000 | **0.651** / 1.000 | **0.633** / 0.999 |
| `remap_conseq.csv` | **0.680** / 0.999 | **0.721** / 0.999 | **0.722** / 1.000 | **0.651** / 1.000 | **0.633** / 0.999 |
| `unstitched_conseq.csv` (remap to unstitched) | 0.956 / 0.961 | 0.952 / 0.962 | 0.960 / 0.936 | 0.954 / 0.958 | 0.957 / 0.968 |
| `conseq.csv` (final covered) | 0.662 / 0.966 | 0.711 / 0.959 | 0.708 / 0.944 | 0.639 / 0.977 | 0.621 / 0.968 |

Each stitched row represents one truth at 0.995-1.000 and the other at
0.627-0.722. The stitcher keeps one row per group, so the weaker truth's only
representative is discarded. The read-level remap is not the cause: remapping
to the unstitched contigs recovers both truths at 0.94-0.97.

## Exact replay

Replaying the frozen `referencefull_contig_stitcher` offline on each retained
`stitched_contigs.csv` plus `remap_counts.csv` reproduces the retained
`contigs.csv` byte for byte (SHA-256
`6f2f5e78...`, `b581fde6...`, `2acedb00...`, `92114d9b...`, `427ab0ad...` for
s007/s009/s011/s012/s013). Every replay contains exactly one `Drop` event and
one `FinalCombine`. Both input contigs carry the same `group_ref`
(`HIV1-B-FR-K03455-seed`); `drop_completely_covered` removes the shorter one
because its reference interval is completely covered by the other, and
`stitch_consensus` emits one consensus per `group_ref`.

## Why this is not a Rust-only fix target

- `group_ref` is assigned once per MiCall seed group in frozen
  `micall/utils/fasta_to_csv.py`; every contig in a group gets the same value,
  and Ivanka cannot set it.
- Frozen `stitch_consensus` groups by `group_ref` and reduces each group to one
  consensus; `drop_completely_covered` removes a collinear nested contig first.
- Trimming the discarded contig by 100/300/500/1000/2000 nt before the frozen
  stitcher still yields one `Drop` and one final row. Removing the drop makes
  the frozen combine raise `CigarCutError` (cut point out of reference
  bounds): the frozen code cannot represent two collinear full-length
  haplotypes in one group.
- A single compromise consensus cannot substitute: the two truths are only
  56.1-57.8% identical, so under the column-wise model the balanced mean is
  bounded near `(1 + identity) / 2` = 0.78-0.79 (heuristic scale argument).
  Observed final means are 0.79-0.84, already at that scale.

A predeclared group-reference override (`G0` retained, `G1` both forced to the
retained group, `G2` second forced to its own ref) returned the predeclared
NO-GO. A post-hoc refinement grouping each contig under its own ref recovered
both truths at 0.995-1.000 for s007/s009/s012, but not for s011/s013, where
both contigs genotype to the same reference. This confirms the mechanism is
same-group co-location inside frozen MiCall, not an Ivanka assembly defect.

This is a frozen-pipeline representation cap shared by every assembler. It is
documented as evidence; the frozen-MiCall policy forbids repairing MiCall for
benchmark results.

## Current combined floor on the retained 464 panel (indicative)

From the 2026-11-17 MiCall panel, not a current qualification: s007 ratio
0.9949, s009 0.9990, s011 0.9852, s012 0.9998, s013 0.9999 against the best
rival combined score. All five already pass the current combined 90% relative
floor; the residual is the per-truth asymmetry shared by all arms.

## Conclusion

NO-GO for a Rust-only default-off change on this axis. The equal-strain
covered deficit is the frozen stitcher's one-consensus-per-group rule; no
contig representation emitted by Ivanka can change the group assignment, and
the current combined floor is already met. No P1 operator grant is requested:
a covered campaign would only re-measure the cap. Evidence bundle:
`/tmp/opencode/RCZZfNM2-ouj-p1-20261221/evidence/` (REPORT.md,
localization.json, stage-table.tsv, group-ref-override.json,
stitcher-replay/, SHA256SUMS).
