# Ivanka work plan — stateless qualification work graph

The authoritative work graph is
[benchmarks/workplan.py](../../benchmarks/workplan.py). The
[qualification algebra](../qualifications.md) defines numerical objectives;
the [benchmark specification](../benchmark-specification.md) defines the
measurements. This plan defines current work only. When merged, it replaces
the older scheduling policy, not the frozen MiCall and evidence contracts.
The [previous work plan](https://github.com/ottojung/ivanka/blob/dff3718f0e0443623dadd1f53b8cca2a8a3ad88c/docs/bench/ordered-work-20261121.md)
is retained in Git history, including its historical policies and evidence.

## Query

From the repository root on the benchmark host:

```sh
PYTHONPATH=benchmarks python -m benchmarks.qualification_cli --work
```

The live query reads the canonical current signed benchmark-data commit,
validates its signer and snapshot digests, selects one exact integrated
Ivanka image from the signed version registry, and evaluates the complete
published 198+464 sample manifest. It distinguishes a qualification
target from presentation preference, reports all measured candidates
and their coverage, and preserves a verified physical checkpoint when
no jointly evaluated candidate exists. A provisional anchor is not a
campaign launch instruction: resolve CandidateSelection first and
select a coherent exact image explicitly. It automatically discovers the latest
annotated semantic version tag, verifies its signature and exact source
when available, including its signed measured-source/image binding
and equal assembler build trees when the tag target differs. Unknown or
ambiguous version identity, missing baseline or unsupported metric
provenance is reported, never replaced with another version's values.
See [work evidence](work-evidence.md) for inputs and limits.

The query returns every node, its local check, transitive ancestors,
blocking dependencies, launch prerequisites and ready frontier, including
numerical evidence summaries. `work_requires` controls whether unfinished
work is actionable; `launch_blocked_by` names unsatisfied prerequisites.
Unlike cumulative `depends_on`, a launch prerequisite does not invalidate
a locally demonstrated pass. Thus P0 can remain completed on a provisional
physical checkpoint while P1 is blocked from launching. Agents investigate
every ready node (distributing independent work among owners). A node is done exactly when its current local check
is true and every dependency is currently done. No completed flags are
persisted. New measurements or source changes may reopen any node and
invalidate the completion of its descendants. A blocked node's local
check is still evaluated, so useful preparation is visible.

For tests and provisional arithmetic only, provide a numerical JSON
panel: `python -m benchmarks.qualification_cli panel.json --work`.
Manual `--fact` flags and the explicit `Context(panel, facts)` interface
are provisional arithmetic inputs. Live mode reads the shared campaign
and evidence records instead, so cooperating agents see the same work.
Ordinary source-bound records reference the actual measurements or
checks. No private signatures, special verifier authority or protected
accounts are required. Follow [Intent 023](../intents/023-cooperative-benchmark-development.md).
The adapter task includes producing missing evidence and checking
release results.

## Graph

```mermaid
flowchart TD
    CandidateSelection -. launch .-> P0
    CandidateSelection -. launch .-> P1
    CandidateSelection -. launch .-> P2
    CandidateSelection -. launch .-> P3
    CandidateSelection -. launch .-> P4
    CandidateSelection -. launch .-> QMETmax
    CandidateSelection -. launch .-> PerformanceTag
    CandidateSelection -. launch .-> BetaRelease
    P0 --> P2
    P1 --> P2
    Admission --> P2
    Manifest --> P2
    P2 --> P3
    P2 --> P4
    DiagnosticValidation --> P4
    PX --> P5
    P4 --> QMETmax["QMET!"]
    P3 --> BetaRelease["Beta Release"]
    P4 --> BetaRelease
    P5 --> BetaRelease
    EvidenceAdapter --> BetaRelease
    ReliabilityAudit --> BetaRelease
    OutputLocking --> ModelCore
    BlindTest --> ModelCore
    RealisticCohort --> ModelCore
    ModelCore --> ComplexityBounds
    OutputLocking --> ProductionMilestones
    BlindTest --> ProductionMilestones
    RealisticCohort --> ProductionMilestones
    ModelCore --> ProductionMilestones
    ComplexityBounds --> ProductionMilestones
    ProductionMilestones --> ProductionIntegration
    ProductionIntegration --> ProductionRelease["Production Release"]
    BetaRelease --> ProductionRelease
    TagBaseline
    GeneralizationAudit
    PerformanceTag
    TagNoiseCalibration
    Infrastructure
    Publication
    EvidenceCollection
    DevelopmentReview
```

| Node | Local completion check / task |
| --- | --- |
| P0 | Current candidate attempts and required physical alignment observations; QA+ over Physical |
| P1 | Current candidate attempts and required synthetic alignment observations; QA0 and QA+ over Synthetic |
| Admission | Source-attested admission witnesses for all 464 synthetic samples |
| Manifest | Verify the full current cohort identities, not a caller-selected sample subset |
| P2 | QR0 and QR+ over all samples, plus candidate RAM obligations; inherits QA0 and QA+ |
| P3 | QT0, QT+ and candidate counter observations where complete rival rows exist |
| DiagnosticValidation | Calibrate and pin the six diagnostic variants |
| P4 | QMET+ and candidate diagnostic obligations |
| EvidenceAdapter | Maintain snapshot adapter; produce ordinary evidence records and verify release results |
| CandidateSelection | Compare all candidates and first-attempt costs; use the bounded matched bridge when needed; select an exact coherent qualification target before P0/P1 launches |
| GeneralizationAudit | Independently evaluate a locked source on fresh reserved inputs, without using audit outcomes for candidate selection |
| TagBaseline | Reconcile the latest signed version tag with its exact measured source/image and historical scope |
| ReliabilityAudit | Audit synthetic W>0.9, without silently altering admission |
| P5 | Resolve every expected execution and measurement obligation, irrespective of numerical outcome; depends only on PX |
| QMET! | Continuous optimization on matched panels; never done |
| Beta Release | Independently verify full current certificate and deployment readiness; joins the scientific and evidence-completion branches (named Release until 2026-12-21) |
| OutputLocking | Intent 027 milestone 1: lock the assembler's output so that any semantic change breaks a test, before any refactoring (fact `output_locking_complete`) |
| BlindTest | Intent 027 milestone 2, in parallel: blind benchmark image, metrics-only contract and a scoring rule locked before the first blind run; the founder sets up the remote sandbox and secret FASTQs (fact `blind_test_ready`) |
| RealisticCohort | Intent 027 milestone 3: realistic reads and coverage, including low depth (fact `realistic_cohort_complete`) |
| ModelCore | Intent 027 milestone 4: graph or likelihood model in place of the count and ratio cutoffs; after OutputLocking, BlindTest and RealisticCohort (fact `model_core_complete`) |
| ComplexityBounds | Intent 027 milestone 5: tight worst-case time and space bounds for the new core; after ModelCore (fact `complexity_bounds_complete`) |
| ProductionMilestones | Done when all five milestone nodes of [Intent 027](../intents/027-production-readiness.md) are done |
| ProductionIntegration | After ProductionMilestones, properly integrate their results into `workplan.py`, replacing Intent 027's fact placeholders with checks (fact `production_workplan_integrated`) |
| Production Release | Outcome of ProductionIntegration, and Beta Release stays done: Ivanka replaces IVA in MiCall on real samples (fact `production_release_verified`) |
| PerformanceTag | Tag a coherent measured source after a meaningful performance gain without a material regression or loss of an established qualification |
| TagNoiseCalibration | Derive comparable repeated-measurement resource noise spans from retained evidence; do not launch unauthorized reruns |
| PX | All ten additional assemblers and ordinary remap benchmark observations complete; otherwise continue |
| Infrastructure | Always false: inspect actual operational state and recover real stalls |
| Publication | Always false: verify signed publication and terminal receipt progress |
| EvidenceCollection | Always false: list unresolved obligations, collect prospective metrics, backfill retained artifacts and audit missing evidence |
| DevelopmentReview | Always false: review measured candidates, promote improvements, maintain code/test quality |

Dependencies make milestones cumulative. For example P3 includes all of
P2, P0, P1, Admission and Manifest, plus its local QT predicates. P4 is a
parallel branch after P2. P5 is independent of P0–P4 and depends
only on PX. Candidate execution obligations in P5 and EvidenceCollection
are explicitly deferred while the qualification target is provisional;
rival recovery and retained-artifact backfills remain actionable.
A numerical failure does not prevent P5 from completing:
the check is resolution of evidence obligations, not numerical superiority
or successful execution by every rival.
Beta Release joins P3, P4 and P5, together with the verified adapter and
reliability audit. Candidate-specific launches, optimization and tagging
use the shared campaign target. PX and standing operational duties
have no prerequisite and cannot be blocked by scientific qualification. A standing false check explicitly requests agent
inspection; it does not claim that the infrastructure is broken.

## Production track

[Intent 027](../intents/027-production-readiness.md) sets the goal after
beta: Ivanka replaces IVA in MiCall on real samples. Each of its five
milestones is a node (OutputLocking, BlindTest, RealisticCohort, ModelCore,
ComplexityBounds) and ProductionMilestones joins them. ProductionIntegration depends on it and turns
their results into checks in `workplan.py`. Production Release is the
outcome of ProductionIntegration and also requires Beta Release to stay
done. The milestone nodes, ProductionIntegration and Production Release
are fact placeholders until that integration; none is a prerequisite of
Beta Release.

## Work obligations versus qualifications

No data means no numerical counterexample, so a Boolean Q may pass
vacuously. QT0 and QT+ can pass before instruction data exist and reopen
when newly measured evidence disproves them. Numerical uncertainty on
nonempty observations is still unresolved. Do not invent values.
The graph reports whether a node is wholly or partly vacuous, the measured
comparison counts, empirical passes and numerical evidence completeness.
These fields do not alter completion of qualification nodes. The
independent EvidenceCollection node lists pending execution/metric
obligations even when all qualification nodes pass vacuously. Pending
work is grouped by action, metric and status with counts per assembler.
The full exact membership is available with live `--details`. An
independently verified class-wide receipt may resolve an explicit
batch of absent metrics, not unattempted runs or a blanket date waiver.

P5 is separate from the numerical `Complete(Q)` predicate. Every expected
arm must have a verified terminal outcome. Successful arms require their
applicable measurements; missing observations remain pending. A failed
rival is resolved only with an independently verified
`irreducible_assembler_failure` record; an infrastructure failure
or unattempted run is not resolved. A missing metric may be resolved by
a verified `historical_unrecoverable` or `not_applicable` record
with the relevant receipt, never by pretending a measurement exists.
Candidate failures where any rival succeeds remain unresolved.
Resolved unavailability does not count as a numeric observation or turn
`Complete(Q)` true. Beta Release requires P5 resolution, the scientific nodes,
and independently verified source/receipt evidence.

The work graph separately checks that the candidate has attempted all
expected samples, has not failed where a rival succeeds, and has
available relevant measurements where comparable rival data exist.
For RAM and instructions the comparison requires complete rival rows;
for alignment it requires an available rival score. Do not remove hard
samples from the expected manifest or omit known values. For diagnostic
optimization, construct the required pair mask from comparator metrics
and W independently of the candidate; no candidate may improve its
selectable objective by dropping pairs. Compare candidates only against
identical rival evidence/weights, metric versions and pair masks. The
diagnostic check reports a candidate-independent comparator-panel SHA256
over the full expected manifest, current W and available rival diagnostic
values, to detect changed numerical comparison inputs. An
unmeasured objective has no selectable value. These work obligations
do not alter any Q definition. Missing rival evidence is not a numeric
failure; completeness remains separate work.

## Execution policy

Use the current qualification catalogue exclusively. P0 and P1 reuse
the two predicates of QA+ and P1 also requires QA0. P2 adds QR0 and
QR+ over both cohorts collectively, not separate scoped RAM dominance
gates. Historical tags and their exact evidence remain immutable;
there is no separate historical qualification or tag prerequisite.

Use rapid stratified native experiments and small integrated comparisons
with frozen MiCall, followed by formal coherent-source evaluation.
Native proxies are not formal evidence. Promote independently measured
improvements promptly; preserve earlier achieved quality checks on
comparable evidence. Individual physical losses are not automatically
defects. Measure actual experiments, not PR count.

Do not launch a full campaign on a provisional checkpoint anchor.
CandidateSelection is a launch prerequisite for outstanding candidate-specific work. It
reports each candidate's remaining first attempts (662 minus terminal
attempts), comparable failures needing investigation, and missing
alignment observations separately. Counts are execution lower bounds,
not elapsed-time predictions or guarantees of successful qualification.
It reports all pairwise comparisons on shared observed samples;
zero paired observations means unknown performance, not a tie.

