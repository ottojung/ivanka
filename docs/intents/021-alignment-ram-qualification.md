# Intent 021: Alignment and peak RAM qualification

> **Qualification algebra transition (December 8, 2026):** the new
> [qualification catalogue](../qualifications.md) and
> [benchmark specification](../benchmark-specification.md) define future
> qualifications; the [current work plan](../bench/ordered-work-20261121.md)
> orders them. This intent preserves historical criteria and evidence only;
> it is not a current qualification or tag requirement. New QA0 adds the
> 95%-of-worst floor; new QT blocks use retired instructions, not elapsed
> time. New-spec claims require a versioned evaluator and evidence.
> Historical P3 completeness references refer to the new evidence-completion
> phase. Unchanged admission and measurement definitions remain applicable.


**Binding founder decision, 2026-11-30; RAM completeness clarified 2026-12-01 UTC. Supersedes the comparative runtime,
IVA-only milestone, and completeness-as-a-P0/P1/P2-blocker requirements in
005, 006 and older workplans.** MiCall and historical results remain frozen.

**Binding founder migration, 2026-12-01 UTC (recorded 2026-12-07, tracked in
Antonina issue `Sjzr8cwpuaMbbqRWwivgwN-safer`):** the main/default "Final
MiCall alignment" metric is the uncovered (coverage-unfiltered) final MiCall
consensus: MAX rows from `conseq_all.csv` (MiCall `ignore_coverage=True`,
minimum 1, not 100), preserving the final stitched stage and eligible
assembled-contig seed identity and excluding reference-only, region, non-MAX
and duplicate rows per the existing final scorer semantics (revision
`uncovered_whole_seed_max_v1`). Original covered scores and provenance are
preserved as `covered_alignment_score` diagnostics with low-coverage
counts/fractions (explicit denominators, unknown/missing handling); no new
low-coverage gate. The December 4 P0 numerical pass (weighted covered) is
preserved, not reopened; RAM rules are unchanged. Retained data is rescored
offline with digest-bound sidecars, fail-closed. This note records the
default metric only; the P0/P1 qualification arithmetic below is unchanged.

**Binding founder correction, 2026-12-08 UTC:** every current PSI-based
qualification gate uses strict positivity for every finite real exponent
r >= 1, including r = 1. The r = 0 win/loss moment remains a diagnostic;
it is no longer an acceptance criterion. This supersedes the exponent
boundary in all earlier qualification intents and plans. The alignment
metrics, roster, per-sample floors, RAM bounds, admission, completeness
and resource/guard requirements do not change. Historical r >= 0
certificates remain immutable under their original meaning. New gate
proofs explicitly identify the exponent domain and must not claim
positivity below it. Unresolved proofs are not passes.

Historical December 8 source milestone request (superseded by the work graph): a single exact coherent integrated
candidate demonstrating both P0 and P1 numerical passes under this rule;
tag that verified source, with its image and evidence pins. Separate
P0 and P1 images, native-only results and incomplete synthetic admission
cannot establish the milestone. The tag is a P0/P1 numerical milestone,
not a full production release or P2/P3/completeness claim.

For P0 (198 physical samples) and P1 (464 synthetic samples), independently,
compare Ivanka with each of IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet.
Use the final MiCall alignment score Q and comparable whole-container
peak RAM R in bytes (lower is better).

**Binding founder correction, 2026-12-03 UTC:** preserve final covered
(`conseq.csv`) and uncovered (`conseq_all.csv`) alignment separately.
The P0 score is weighted covered alignment, higher is better. For each
sample S let C(A,S) be the original covered final MAX alignment points
for assembler A. Estimate its unmapped-to-covered read fraction by
U = u_raw + (1-u_raw)*D_low/D_total, where u_raw is the raw unmapped
read-end fraction from remap counts and D_low is the sum of Q15 nucleotide
depth below 100, deduplicated by seed and query nucleotide position
(maximum depth across overlapping reports). With zero total depth the
fraction is one. This is a depth-derived estimate, not exact read identities.
Define UM(S) as the minimum U among observed successful covered arms of
IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet. Ivanka, MiCall remap
and PX methods never determine UM, including on the public website.
**Latest founder correction, December 3 15:37 UTC: change only the score.**
M(S)=max(100, best observed covered C in the comparison roster), including
Ivanka. Q(A,S)=(1-UM(S))*C(A,S)/M(S). The private gate uses the original
seven-tool roster; the public comparison uses its displayed roster.
Every method in a comparison shares the same M and UM.
An observed rival with missing U makes the minimum unknown; absent or
failed rivals remain outside the observed comparison. If UM is unknown or unavailable, report an undefined weighted score;
zero UM is valid and gives full weight. Do not silently discard a
comparable row from qualification.
For P0, use strict all-r signed-power dominance on each rival's
(1-UM(S))*(C(Ivanka,S)-C(rival,S))/M(S), for every real r>=1. There is no separate alignment cap
or relative/worst alignment floor. Preserve per-truth provenance and
the original scoring arithmetic. Track the migration under Antonina
issue `pJp3feSMFUO2LCsvzbct45-rigid`.
**Founder correction, December 4, 2026 (Pacific time):** allow up to 5%
more peak RAM than the worst competitor on each complete comparable row.
The RAM rules are now R_I <= min(R_A)/0.7 AND R_I <= 1.05 * max(R_A),
and strict Psi(R_A-R_I,r)>0 for all real r>=1, on complete comparable
seven-tool RAM rows only. No paired evidence is unresolved, not a victory.
The 5% allowance applies only to the per-sample worst-RAM bound, not
the 70% inverse-RAM efficiency floor, signed-power differences, hard
resource caps, measurement protocol, or missingness rules.
Do not pool physical and synthetic cohorts.

