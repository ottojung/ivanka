# Reconstructable synthetic cohort: exact specification and acceptance audit

Status: specification and unadopted audit for
[Intent 024](../intents/024-reconstructable-synthetic-cohort.md), applied at
`origin/main` `425000f` ("Admission: the candidate never witnesses").
No cohort version is adopted, no P1 pass is claimed and no qualification
metric is changed. P0 remains the issue's stated priority.

This document does not migrate any P0/P1 PSI metric. Those migrations are
owned by the 4WYU lane (shared best-competitor covered-alignment weighting,
regret removal) and the pJp3 lane (bounded normalized covered alignment);
this document only touches synthetic *admission*, which is orthogonal.

## 1. Definition

A synthetic case `c` consists of:

- a hidden truth panel `T(c) = (t_0, ..., t_{k-1})`, `k >= 1`, each `t_i` a
  nonempty unambiguous DNA string over `{A,C,G,T}` (order as in the truth
  FASTA);
- a set of covered final MAX consensus sequences `C(c)` read from the
  retained `conseq.csv` (`read_final(uncovered=False)`);
- exact input identity: the arm's `hidden-truth/haplotypes.fasta`,
  `reads/R1.fastq.gz` and `reads/R2.fastq.gz` digests equal the case's.

The witness roster is exactly the six frozen original rivals
`{iva, abyss, haploflow, megahit, spades, velvet}` plus the ten registered PX
assemblers `{skesa, idba-ud, minia, ray, unicycler, tadpole, soapdenovo2,
fermi-lite, penguin, savage-denovo}`. The Ivanka candidate is never a
witness (Intent 024), and `micall-remap` is never a witness (Intent 021).
Only sealed, successful terminals with a retained covered output are
evidence.

For a truth `t` and consensus `q`, take the monotone affine alignment of `q`
against `t` used by `p1_admission.best_witness` (truth global, consensus
terminal overhang free; match `+1`, mismatch `-1`, gap open `2`, extend `1`;
`parasail.sg_qx_trace_striped_16`, 32-bit retry on saturation; Biopython
fallback when parasail is absent). Let `r` be the gapped truth projection of
that alignment (same length as the aligned query, gaps removed equals `t`).
Trim `r` to its first and last non-gap positions and define

```
L       = |t|                                  (truth length, ungapped)
columns = number of reference positions after terminal trim
called  = #{i : q_i in ACGT and r_i != '-'}     (inserted query bases excluded)
matches = #{i : q_i in ACGT and q_i == r_i}
```

The exact integer predicate (`p1_admission.meets`) is

```
admit(t, q)  <=>  0 < L
                  and 0 <= matches <= called <= L
                  and columns >= L
                  and 10 * called  >= 9 * L            (>= 90% called length)
                  and 2  * matches >= columns         (>= 50% column identity)
```

A case is **reconstructable** iff there is an assembler `a` in the witness
roster and a sealed successful terminal of `a` on the exact case input such
that for **every** generating truth `t_i` (minority truths included,
separately, with no averaging or cross-assembler pooling) there is a
consensus `q` in that terminal's covered MAX set, in either orientation,
with `admit(t_i, q)`. Different truths may be witnessed by different
consensus sequences. There is no abundance weight, no aggregate score and no
depth-based shortcut: nominal depth never admits a case.

## 2. Edge cases

Behaviour currently pinned by executable fixtures in
`benchmarks/test_p1_admission_edge_cases.py` (15 tests):

| edge case | pinned behaviour |
| --- | --- |
| exact 90% length | `10*called >= 9*L`; `L=10, called=9` passes, 8 fails |
| exact 50% identity | `2*matches >= columns`, no rounding; odd `columns=101` needs 51 matches |
| structural bounds | zero length, `called > L`, `matches > called`, `columns < L` all fail |
| value types | only exact `int`; `bool`, `float`, `str` are rejected, no coercion |
| deletion in query | the column is counted in `columns`, not in `called`/`matches` |
| insertion in query | the column is counted in `columns`, the inserted base never in `called` |
| terminal overhang | only reference terminal gaps are trimmed; internal gaps stay |
| double gap | rejected (`invalid double gap`) |
| unresolved symbols | anything outside `ACGT` (including lowercase) is never called or matched; `best_witness` normalizes it to `X` |
| reverse complement | accepted, reported as `orientation: reverse` |
| consensus choice | first passing `(sequence index, forward before reverse)`, not a score maximum |
| per-truth consensus | each truth independently scans all covered sequences |
| duplicate truths | each panel entry is required separately |
| truth errors | empty panel, truth with `N`, symlinked truth, digest mismatch are `ValueError` |
| output binding | covered output digest mismatch is `ValueError` |
| registry roster | Ivanka-only returns no witness; `micall-remap` is rejected; witnesses are sorted |
| registry panel | witness panel length, truth digest and per-truth bounds are enforced |

Open points that are **not** settled by the current code and need a founder or
owner decision (each is recorded, not silently chosen):