When no joint evaluated candidate exists, the graph suggests a bounded
cross-cohort bridge: up to two synthetic challengers with the broadest
measured alignment evidence, compared with a measured physical anchor.
Select up to 12 physical cases with measured anchor alignment and W,
and up to 12 synthetic cases with measurements for both challengers
(or the one available challenger). Deterministic quantile sampling of
rival alignment difficulty and W avoids picking cases by challenger wins.
For each suggested arm distinguish first attempts, failed attempts to
investigate, and successful runs with measurements to recover. At most
36 first attempts are proposed; this is not permission to rerun successful
arms. A single coordinator reviews and pins the exact bridge plan to the
current snapshot before launching bounded experiments. Existing active
arms may finish naturally. Update the plan explicitly if the evidence
changes. The bridge is development evidence, never a qualification or
generalization certificate.

For measured P1 floor failures, the live selection's
`synthetic_floor_triage` lists current QA0 shortfalls (including the
worst-rival bound), compatible alternate exact-version measurements, and
missing/failed/incompatible alternative counts. It uses the same admitted
cohort and current rival observations for every version, including
replacement inputs. The threshold is the selected candidate's actual QA0
threshold, not the historical original-input 90%-of-best diagnostic.
An alternate that meets a case's floor is a development lead only; do
not splice per-sample results, reselect the campaign automatically, or
infer qualification from these measurements.

