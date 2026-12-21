# OUJ P1 equal-strain covered-axis localization and predeclared region-diversification test (2026-12-21)

Owner: OpenCode agent `tnb06g85ktVnFtAlM4igyU-bryce`, host marceline-dev.
Repository <https://github.com/ottojung/ivanka.git>. Issue
`OUJpy9ordKqiscQcCJ9k9b-victim` ([Ivanka P1] Equal-strain and related-mixture
haplotype discrimination). Read at origin/main `b4cee175`: the binding
2026-12-01 founder decision, `AGENTS.md`, `docs/qualifications.md` and
`docs/intents/021-alignment-ram-qualification.md`. P0 is not reopened, no RAM
is recovered or optimized, and no MiCall, frozen data, gate, roster, guard,
metric or default is changed. This document makes no qualification claim.

Status: the held-out confirmation below is **predeclared before it was run**.
The localization section is explicitly exploratory: it used only the five
equal-strain primaries named in the issue (s007/s009/s011/s012/s013). The
held-out cases were not scored before this commit.

## Question

The 2026-12-21 handoff recorded that the historical equal-strain failures are
not reproduced on the raw multi-truth axis: at several recent bases the raw
`raw_multitruth_exclusive_alignment_v1` fractions are 0.995-0.999 per truth.
The failures remain on the covered MiCall-final basis. This document localizes
that discrepancy on preserved evidence and predeclares one falsifiable test of
the only remaining Ivanka-side mechanism family.

## Preserved evidence (read-only; no arm rerun)

- `/workspace/ivanka-claude-20261216`: twenty frozen-MiCall arms for four
  Ivanka sources x the five primaries. The sources are
  `06d1c57` (2026-12-16), `6796a50` (2026-12-17), `4980781` (2026-12-19) and
  `3327a60` (2026-12-20); all four are ancestors of current main
  `b4cee175` (`git merge-base --is-ancestor`, verified in this run). Each arm
  retains `unstitched_contigs.fasta`, `unstitched_contigs.csv`,
  `unstitched_conseq.csv`, `stitched_contigs.csv`, `conseq.csv`,
  `conseq_all.csv` and the sealed `case.json` result.
- `/workspace/micall-frozen-seven-20261117/phase-synthetic464`: the preserved
  seven-way frozen-MiCall run (Ivanka, IVA, ABySS, HaploFlow, MEGAHIT, SPAdes,
  Velvet) on the same 464-case cohort and reads. Its MiCall image is
  `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`
  (from the execution argv), with `--denovo --all_projects`.
- `/workspace/ivanka-synthetic-abundance15-464-20261117`: the canonical reads
  and hidden truths. Truths are opened only post hoc by the scorer.
- `/workspace/micall-frozen-seven-20261117/ivanka/micall`: the pinned frozen
  MiCall source, read only.

Localization scripts and raw JSON: `analysis/stage_localize.py`,
`analysis/covered_axis.py`, `analysis/stage_localize.json`,
`analysis/covered_explore_5.json` in the owner's work directory
`/tmp/opencode/tnb06g85ktVnFtAlM4igyU-bryce-ouj-p1-20261221`.

## Exploratory localization (five primaries only)

### Raw basis versus covered basis on the same assembly

For each of the twenty Ivanka arms the same `unstitched_contigs.fasta` was
scored both ways. Raw exclusive multi-truth fractions lie in
**0.9952-0.9997** per truth. The final covered MAX-consensus fractions lie in
**0.6212-0.9767**; the weakest-truth fraction per arm is **0.6212-0.7634**
(median 0.6850), and **zero of twenty arms reach 0.90**. The sealed
`case.json` values agree with the recomputed covered values.

Stage accounting, per-truth fraction ranges over the twenty arms:

| stage | per-truth fraction |
|---|---|
| Ivanka FASTA / `unstitched_contigs.csv` | 0.9952-0.9997 |
| `unstitched_conseq.csv` MAX | 0.9361-0.9676 |
| `stitched_contigs.csv` | 0.7698-0.9997 |
| `conseq.csv` MAX (final covered) | 0.6212-0.9767 |