1. **Lowercase consensus.** Lowercase bases are treated as unresolved. The
   normal FASTA convention would upper-case before admission; changing this
   would change witness counts.
2. **Failed arms.** A sealed Haploflow bg240 arm for `hcv_hiv_15pct-s004`
   (`MSmOOnHUPtXePw8rjxnKDt-jsh-20261210`, terminal `c7e409f3...`) has
   candidate status `failed` (`watchdog_failed`) while its covered consensus
   independently passes admission for both truths (truth 1: 8979/9651 called,
   8969/9651 matches). The current status gate excludes it. Admitting
   failed-arm outputs is a gate decision, not a scoring detail.
3. **Equal-depth tie.** The selection records an Ivanka witness even when a
   non-Ivanka witness exists on the same input at the same depth (15 cases in
   the audit below). Intent 024 implies the non-Ivanka witness should be
   preferred; the selection builder does not currently implement that
   preference.
4. **Replacement meaning.** Intent 024 keeps "truth, recipe and parent hashes"
   while also speaking of a "versioned" replacement. A higher-depth version
   normally changes the reads, hence the parent hashes. The exact admissible
   replacement relation should be stated.
5. **PX provenance.** PX terminal files do not carry the parent
   truth/R1/R2 digests; they reference case-spec and result files by digest.
   Resolving a PX arm to a case needs the results index, not the terminal
   alone.
6. **Identity denominator.** Both insertion and deletion columns count in
   `columns`; only `matches` is credited. This is the implemented reading of
   "50% of alignment columns" and should be confirmed as intended.

## 3. Acceptance audit of the current 464-case cohort

Base: verified durable manifest
`/workspace/uqxq-resident-20261211-Hy1YI0Kh/cohort-manifest-20261211/MANIFEST.json`
`060f132a...` (464 rows = 368 original + 91 replacement + 5 outstanding;
selection `fcefd9bd...`; provenance PASS). Machine-readable result:
`/workspace/uqxq-resident-20261212-U3Q/intent024-acceptance.json`.

| Intent 024 state | cases |
| --- | --- |
| selected witness already non-Ivanka | 377 |
| Ivanka-selected row, independently re-verified retained rival witness | 15 |
| Ivanka-only, no rival witness retained | 67 |
| outstanding (no witness at all) | 5 |
| **accepted (reconstructable)** | **392 / 464** |

The 15 recovered cases are `amplicon_hotspots-s008/s009/s010/s011`,
`coverage_hole-s000/s001/s002/s008/s009/s010/s011`,
`pcr_jackpot-s012/s013/s014/s015`. Each has one or more bg180 Megahit,
SPAdes or Velvet witnesses on the **same input** as the selected row
(21 witnesses in total). I re-assessed every one from its sealed covered
output and exact truth with the current predicate: 21/21 pass, terminal
digests match, truth digests match. Details:
`/tmp/opencode/U3Q-uqxq-20261212/rival-witness-reverification.json`.

Corroborating (not repeated here) searches of the retained corpus found no
additional admissible witness for the remaining cases: a 7579-terminal full
corpus scan by the `le1JMe` lane, a 7796-terminal delta scan by the
`QeCz2FSu` lane, and an 85-arm PX scan by the `RV46QA1` lane (0 admissible).
My own bounded scan of 7506 retained terminals likewise found no non-Ivanka
witnesses beyond the same 15 cases.

So the current cohort is **not accepted** under Intent 024: 72 cases (67
Ivanka-only + 5 outstanding) still need re-witnessing or versioned
replacement.

## 4. Minimum evidence-backed next step

The 15 recovered cases need no new run. The minimal change is a selection
preference: when admission witnesses are otherwise equal (same exact input,
same minimum depth), record a non-Ivanka witness rather than the Ivanka
candidate. The audit lists the exact witness for each of the 15. That would
raise the accepted count from 377 to 392 without touching any threshold,
image or MiCall.

The 5 outstanding cases need guarded arms (bg240 for `hcv_hiv_15pct-s004` and
`s012`, bg180 for `hcv_hiv_15pct-s007`, `hcv_hiv_30pct-s009`,
`hcv_hiv_30pct-s014`) on their exact prepared inputs, which require the
watchdog rebuilt from current sources by its legitimate operator plus a bound
grant and an unexpired operator slot; no such grant or slot exists. The 67
Ivanka-only cases need a versioned replacement or a new non-Ivanka witness.

## 5. Covered useful reconstruction regret

For historical context only, the December 2 founder correction defined the
useful reconstruction regret as
`D_A = max_{B != A} U(Q_B) - U(Q_A)` with `U = (covered Q / 10000)^5`.
The active P0/P1 metric has since been superseded by the shared
best-competitor covered-alignment weighting (4WYU lane) and the bounded
normalized covered alignment (pJp3 lane); this document intentionally does
not restate or migrate those definitions. Admission is a precondition on the
synthetic cohort, not part of the regret arithmetic.