After the bridge, compare biological performance before execution cost:
do not choose an inferior candidate just because it has more runs. The
coordinator records one exact source/image and expected manifest as the
campaign target in the ordinary shared `campaign.json`; use the default live
query consistently across agents. `--candidate-identity` is inspection only. This is
an explicit campaign input, not persisted graph completion state.
A provisional or explicitly inspected image is not itself a worker
reservation. Keep the historical checkpoint separate from the selected
challenger. Give ready
owned P0/P1 executions first claim on the shared benchmark
worker while their checks are outstanding, then coordinate ready
scientific work. PX/remap backfill whenever no ready higher-priority owned execution
request exists; do not reserve an idle worker based on CI/source readiness.
Let active arms finish naturally. No SAVAGE-specific engineering before
the evidence-completion phase; ordinary PX continues. Read-only diagnostic
backfill, admission, adapter work and infrastructure recovery continue
concurrently. No available-space admission threshold. Never change
frozen MiCall or original images, weaken guards, fabricate measurements,
or rerun completed historical arms solely to obtain missing metrics
without explicit authorization. Preserve all historical evidence.

Use the [fast-loop process](p1-fast-loop-priority-20261128.md) for ownership,
experiment discipline and worker handoff, not its obsolete gate definitions.
The [benchmark specification](../benchmark-specification.md) and qualification
catalogue supersede earlier numerical-objective descriptions.