The FASTA-to-CSV stage is exact. The first loss is consensus generation
(about four points). The dominant loss is after stitching. The sharpest
example is equal_strains-s012 at source `4980781`: the stitched contig set is
still two contigs at 0.9954/0.9996, but the final MAX consensus is one 9498-nt
row at **0.6385/0.9767**. Aligning that row to the truths shows one nearly
exact full-length copy of truth_1 and only shared-region local alignment to
truth_0. The final MiCall consensus represents one haplotype, not a phased
pair.

### The same collapse in every rival

The preserved seven-way run was scored the same way on the five primaries
(34 measured arms; ABySS-s012 has no final MAX row). Weakest-truth covered
fractions span **0.6136-0.7999** (median 0.6975), and **zero of 34 rival arms
reach 0.90**. Best rival weakest-truth per case: s007 0.765, s009 0.800,
s011 0.776, s012 0.694, s013 0.739. The collapse is not specific to Ivanka's
assembly: seven independent assemblers, including much better ones on the raw
basis, all yield a single dominant covered consensus.

### Stage attribution

Pairing, phase split, selection and residual rescue are exonerated for these
cases: the assembly already delivers two separate near-full-length contigs,
one per truth, at 0.995+ raw fraction. The discrepancy arises in the final
consensus/stitching stage. The frozen MiCall code path explains it:

- `projects.json` assigns both `HIV1-A1-SN-AY521629-seed` and
  `HIV1-B-FR-K03455-seed` to seed group `HIV1-seed`.
- `utils/fasta_to_csv.py` (`genotype`) assigns one `group_ref` per seed group,
  so both haplotypes receive the same group reference.
- `utils/referencefull_contig_stitcher.py` (`stitch_consensus`) combines every
  contig of one `group_ref` into a single consensus contig.
- `core/aln2counts.py` (`write_consensus`) writes one MAX consensus row per
  region, from the pooled read pileup.

The occasional second region in the CSVs is `HIV1-CON-XX-Consensus-seed`
with a 9-50 nt MAX row, not a second substantive haplotype. The covered
metric is a property of this single-consensus representation.

## Candidate mechanism (one)

**Substantive region diversification at finish.** A generic Rust-only finish
rule that makes the two equal-strain haplotypes occupy two substantive MiCall
seed-group regions (MAX rows of at least 500 nt each) instead of one, using
only read-derived sequence and lineage evidence, never a reference, truth or
evaluator score.

This is the only remaining Ivanka-side mechanism family that can change the
covered outcome: within one region the consensus is driven by pooled reads and
cannot be steered by contig content, so the region set is the only
contig-derived input to the final consensus. If no assembler at all ever
produces two substantive regions, the family is impossible without changing
MiCall (frozen and forbidden here).

## Predeclared held-out confirmation

This is the exact test, fixed before running it on the held-out cases.

- **Arms.** All equal-strain cases not used above:
  s000, s001, s002, s003, s004, s005, s006, s008, s010, s014, s015
  (11 cases) x 7 assemblers = **77 arms** from the preserved seven-way run.
- **Controls.** `clonal-s000` (clonal control) and `discordant_pairs-s000`
  (phase-negative control) x 7 assemblers = 14 control arms.
- **Metric.** For each arm read the final `conseq.csv` MAX rows and compute
  per-truth fractions with `benchmarks.expanded.score.score_sequences` (the
  same function behind the sealed origin
  `micall_final_max_abundant_truths_balanced_v2`). Primary `M` = minimum
  fraction over the qualifying truths. Secondary `R` = number of distinct
  regions with a MAX row of length at least 500 nt.
- **Validity.** Reads and truths must match the cohort manifest digests. Every
  control arm must have `M >= 0.90` and `R <= 1`; otherwise the experiment is
  void (neither GO nor NO-GO) because the control would not show specificity.
