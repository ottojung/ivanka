# OUJ P1 related-mixture status and haplotype-discrimination mechanisms

Development diagnostic, 2026-12-08. Not a qualification, benchmark arm,
publication or P0/P1 pass. Native assembler runs only: no MiCall, no pool,
lease, STOP, RAM or frozen-image change and no benchmark launch.

Issue: `OUJpy9ordKqiscQcCJ9k9b-victim`
Source: origin/main `0331dcd29600cb29d98406986c73764b0170e7b9`
Binary SHA256: `70be62ef697e44e05fbeff72c6abf4c1322ed24a4ba32672c3792d7c0e3cfb0d`
Screen data SHA256 (`screen-baseline.json`): `c9365d9d46d5aa324c4775ac34fd72f0edee498f9c856693d9014b99bc7dceea`

## Why this lane moved

The phase-veto lane is NO-GO (independent review CONFIRM-NO-GO, PR #1020):
the sealed motivating arm is unseeded, candidates are merged read pairs at
most 300 nt, and no single-junction discordance threshold separates target
mosaics from the complex-mixture control. This report does not reopen that
review. It re-measures the actual current state first, because the sealed
November cohort finals predate the mosaic, collinear, split and residual-graph
champions.

## Current native status (all 464 synthetic cases)

Each case was assembled once from its raw reads with the default CLI and
scored afterwards with the versioned `raw_multitruth_exclusive_alignment_v1`
scorer over the nominal >=15% truth roster. For multi-truth inputs that raw
value is the P1 alignment basis; for single-truth inputs it is a native proxy
only, because the P1 metric there is the covered final MiCall score. No rival
arms exist in this screen, so no P1 floor ratio is claimed.

Family minimum of per-truth fraction, and cases below 0.90:

| family | min | median | below 0.90 |
| --- | --- | --- | --- |
| equal_strains | 0.9436 | 0.9978 | 0 |
| complex_mixture | 0.9587 | 0.9891 | 0 |
| minority_30pct | 0.0000 | 0.9816 | 3 |
| minority_5pct | 0.9633 | 0.9991 | 0 |
| hcv_hiv_15pct | 0.6214 | 0.9941 | 1 |
| hcv_hiv_30pct | 0.5634 | 0.9976 | 2 |
| hcv_v3_15pct | 0.9964 | 0.9987 | 0 |
| hcv_v3_30pct | 0.9981 | 0.9990 | 0 |
| clonal | 0.9981 | 0.9994 | 0 |
| discordant_pairs | 0.9866 | 0.9993 | 0 |
| contaminated | 0.9866 | 0.9992 | 0 |
| inverted_repeat | 0.9684 | 0.9991 | 0 |
| tandem_repeat | 0.9552 | 0.9994 | 0 |

All 16 equal-strain cases now reconstruct both truths at >=0.9436, including
the motivating s001 at 0.9981/0.9978 (sealed November final: 16353 nt and
9625 nt chimeras scoring 0.0 for the second truth). The sealed chimeras are
stale evidence, not a current defect. All qualifying complex-mixture truths
are >=0.9587.

Stress families remain low and are listed for scope only: adapter_tails
(~0.51 median), amplicon_hotspots (~0.09), coverage_hole (~0.46),
pcr_jackpot (~0.04), low_depth (12/16 at 0.0). Their contigs are short or
fragmented (for example amplicon_hotspots-s000 outputs 910/855/916 nt
against a 9651 nt truth). They are not equal-strain/related-mixture
discrimination and are not addressed here.

## Remaining related-mixture failures

| case | truth 1 | truth 2 |
| --- | --- | --- |
| minority_30pct-s014 | 0.9973 | 0.0000 |
| hcv_hiv_30pct-s006 | 0.9994 | 0.5634 |
| hcv_hiv_15pct-s002 | 0.9991 | 0.6214 |
| hcv_hiv_30pct-s015 | 0.9981 | 0.7284 |
| minority_30pct-s004 | 0.9507 | 0.8193 |
| minority_30pct-s008 | 0.9997 | 0.8790 |

Common shape: the primary truth is complete and the minority contig is
either absent or chimeric/over-extended. Examples: minority_30pct-s004
outputs 9613 nt (0.951/0.828) and 10603 nt (0.714/0.819); minority_30pct-s008
outputs 10023 nt (1.000/0.810) and 11694 nt (0.701/0.879) against 9634/9629 nt
truths; hcv_hiv_30pct-s006 outputs a 9540 nt second contig that is only
0.563 identical to the minority truth. The minority contig is a haplotype
mosaic or a terminal over-extension, not a clean second path.

### minority_30pct-s014 component audit

Five read-backed components survive (9670, 10183, 10158, 9670, 9606 nt) and
the final selection emits only component 0. Best panel alignment of every
component:

| component | length | truth 1 | truth 2 |
| --- | --- | --- | --- |
| 0 | 9670 | 0.997 | 0.843 |
| 1 | 10183 | 0.994 | 0.850 |
| 2 | 10158 | 0.979 | 0.865 |
| 3 | 9670 | 0.933 | 0.907 |
| 4 | 9606 | 0.852 | 0.814 |

No component is best-fitting for truth 2: every component is closer to
truth 1. The versioned raw scorer assigns a distinct contig to a truth only
if that truth is the contig's best fit, so even emitting component 3 cannot
raise truth 2 above zero. The failure is assembly-side (no clean minority
path), not selection-side.

Pair-mask evidence for s014 (6928 placed pairs): exclusive counts are
0/204/361/634/435 for components 0-4. The 30% minority truth appears as only
634 exclusive pairs (9.2% of placed) because related-haplotype pairs are
ambiguous between components. The additional-component policy requires 15%
exclusive support, so it selects nothing.

## Mechanisms tested and rejected

1. **Mate-linkage reciprocal contig splice.** On the sealed s001 chimeras,
   cross-contig links are abundant, but every pair that resolves to a unique
   placement is within-contig: a fragment whose mate could come from either
   copy of a duplicated locus is genuinely ambiguous, and pairs with both
   mates in exclusive regions do not exist because the exclusive regions of
   the two contigs are farther apart than the insert size. Pair-resolved
   anchoring therefore cannot decide the splice. A truth-guided oracle
   splice would raise s001 from 4385.8 to 8104.1, so the headroom is real but
   not truth-free identifiable by linkage alone.
2. **Exclusive-count relaxation.** Selecting one extra complete component at
   >=5% exclusive support emits component 3 for s014 but leaves its score at
   4986.6 unchanged, because the added contig is still best-fitting for
   truth 1. It is score-neutral on equal_strains-s002, minority s004/s008
   and complex_mixture-s000 and adds contigs in those cases, which can only
   risk the integrated consensus. Reverted, not committed.
3. **EM abundance over pair masks.** The mask likelihood has a continuum of
   fixed points when two components always co-occur in the same masks, so
   the split is not identifiable without an independent prior. Not pursued.

## Next discriminating experiment

The evidence points to haplotype-consistent extension rather than any
post-hoc veto, split or splice: at a balanced extension fork the greedy
consensus commits to the locally dominant haplotype and the minority path
never becomes a separate clean contig (s014), or it is later contaminated
by the majority (s004, s008, hcv_hiv cases). The next bounded experiment is
a fork-preserving extension front that scores candidate paths by read
support consistent with the whole prefix (reads spanning several
heterozygous positions), with phase-negative (clonal, discordant_pairs) and
related-mixture (complex_mixture, minority_30pct) controls, preregistered
before any arm. It is not the phase-veto interface and not a mate-link
splice, so B1 and B2 do not apply to it. It requires a coordinator-issued
P1 grant before any benchmark execution.

## Reproduction

```
git clone --filter=blob:none https://github.com/ottojung/ivanka.git
git checkout 0331dcd29600cb29d98406986c73764b0170e7b9
cargo build --release
# for each case in /workspace/ivanka-synthetic-abundance15-464-20261117:
ivanka --reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz --output <case>.fa
# posthoc: raw_multitruth_exclusive_alignment_v1 over truths with nominal >=15%
```

Evidence retained (not committed): baseline screen JSON and 464 outputs,
`s014.components.fa`, s001 linkage/splice experiment JSONs under
`/tmp/opencode/YoNgGZA31MkQGtUQMcWoQ8-quivering-OUJpy9ordKqiscQcCJ9k9b-victim-20261208T032700Z/`.