## Performance tags

PerformanceTag is independent of qualification milestones. It compares the
current exact coherent source with the latest verified performance tag,
using the same expected sample manifest, pinned metric semantics and
identical rival observations. The check is stateless: a source already
tagged needs no new tag, and a subsequent improved source can reopen it.

The five performance axes are mean signed differences across comparable
physical weighted alignment, synthetic hybrid alignment, absolute RAM
savings, absolute instruction savings, and the matched-panel QMET!
objective. Physical alignment uses a common scale including both versions
and available rivals. No-data axes are not victories. Newly observed
pairs alone are not improvements.

Request a tag if at least one measured axis improves beyond its
tag-only deadband, no comparable axis deteriorates beyond its deadband,
no material per-sample resource spike occurs, and no previously
demonstrated qualification is lost. A qualification
crossing is reported but cannot by itself trigger a tag on a tiny
measurement fluctuation. Do not count vacuous passes as demonstrated
superiority. These thresholds do not change any numerical qualification.

The provisional practical thresholds are 0.0001 weighted physical
alignment, 1 synthetic alignment point, and 0.001 QMET! (mean changes).
One synthetic point is one unit of the existing hybrid score (raw
multi-truth is scaled to 0–10000; single-truth uses its native covered
alignment points), not one percent. For RAM and instructions, average the per-sample absolute deadbands
over the matched observations: RAM max(4096 bytes, 1% of tagged RAM,
verified repeat span); instructions max(1000 instructions, 0.1% of
tagged instructions, verified repeat span). Changes inside or on the
deadband are equivalent for tagging. These floors are provisional
operational choices, not empirically established uncertainty estimates.
Use retained same-image/input distinct successful receipts to measure
observed RAM spans; accept recorded comparable repeat
spans for resource axes. Report complete, partial or absent calibration.
Also veto a tag if any matched sample's resource regression exceeds
max(5% of its tagged value, five times its individual deadband).
This is a tag-only material-spike guard; it neither changes absolute
resource dominance nor the numerical floors. The independent
TagNoiseCalibration node remains open until a verified
calibration exists; do not rerun historical arms without authorization.
The current candidate must retain every prior measured candidate metric,
attempt every expected sample, and satisfy candidate evidence obligations
where comparable rival values exist. Do not tag a failure in place of
a formerly successful candidate. Unknown or incompatible panels request
reconciliation rather than tagging.