**Founder correction, December 3, 2026: separate P1 from P0.**
P0 retains the current weighted score and has no per-sample alignment floor.
For P1 use the existing unweighted covered final MiCall score C(A,S)
(length-balanced known-truth score, from conseq.csv). Do not apply UM, M,
or any other sample reweighting. Require strict all-real-r>=1 signed-power
Psi dominance of C(Ivanka,S)-C(A,S), separately against each original rival,
using every comparable observation. Latest founder correction: require
C(Ivanka,S) >= 0.90 * max observed successful original rival C on each
sample. This is a combined covered-score floor, not a worst-rival or
individual-truth floor. No P0 alignment floor. RAM and missingness rules are
unchanged; missing UM is irrelevant to P1.

**P1 synthetic admission (separate from Ivanka qualification; founder correction December 4, 2026):** for every
synthetic sample there must exist ONE of the 17 assemblers (the original
seven including Ivanka, plus the ten PX assemblers) with source-attested
covered integrated output demonstrating both:
- at least 90% of each generating truth's length is reconstructed;
- at least 50% nucleotide similarity on that same reconstruction.

The previous 95% length threshold is superseded by 90% to avoid excluding
otherwise reconstructible genomes with collapsed terminal repeats (including
HIV LTRs). Identity remains 50%; no change to P1 scoring or dominance.

If a sample contains multiple generating sequences, the same assembler
must meet both thresholds for each sequence separately, not an average
or a combination of different assemblers. This admission test covers all
generating truths, including minority truths below 15%; the existing
>=15% scoring roster for C is unchanged. MiCall remap is not one of the
17 admission witnesses. PX witness eligibility does not make PX a
qualifying dominance or RAM rival.

Operational interpretation: use a truth-global / consensus-semiglobal affine
alignment (+1 match, -1 mismatch, -2 gap open, -1 gap extension) of a single
covered final MAX consensus to each truth in either orientation; require at least 90%
of truth positions to have an aligned called A/C/G/T base, and at least
50% exact nucleotide identity over the alignment columns (including
internal indel columns and unresolved bases as nonmatches). Both bounds
are inclusive and must hold on the same alignment. Do not count gaps,
unknown bases, repeated positions or stitched independent fragments as
reconstructed length. One consensus may represent closely related truths
as under the existing score; no contig-per-truth mandate. Record the
alignment method, truth lengths/digests, aligned called positions, matched
bases, alignment columns, output/input/image hashes, and witness assembler.
Do not infer these predicates from C, nominal depth, or an aggregate score.
The previous >=9000 covered-score admission is superseded, not an additional
floor. Missing or failed witnesses mean admission has not been demonstrated;
preserve original evidence and use independently witnessed versioned
calibration replacements only. See the implementation plan
[P1 admission and scoring](../bench/p1-unweighted-admission-20261203.md).
Track redesign under Antonina issue `uXqQqZcuAoj6zJhrFuRPO8-resident`.

