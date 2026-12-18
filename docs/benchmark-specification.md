# Benchmark specification for Ivanka qualifications

This document defines the private comparison inputs to
[qualification algebra](qualifications.md). The neutral public benchmark
continues to report all measured assemblers, metrics, provenance and
pairwise comparisons without Ivanka-specific acceptance framing.
Existing detailed measurement contracts are incorporated by reference.

## Cohorts and rosters

- Physical: the existing 198 authentic physical samples.
- Synthetic: the versioned 464 admitted synthetic samples; preserve parent
  data and all observations. No generic random-genome substitution.
- Qualification rivals: IVA, ABySS, Haploflow, MEGAHIT, SPAdes, Velvet.
  Normalization uses available comparable measurements from this seven-member
  private comparison roster, including the exact Ivanka candidate. PX and remap remain public
  comparators, not extra private rivals or normalization extrema.
- Synthetic admission: one of the 17 assemblers (original seven and ten
  PX, excluding remap) must demonstrate >=90% reconstructed length and
  >=50% identity for every generating truth separately, including truths
  below 15%. Same witness, same covered alignment per truth, inclusive
  thresholds, source-attested; see [Intent 021](intents/021-alignment-ram-qualification.md)
  for the unchanged witness algorithm and [admission](bench/p1-unweighted-admission-20261203.md).
  No averaging of witnesses, no score proxy for admission.
  Under [Intent 024](intents/024-reconstructable-synthetic-cohort.md) the
  witness is an assembler other than the Ivanka candidate, and a case with
  no witness is replaced by a versioned case that has one.

## Alignment and reliability

Keep covered (conseq.csv) and uncovered (conseq_all.csv) final MAX
alignment distinct. The neutral public default remains uncovered.
For private physical alignment use C(S,B), the covered final score, and
M(S)=max(100, best observed C among the seven). Use W(S)=1-UM(S), where
UM(S) is the minimum estimated unmapped-to-covered fraction among the
six original successful rivals. For each rival use
U=u_raw+(1-u_raw)*D_low/D_total, where u_raw is the raw unmapped read-end
fraction and D_low is Q15 nucleotide depth below 100 deduplicated by seed
and query position (maximum across overlapping reports). Zero total
depth gives U=1. Missing U on an observed successful rival makes W
unavailable; no valid rival also makes it unavailable. Zero UM is valid.
W estimates the reliability of the entire sample as a scientific
observation, including for reference-independent diagnostics. W is shared,
in [0,1], independent of the Ivanka candidate. Freeze the
same rival evidence for a comparison. M includes I, as in the original
weighted alignment definition; use the same M for all tools of a sample.

Extend that same W definition to synthetic samples using integrated
covered remap evidence. The desired synthetic reliability threshold is
W(S)>0.9. This is distinct from the existing 90%-length/50%-identity
admission witness; neither proves the other. Audit and report this new
reliability requirement separately before changing admission or adopting
a replacement cohort; do not silently discard cases or manufacture
weights to satisfy it.

HybridAlignment is unweighted. Physical and single qualifying truth
synthetic cases use covered final MiCall alignment. Synthetic cases
with multiple truths of nominal abundance >=15% use
[exclusive raw assembler alignment](bench/raw-multitruth-alignment-20261205.md):
distinct reverse-complement-deduplicated contigs assigned to a best
fitting truth, length-normalized Smith-Waterman, mean over qualifying
truths including zeros for unreconstructed truths. Retained unstitched
CSV is the authorized historical fallback with explicit provenance;
reject known count conflicts. Missing FASTA and usable CSV is unavailable,
not zero or a final consensus fallback. Both hybrid axes use the same raw
value for multi-truth inputs. No reruns merely to recover deleted FASTAs.

## Resource metrics

PeakRAM: consistently scoped whole-container sampled process-tree peak
RSS in bytes, the existing comparable RAM metric; do not substitute
cgroup charged-memory peak or launcher RSS. RetiredInstructions:
whole-pipeline userspace retired instructions from the
[common kernel accounting protocol](bench/kernel-accounting.md), same
accounting scope, valid full PMU coverage, no extrapolated or partial
counters. Compare compatible hardware/ISA/accounting versions only.
Instruction count is computational work, not elapsed time. Wall-clock
time stays diagnostic; safety timeouts and per-arm resource caps stay
unchanged (2400 seconds and 4,000,000,000 bytes sampled RSS).
Offline diagnostics are not included in the timed/counted pipeline.