- **GO rule.** GO iff at least one of the 77 held-out arms has `M >= 0.90`
  **or** `R >= 2`. NO-GO iff none does.
- **Interpretation.** NO-GO falsifies the region-diversification mechanism
  family and closes the covered-axis equal-strain investigation on the Ivanka
  side: no Rust-only change could make the covered per-truth floor reachable,
  because no assembler reaches it in the preserved population. Further work
  would need a MiCall change proposal (out of scope; MiCall is frozen) or a
  metric decision by the founder. GO selects the qualifying arm(s) for
  mechanism extraction in a follow-up, still without a qualification claim.

## Held-out confirmation results (run after commit `859e2d83`)

The exact predeclared rule was executed on the untouched cases.

- 76 of 77 arms measured (`equal_strains-s008` IVA has no final MAX row).
- `M` spans **0.4554-0.9210**, median 0.7541. `R` is **1 for every measured
  arm**; no arm produced a second substantive region.
- Literal GO hits by `M >= 0.90`: `equal_strains-s003` Ivanka **0.9210** and
  `equal_strains-s010` Ivanka **0.9186**. Both have `R = 1`.
- Controls: all 14 control arms are valid at `M = 0.9265`, `R = 1`
  (clonal-s000 and discordant_pairs-s000 x 7 assemblers).
- Literal decision under the predeclared rule: **GO**.

## Mechanism extraction for the GO arms (post-GO, exploratory)

The two GO arms do not achieve region diversification. Their single MAX row
is a tandem concatenation of the two haplotypes:

- s003 Ivanka MAX row 18555 nt: truth_0 over sequence 0-9415, truth_1 over
  sequence 9661-18555.
- s010 Ivanka MAX row 18503 nt: truth_1 over sequence 0-9337, truth_0 over
  sequence 9596-18501.
- Half-versus-half self alignment scores 5963/9277 and 6044/9251, so each row
  is roughly two genome copies back to back.

This tandem artifact is what lifts `M` above 0.90. It is a directly
contradicted recombinant, not a phased haplotype pair, and Intent 004 forbids
treating it as a known haplotype. It is not a mechanism to promote into
Ivanka, even though the local-alignment metric rewards it.

## Revised conclusion

- Region diversification is **NO-GO**: `R = 1` in all 90 measured held-out
  and control arms (76 + 14), and the exploratory arms showed the same
  single-substantive-region pattern.
- The covered per-truth floor is reachable only through a tandem-concat
  artifact of the frozen stitcher. No legitimate Rust-only Ivanka mechanism is
  admissible on the covered equal-strain axis.
- The localization stands: Ivanka already emits both full-length haplotypes
  (raw 0.995+); the covered discrepancy is created at the MiCall
  consensus/stitch stage by the one-consensus-per-seed-group representation.
  The founder's move to raw exclusive alignment for multi-truth P1 is
  consistent with this finding.
- Do not open a source lane for the covered metric. The grant request above
  remains recorded only if the founder wants the preserved-population finding
  re-confirmed at an exact current tip; it is not needed to establish the
  mechanism conclusion.

Reproduction: `analysis/covered_axis.py` (held-out JSON
`analysis/covered_heldout_11.json`, controls `analysis/covered_controls.json`)
in the owner work directory. No assembler, MiCall or benchmark arm was run.


The predeclared test uses preserved evidence and needs no grant. A separate
covered confirmation at the current tip would need one. Exact request if a
coordinator chooses to run it: owner agent `tnb06g85ktVnFtAlM4igyU-bryce`;
exact tip `b4cee175fc5b15b8a368fec62712f3a412386984` (or a named branch from
it); a portable plan plus guarded COPY handoff and postbuild receipt for that
tip; one priority-1 campaign slot; cases equal_strains
s007/s009/s011/s012/s013 plus clonal-s000/s011 and discordant_pairs-s000/s011
controls; covered MiCall-final per-truth floor readback against the champion
image `d8e3bb45` (receipt `6dd60df3`); no MiCall, gate, roster, RAM or default
change. This request is recorded, not minted or consumed here.