Use the latest accepted performance tag as the reference; preserve its
evidence and never move existing tags. A tag is a measured checkpoint,
not a full release certificate. Verify source/image identity, publication
and the underlying evidence before actually creating it. The
numerical check neither authenticates inputs nor writes Git tags.

For a provisional query, supply a prevalidated baseline JSON of the form
`{"tag": "...", "source": "...", "panel": {...}}` and the current
measured source identity:

```sh
python -m benchmarks.qualification_cli panel.json --work \
  --source CURRENT_SOURCE --tag-baseline tagged-panel.json
```

Live mode discovers the signed snapshot and latest annotated version tag.
A tag without a unique exact measured image remains an open reconciliation
task; no tag is requested on guessed source equivalence. Private receipts
and ordinary evidence records can supplement the public snapshot.
No stored graph completion state is needed.


## Independent generalization audit

The canonical 198 physical and 464 synthetic samples are development
and qualification data. Repeated candidate selection on them can
overfit, even if strict numerical predicates and matched comparison
rules are implemented perfectly. They cannot retroactively become a
genuine held-out set by taking a random subset today.

GeneralizationAudit is an independent work node, not a new qualification
or release prerequisite. Before a candidate-selection generation,
reserve a fresh, independently curated audit panel (new physical
samples/libraries and synthetic inputs with independent truth genomes or
generator seeds, representing the intended deployment distribution and
difficult mixture families). Keep input and outcome access separate
from development and qualification selection. Record the manifest,
provenance, input hashes, exclusion of training/development duplicates,
metric revisions, comparator roster, intended analysis and disclosure
policy before evaluating the locked source/image. Reuse fixed scientific
metrics where applicable; report measured denominators, failures,
paired effect sizes and uncertainty, not just binary passes. A small
pilot is useful but cannot establish universal generalization.

Record the actual source-bound protocol
and completed evaluation, not just the existence of a panel, before
issuing `current_generalization_audit_verified`. This fact records that
the audit was performed, not that it found a favorable result. Its
outcomes do not participate in automatic target ranking, tags or Q
predicates. Publish the result as an audit; if it informs future tuning,
the exposed samples become development evidence and reserve a new
independent panel for the next confirmatory audit. Do not repeatedly
test alternatives against the same supposedly hidden outcomes.

The automatic qualification target ranking continues to use measured
canonical qualification progress. Equal-ranked joint candidates prefer
the verified incumbent where eligible, otherwise a stable older-source
order; a newer commit alone is not evidence of improvement. The
matched performance profiles and audit remain distinct. No new held-out
data or audit result is assumed to exist merely because this node is
defined.