## Diagnostic metric identities

All six metrics refer to the uncovered final MiCall output, or a
consistent read-to-output remapping. No covered, raw, or approximate
fallback for missing uncovered observations. Proposed v1 bindings:

| Quantity | Preference | Definition |
| --- | --- | --- |
| ExactCoverage | higher | Full-span exact read coverage breadth >=1 on the longest eligible uncovered final MAX consensus, under [Intent 014](intents/014-exact-read-coverage.md); fraction, not depth or interior coverage |
| Likelihood | lower | [uncovered_exact_mean_pair_nll](bench/exact-likelihood-publication.md), exact fixed-prior paired marginal, nats per original pair; not seeded or fitted likelihood |
| Continuity | higher | [v3 longest_supported_segment_nt](bench/read-metrics-continuity-support.md), original-molecule supported junctions, no repeat padding; retained v2 reports stay valid |
| KmerPrecision | higher | [v2 molecule_kmer_precision](bench/read-metrics-kmer-support.md) |
| KmerRecall | higher | [v2 molecule_kmer_recall](bench/read-metrics-kmer-support.md) |
| SoftClipCount | lower | [Intent 013](intents/013-alignment-soft-clipping.md) CIGAR soft-clipped bases per 1000 primary mapped sequenced bases, consistently remapped to the uncovered output; never nuc.csv clip aggregate |

Use the existing deterministic bottom-k sample of up to 1000 original
pairs for the likelihood and molecule-support metrics, same sampling,
configuration and input digests across tools. Exact coverage and clipping
use their specified measurement protocols. These definitions select
specific variants for review; do not claim already-published metrics of
different stage/definition implement them. Exact coverage and clipping can
favor shortened output or reduced mapping: preserve raw numerator,
denominator, mapping fraction and length; calibrate on known-truth cases,
retain all individual metrics, and keep alignment qualifications binding.
Pin implementation/configuration versions; exact ties and numerical
tolerances must be reproducible, fixed before comparison. No approximate
likelihood fallback. No new diagnostic evaluation inside Ivanka or
reference-conditioned selection.

## Evidence and numerical scope

Never fabricate or discard observations. Every measured arm is bound to
its exact input, source, binary/image, output and metric revision.
Preserve historical evidence, failures, prior retries and missingness.
Missing and failed attempts supply no numeric metric. Genuinely all-failed
cases remain incomplete, not empirical victories. A failed rival never
supplies a zero score or a resource win. The work graph, not the numerical
qualifications, separately requires candidate attempts and measurements
where relevant comparator evidence exists.

- QA0: evaluate against all observed successful original rivals on a
  sample; missing/unavailable comparison scores remain explicit.
- QA+: evaluate all comparable paired observations per rival and cohort.
- QR0/QR+: use complete comparable seven-tool RAM rows, as before.
- QT0/QT+: use complete comparable seven-tool instruction rows, with
  compatible valid counter provenance. Do not silently use wall time.
- QMET+/QMET!: normalize each metric over every available comparable
  roster member (candidate and at least one rival). Each pair requires
  all six scored advantages (k-mer precision is reported, not scored;
  maybe_normalized_alignment_score is hybrid alignment / 10000 on synthetic
  rows and 0 on physical rows)
  and shared W for QMET+, not a complete seven-tool row. QMET! additionally
  requires normalized retired instructions and peak RAM for each pair.
  A missing metric invalidates that pair, not another rival's pair.
  For QMET! average available complete pairs per sample, then average
  nonempty sample means. Report the sample/rival mask. Missing rows
  are incomplete, not a zero or a tie.

Numerical predicates pass on available admissible subsets, including
vacuously when no comparisons are available. No data is not a measured
win. An unresolved proof on nonempty evidence is not a pass.
Complete requires every required observation for that block and scope,
including candidate and rival success, consistent evidence and a
resolved proof. Numerical Complete remains distinct from P5's
evidence-resolution check. A full release requires the scientific graph
and resolution of all evidence obligations; an independently attested
irreducible failure or genuinely unrecoverable historical metric may
resolve an obligation without making a numerical comparison available. Compare QMET! values only on an identical panel, roster
and specification, with identical available rival observations and W
for every sample/metric; disclose candidate-dependent ranges. The
work graph checks the expected rival-derived diagnostic pair mask
against the candidate's actual mask before accepting objective values
for selection. The authenticated adapter must use the entire fixed
manifest and all relevant immutable receipts, not a selected subset.