Failed/missing rivals or RAM observations are explicitly deferred to P3;
they do not themselves fail P0/P1/P2. Candidate failures where a rival
succeeds fail; genuinely all-failed cases remain unresolved for P3, not
fabricated wins. A missing candidate attempt is not an all-failed case.
Missing RAM on either side (including zero paired RAM observations for an
entire rival) is deferred to P3; it is not a numerical failure. Do not
prioritize recovering, rerunning or filling missing measurements in P0–P2.
Incomplete RAM rows cannot numerically fail either RAM floor or RAM dominance.
Use all complete RAM rows and all existing comparable alignment evidence;
capture RAM normally in new Ivanka runs. Do not optimize R098 or other
incomplete RAM rows in P0–P2. **Founder override, 2026-12-01 23:01 UTC:** P0 is reopened and is the
current target, pending a demonstrated physical pass under the shared-weighted covered alignment metric. Diagnose physical failures
before launching new P1/P2 work. Preserve ongoing executions and existing
measurements. Do not silently alter Q, dominance, floors or the RAM rules:
propose alternative metrics with comparative evidence for explicit founder
approval. P1 follows a demonstrated P0 pass, then P2 and P3; PX backfills
in parallel from spare capacity.
A numerical phase pass means all available checks passed, not proof of
dominance on unobserved pairs. Numerical pass and completeness are separate; full release qualification
requires both, plus the remaining binding intents. P2 preserves P0/P1.
P3 fixes missing/failed comparator measurements without rewriting history.

Use consistently scoped, provenance-bound whole-container sampled process-tree
RSS until a better common measure is validated. Do not mix launcher-only
RSS or incomparable methods, do not invent missing observations, and do
not claim sampled RSS is an exact peak or hard kernel limit. Retain existing timing instrumentation, collection, publication and historical
receipts unchanged. Runtime is diagnostic only: never use it for qualification
or optimize it as an Ivanka development objective. Do not remove timers or
spend effort on their removal. Operational timeouts/liveness remain safety
controls, not quality metrics. Do not optimize or alter MiCall.
Future theoretical work will investigate asymptotic bounds, not timing gates.

PX and remap remain neutral public benchmark methods, not extra private
qualifying rivals absent an explicit roster change. Historical IVA-only and
runtime qualification tools/reports are historical, not current pass claims.
The private current evaluator is benchmarks/expanded/gate.py; the P1
controller uses the same metric implementation.

**Founder correction, December 5, 2026 — mixture-aware alignment.**
For related synthetic HIV inputs with two qualifying truths (each nominally
at least 15%), replace MAX-only alignment with the versioned
`hxb2_count_mixture_jaccard_v1` derived score. Compare supported unphased
allele sets, including deletion, in homologous pinned HXB2 coordinates.
Use Q15 counts, at least 10% observed allele support and depth 100 or 1 for
covered or uncovered respectively. Use Jaccard substitution (2J-1),
affine gaps (-2/-1), and normalize the best contiguous coordinate-aligned
segment by the truth-profile nucleotide length (10,000 maximum).
Insertion evidence is limited to retained 10% insertion strings; uncovered
low-depth insertion sequence is not inferred. No double counting overlapping
regions. Physical, single-qualifying-truth and unrelated-virus scores remain
numerically unchanged. Do not interpret unphased sets as phased haplotypes.

The P1 unweighted covered floor and paired Ψ comparisons now use this
score, as does the covered normalization for other derived comparisons.
Retain immutable historical MAX receipts and source hashes; publish the
new derivation separately. Missing mixture evidence is unavailable, not a
MAX-only fallback or a zero. The separate admission witness, RAM, execution
resource policy, reference blindness, and frozen MiCall remain unchanged.
See [mixture evaluation](../bench/mixture-aware-alignment-20261205.md).

**Founder correction, December 5, 2026 — raw multi-truth alignment (supersedes
the mixture scoring rule above).** Synthetic cases with multiple qualifying
truths (nominal abundance >=15%) use the single length-balanced exclusive
raw assembler alignment score `raw_multitruth_exclusive_alignment_v1`.
Assign distinct contigs only to a best-fitting truth, maximize the mean
normalized Smith–Waterman score, and count missing truths as zero.
Physical and single-qualifying-truth synthetic cases retain the existing
covered final MiCall score. Both hybrid comparison axes use the same raw
value for multi-truth inputs, since no covered/uncovered distinction exists
before mapping. The unweighted P1 alignment floor and paired Ψ use that
hybrid basis; weighted comparisons normalize the same underlying values.
Founder override, December 5 Pacific time: when native FASTA is absent,
use retained unstitched CSV as the best available historical source, with
explicit count-matched or unverified-count proxy provenance. Reject known
count mismatch or conflicting CSV copies. No missing evidence becomes MAX,
stitched consensus or zero. Preserve runtime/RAM and execution outcome for successfully executed
arms with missing raw evidence. Such missing alignment prevents full
qualification. The nonassembly remap comparator has no multi-truth raw
score. Historical final and mixture measurements are retained separately.
Existing admission witnesses and resource/guard rules are unchanged.
Do not launch benchmark reruns to recover deleted historical raw FASTAs
until separately authorized. See [raw scoring](../bench/raw-multitruth-alignment-20261205.md).