Keep frozen MiCall, reference blindness, original-pair evidence, source
quality, independent signed publication, privacy, resource guards and all
other compatible intents binding. No free-space admission threshold
(Intent 018). Retain old certificates and use offline derivation from
authenticated artifacts wherever possible; the historical prohibition on
rerunning solely to fill absent resource fields remains unless explicitly
authorized. New objectives do not authorize changing MiCall or original
competitor images.

## Executable input

The private numerical evaluator accepts JSON with this structure:

```json
{
  "physical": ["R001"],
  "synthetic": ["S001"],
  "rows": [
    {
      "id": "R001",
      "arms": {
        "ivanka": {
          "status": "success",
          "metrics": {
            "covered_alignment": 9600,
            "hybrid_alignment": 9600,
            "peak_ram": 123456789,
            "retired_instructions": 1234567890,
            "exact_coverage": 0.91,
            "likelihood": 32.4,
            "continuity": 1000,
            "kmer_precision": 0.92,
            "kmer_recall": 0.88,
            "soft_clip_count": 12.5
          }
        },
        "iva": {
          "status": "success",
          "metrics": {
            "covered_alignment": 9400,
            "unmapped_to_covered_fraction": 0.05
          }
        }
      }
    }
  ]
}
```

This intentionally incomplete example is illustrative, not actual evidence.
Physical and synthetic lists declare the expected sample IDs, including
missing rows. IDs must be unique and disjoint; rows outside the manifest
or repeated rows are rejected. Arms use lowercase IDs ivanka, iva, abyss,
haploflow, megahit, spades, velvet. Status is success, failed or missing;
omitted arms and absent/null metrics are unavailable. Failed or missing
arms never contribute numeric comparisons. Every supplied metric must
be a finite nonnegative number; fractions lie in [0,1] and resource
counts are positive integers. Exact decimal spellings and rational
strings are accepted. Ties are exact in these supplied numerical values;
rounding/precision policy belongs to the pinned upstream metric version.

The evaluator derives W from the supplied authenticated rival
unmapped_to_covered_fraction values, and M from the available covered
alignment scores. Do not supply a candidate-specific weight or mix
different origins. The example lacks S001's observations and full resource
and diagnostic rows, so it cannot be complete. Unknown metric keys and
out-of-domain values are rejected rather than silently ignored.

The [live work adapter](bench/work-evidence.md) verifies the signed
benchmark-data snapshot and selects a single exact image and manifest.
It uses only compatible published metrics; private stage and counter
measurements, admission witnesses and other facts use ordinary
source-bound evidence records with references to the actual checks.
Their production and release-result verification remain work. The
numerical CLI does not itself establish a release certificate. Follow
[Intent 023](intents/023-cooperative-benchmark-development.md). In particular, missing synthetic W>0.9
validation remains an admission-policy audit rather than a hidden
filter in the evaluator.

### Proposed uncovered soft-clipping measurement procedure

A read-only diagnostic can be collected with
`python -m benchmarks.work_uncovered_softclips` on explicitly selected
original-rival cases. This is a proposed implementation of the clipping
definition above, not a replacement for the historical MiCall scratch SAM
and not an automatic qualification input. The caller pins one native
minimap2 binary and its version; the method uses `-a -x sr --secondary=no -t 2`
with the entire original paired FASTQs. The reference consists of the
verified uncovered whole-seed MAX sequences, normalized to uppercase
ACGT/N, with exact and reverse-complement duplicates collapsed and sorted
by their canonical orientation. The same policy applies to every arm.
The primary mapped and unmapped record count must equal twice the original
pair count. Secondary and supplementary records do not enter the numerator
or denominator. Empty references and zero mapped-base denominators are
unavailable, not zero clipping. The report retains raw counts, mapped
fraction, reference and SAM digests and source identities; SAM scratch is
temporary and no sequence or read identity is exported. Identical reference
content may share one calculation within a case with identical input pairs.
Each observation names the calculation group, with explicit missingness
for failed or unmeasured arms. Exact clip-length and MAPQ histograms are
retained in the diagnostic report, including the longest observed clip.
Older proposal reports lack these additional audit fields; the scalar
metric definition is unchanged.

Review the policy and compare controls before adoption into P4. In
particular, zero clipping with low mapping coverage is not evidence of
superior reconstruction. The clipping measurement is not a substitute
for coverage, likelihood, or alignment qualification.
