# Ivanka contributor and agent orientation

## Current development authority

Fetch the current default branch before accepting work. Read the
[qualification algebra](docs/qualifications.md),
[benchmark specification](docs/benchmark-specification.md), and
[work graph guide](docs/bench/ordered-work-20261121.md).
Query the stateless [work graph](benchmarks/workplan.py) using
`PYTHONPATH=benchmarks python -m benchmarks.qualification_cli --work`
on the benchmark host. Investigate all ready nodes, including PX,
infrastructure, publication, evidence collection, performance tagging and
development review. Display-preferred pilots do not replace the qualified
checkpoint. When CandidateSelection reports a provisional anchor, select
an exact coherent campaign target before launching full benchmark work.
P0/P1 launch prerequisites and deferred candidate evidence actions enforce
this. Review the bounded cross-cohort bridge and remaining first-attempt
counts; agree on one campaign target in the shared campaign.json
record. Use --candidate-identity only for inspection. GeneralizationAudit uses genuinely fresh independent inputs,
not a subset of the already optimized canonical cohort.
No historical achievement makes a node permanently done. Numerical
qualifications pass on available observations, including vacuous passes;
candidate execution and missing-measurement obligations are separate
work checks. Do not claim full evidence or release qualification from
a vacuous pass. EvidenceCollection lists unresolved obligations;
P5 accepts only verified terminal outcomes and documented irreducible
evidence gaps. The live adapter reads the signed public snapshot and
ordinary private evidence records.
For snapshot-only refresh proposals whose canonical readback preserves all
records, use the [cooperative snapshot adoption helper](docs/bench/work-evidence.md)
rather than an ad hoc digest-check-and-replace script. Other writers of the
shared bundle should hold the same adoption lock across compare and replace. Follow [Intent 023](docs/intents/023-cooperative-benchmark-development.md):
assume honest cooperating agents and benchmark optimizers; do not design
against malicious collaborators. Keep coordination simple. Record actual
scientific evidence and source/input identities, not security attestations. Historical certificates and
tags stay immutable but are not current work-graph prerequisites.
Retired instructions, not elapsed time, are the new computational-work
objective. Follow the work graph rather than stale board comments or
historical phase names. MiCall freeze, reference blindness, source
integrity and neutral publication remain binding.

## Human-facing work graph reports

When answering a human about development priorities, progress, or work
selection, prefer to include an SVG of the work graph alongside the
written report. Generate it from the current graph query, not a separate
hand-maintained plan. Include all current nodes and distinguish ordinary
completion dependencies from launch prerequisites (for example, solid
versus dashed arrows). Show completed, ready and blocked nodes with a
clear legend; separately highlight the nodes you chose to work on in
this report or work session. A highlight is a selection, not proof of
execution or completion. Distinguish planned work from work actually
performed, identify the candidate and evidence snapshot, and label
provisional or stale evidence honestly. Use readable labels, sufficient
contrast, and status text so that color is not the only signal. Include
an inline rendering when supported, otherwise provide the SVG as an
attachment or link. Do not commit generated status SVGs to the source
repository merely to report progress.

Produce these report visualizations only for human-facing answers. For
agent-to-agent messages, board handoffs, machine queries, logs and other
automated consumers, use the structured work-graph output or concise
text instead; do not generate SVGs. The visualization is presentation,
not a source of scheduling authority or a new work obligation.
For a saved live-query JSON, use the presentation-only DOT exporter and
Graphviz where available:

```sh
PYTHONPATH=benchmarks python -m benchmarks.work_graph_dot work.json \
  --selected EvidenceCollection --selected EvidenceAdapter | dot -Tsvg > work.svg
```

The exporter uses the actual node statuses and both prerequisite types
in the saved query. It never queries or changes the live graph; a saved
report is not automatically current.

## Non-negotiable: MiCall is frozen

**Do not fix or modify MiCall, no matter which defect, performance issue,
crash or timeout is discovered.** The common MiCall clinical base and all
seven source-pinned images must remain unchanged. MiCall bugs are
diagnostic/reporting opportunities only, not implementation work.
Historical fork-only patch permissions do not override this prohibition.
Change only Ivanka Rust or external benchmark tools without affecting
MiCall's execution. Never propose, merge or deploy a MiCall patch as a
benchmark fix. See [binding frozen-base policy](docs/bench/frozen-micall-base.md).


**Start with [README: Pipeline objective](README.md#objective-maximize-end-to-end-micall-benchmark-scores)
and [docs/assembly-objective.md](docs/assembly-objective.md).**


## Benchmark data publication (founder, December 3, 2026 UTC)

Publish generated website data only to the dedicated signed rolling
`benchmark-data` branch. Never add generated `site/bench/data/` files to a
source branch or merge the data branch into source. See
[the data-branch contract](docs/bench/benchmark-data-branch.md).

**Every measured version must be discoverable on the website.** Register each
development, experimental or production execution source before launch; the
read-only publication collector verifies terminal receipts and publishes
versioned values automatically. The selected-candidate handoff and development
campaign CLI register their sources automatically on Marceline-dev. For other
supported sources use the registration CLI in
[the version publication contract](docs/bench/image-version-publication.md).
An experiment is not finished until the agent records its publication request
ID and independently checks the signed snapshot for the exact source, image
(or mounted binary), and measured case count. Explicitly report a publication
blocker; never mark publication complete merely because a job is scheduled.
Do not drop failed or missing evidence, invent a score, or copy a prior image's
values. Native-only runs are not comparable integrated MiCall measurements;
register their subsequent integrated executions, not native scores in disguise.


## Scheduling and scientific scope

The work graph and benchmark specification define current priorities and
measurement rules. The [fast-loop process](docs/bench/p1-fast-loop-priority-20261128.md)
governs shared worker handoff and experiments. Prioritize actual ready
executions, not idle reservations. Ordinary PX/remap continue; no dedicated
SAVAGE engineering before the evidence-completion phase. Preserve all
observations and let active arms finish naturally. Do not modify frozen
MiCall or rerun completed historical arms solely to recover missing
metrics without explicit authorization.

## Founder metric migration — December 1, 2026 UTC (recorded December 7, 2026)

Binding founder decision, tracked in Antonina issue
`Sjzr8cwpuaMbbqRWwivgwN-safer`: the main/default "Final MiCall alignment"
metric is the uncovered (coverage-unfiltered) final MiCall consensus, using
MAX rows from `conseq_all.csv` (MiCall `ignore_coverage=True`, minimum 1, not
100). Selection preserves the final stitched stage and eligible
assembled-contig seed identity and excludes reference-only, region, non-MAX
and duplicate rows, matching the existing final scorer semantics
(`benchmarks/uncovered_consensus.py`, revision
`uncovered_whole_seed_max_v1`).

Frozen MiCall, images, assembler execution and original receipts do not
change. Original covered scores and provenance are preserved and stay exposed
as `covered_alignment_score` diagnostics, with low-coverage diagnostics
(counts/fractions of called final bases with MiCall depth below 100, explicit
denominators, unknown/missing handling) alongside; there is no new
low-coverage gate. The demonstrated December 4 P0 numerical pass (weighted
covered alignment) is preserved, not reopened; RAM rules are unchanged.
Retained data is rescored offline with digest-bound sidecars, fail-closed on
missing/unverifiable outputs, with no old-score fallbacks and no mixed score
definitions in any gate or comparison. The two canonical CI jobs stay under
one minute. Versioned rollout (canonical scoring, independent readback,
guarded runners, P1/P2 diagnostics, website labels, PX/remap availability)
is tracked in the migration issue.

## Verified development checkpoint — December 4, 2026 UTC

The numerical P0 gate is now demonstrated by the exact promoted PR807
candidate on all 198 physical samples, with strict all-real-r alignment
dominance against all six frozen rivals and no per-sample errors.
Comparable seven-way RAM remains incomplete; this is not full
qualification. See [the pinned numerical P0 readback](docs/bench/p0-numerical-pass-20261204.md).
Preserve the historical evidence. Recompute current work-node status
for the current candidate, not the historical checkpoint.

**Founder priority, December 4:** ensure unattended PX and automatic
new-measurement collection/publication liveness. Track real terminal receipt
and independently verified signed-snapshot progress, not merely process
uptime. Repair concrete stalls and maintain automatic recovery; never weaken
the guard, invent unavailable measurements, or interrupt active benchmark
arms to force a progress signal. Keep the scientific P1 work active in
parallel. See Antonina issue `6OOON8wW7uVmwUblvp5G9t-moderate`.

## Counted later attempt and fresh R184 arm for P0

Founder decision, 2026-12-12 UTC: to let P0 complete, two narrow exceptions to
the no-rerun boundary apply to the current candidate image
`66d6acfbdd11e6a6b3e4a02cc147f39d7a896fb9f43a21b69680d4c988d78bdd` only.
R184, which has no durable attempt on that image, gets one fresh candidate arm
under the current pins. R128's later complete success on the same image and
input (evidence `cf1625bf…`, covered 1082) counts instead of its earlier
preferred failure; the exact pins live in `COUNTED_ATTEMPTS` in
`benchmarks/work_evidence.py` and any drift fails closed. This is not a
general "best attempt" rule: every other sample keeps first-attempt semantics,
and no rival is rerun.

Founder decision, 2026-12-15 UTC ("Retry them"): 66 physical attempts of the
5b170c6 candidate image
`726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff` all failed on
2026-12-13 between 14:00 and 19:30 UTC, in one likely outage whose logs were
lost. Each of those 66 samples was retried with the same image and input, and
its one later complete success counts instead of the earlier failure,
as for R128. The exact pins are the 66 entries for that image in
`COUNTED_ATTEMPTS`. Every other attempt keeps first-attempt semantics, and no
rival is rerun.

## Counted rerun of a purged success

Founder decision, 2026-12-17T18:44:15Z UTC ("Rerun them"): on 2026-12-14 a
disk purge deleted the whole local evidence roots of published frozen-rival
successes on intent 024 replacement inputs, so their output-derived
diagnostics can no longer be measured. Each such arm whose every matching
grant's evidence root is gone runs once more, under a pinned
`ivanka.p1.sanctioned-rerun-purged-success.v1` authorization
(`benchmarks/expanded/p1_sanctioned_retry.py`) that names this decision, pins
every matching historical grant and re-reads the published raw evidence. A
further grant for the same arm stays refused. The rerun's result, success or
failure, counts in place of the published primary success, so every counted
metric of the arm comes from one run; the exact pins live in
`COUNTED_PURGED_RERUNS` in `benchmarks/purged_reruns.py` and any drift fails
closed.

Founder decision, 2026-12-17T19:27:14Z UTC ("Rerun the 12"): twelve of those
arms kept their evidence root, but their terminal seals pin only the
consensus outputs and not `nuc.csv`, so their reliability weight cannot be
recomputed from sealed bytes. They run once more on the same terms under
`ivanka.p1.sanctioned-rerun-unsealed-table-success.v1`, which pins the kept
seal and requires that it lacks `nuc.csv`; their new result counts in place
of the kept one through the same table. Arms whose sealed evidence survived
are measured, not rerun, and no other arm is rerun.

Founder decision, 2026-12-17T20:47:14Z UTC ("Rerun them"): 65 frozen-rival
arms on intent 024 replacement inputs are published as failures, and P5 can
resolve a failure only as an irreducible assembler failure. Of the 35 with
surviving records, 32 show a measuring-harness fault (lost watchdog or
container identity, broken timing) and 3 hit the 4 GB memory limit, for
which the rerun is the retry a resource failure needs before it can count
as irreducible. These 65 run once more on the same terms under
`ivanka.p1.sanctioned-rerun-failed-arm.v1`, which re-reads the published
failure from the publisher's ready readbacks and pins the sealed failure of
any prior root that survived. The new result, success or failure, counts in
place of the published failure through the same table with
`replaced_outcome` set to `failure`. No other failed arm is rerun.

Founder decision, 2026-12-18T02:18:29Z UTC ("Mark unavailable"): 52
original-rival arms (MEGAHIT 19, SPAdes 23, HaploFlow 7, ABySS 3, all real
samples) have no uncovered exact likelihood because the calculation exceeds
the 20,000,000,000-cell budget and its one 80,000,000,000-cell retry. A
read-only count put them at 82 to 404 billion cells each. Both budgets stay
as they are. P5 resolves exactly these arms as `not_applicable` through a
reviewed roster (`benchmarks/work_likelihood_budget_resolution.py`) that
requires each member's signed retry refusal and no published value. No
number is filled in; a later measured value needs explicit reconciliation.

Founder decision, 2026-12-18T05:47:47Z UTC ("Drop precision"): QMET+ and
QMET! score five diagnostic advantages: exact coverage, likelihood,
continuity, k-mer recall and soft-clip count. On the known-truth readback
(`benchmarks.work_diagnostic_validation`, 283 single-truth canonical cases,
build 06d1c57) their strict agreement with truth ordering was 72% to 95%,
while k-mer precision agreed on 39%. K-mer precision is still measured,
published, retained and required as evidence; it is not scored. This
readback and decision constitute the DiagnosticValidation fact for these
five pinned uncovered-stage variants.

Founder decision, 2026-12-18T06:20:23Z UTC ("Count in P4 too"): QMET+ and
QMET! also score `maybe_normalized_alignment_score`, the sixth advantage:
the unweighted hybrid alignment divided by 10,000 on synthetic rows, where the
truth is known, and exactly 0 on every physical row, which has no known
truth. It is derived from stored hybrid alignment, so it adds no stored
evidence, and it is the known truth itself, so it needs no readback. Every
physical row is a tie on it; a physical pair can win at most five of six
directions. That dilution was accepted with the decision.

## Single rerun of two 6796a50 rows

Founder decision, 2026-12-18T15:58:49Z UTC ("Rerun both"), an exception to the
2026-12-16 one-run rule for the candidate image
`5dd0d562e66863b35f5ab3580ee5e44ee265e845f58f743504b37211906e1daa` (source
6796a50) only. Two rows run once more with the same image and input. H017
(intent 024 replacement input of amplicon_hotspots-s000) was published as a
failure whose guard error was the measuring harness's memory watchdog, while
Ivanka built its contig. H404 (strand_bias-s003) succeeded at 372.3 MiB peak
RAM against a 371.4 MiB P2 limit; source 06d1c57 used 353.9 MiB on the same
row with the same single contig. Each rerun counts in place of the published
attempt, whatever its outcome, so every metric of the row comes from one run;
it is not a median and not a best-of. H017's pins live in
`COUNTED_PURGED_RERUNS` (`benchmarks/purged_reruns.py`) with `replaced_outcome`
`failure`; H404's live in `COUNTED_ATTEMPTS` (`benchmarks/work_evidence.py`)
with `replaced_outcome` `success`. Any drift fails closed. No other row is
rerun.

## Memory-cap failures of rivals on replacement inputs

Founder decision, 2026-12-18T19:10:41Z UTC ("Count caps, rerun rest"): a
frozen-rival arm on an adopted intent 024 replacement input whose counted
outcome is a failure at the 4 GB memory cap is a genuine failure of that
assembler, as a physical row's resource-contract failure is, and resolves its
P5 execution obligation as `irreducible_assembler_failure`. The cap is shown
by the replayed arm itself, never by a log line: the kernel's cgroup
out-of-memory kill at the 4,000,000,000-byte limit, or the shared guard's
observed whole-tree RSS above it, on the exact arm whose evidence digest the
signed publication holds (`benchmarks/work_replacement_rival_cap_failures.py`).
At the decision 38 such abyss arms qualified, 15 of them on the sanctioned
rerun. Every other failed rival arm on a replacement input (measuring-harness
faults, and the three haploflow reruns stopped by the 2026-12-18 container
restart) runs once more on the same terms, and that run counts in its place.

## Never-measured rival arms on replacement inputs

Founder decision, 2026-12-18T20:24:32Z UTC ("Rerun them"): a frozen-rival arm
on an adopted intent 024 replacement input that was granted but never
measured, so the signed publication holds no outcome for that rival on that
input, runs once more on the same terms, and that run counts as the arm's
outcome. At the decision 72 such arms were open in P5: most were refused for
capacity right after their grant, others lost the watchdog, failed teardown
or lost their whole folder, and three on H165 were blocked by an older grant.
The authorization (`ivanka.p1.sanctioned-rerun-never-measured-arm.v1` in
`benchmarks/expanded/p1_sanctioned_retry.py`) pins every matching grant,
requires each prior root to be gone or to hold no terminal outcome, and
refuses an arm that already has a published outcome.

## Attempt, rerun and counting procedure

Founder instruction, 2026-12-18T23:56:08Z UTC: "don't ask me these
questions. instead let's make sure that the decision procedure is well
specified." [Intent 025](docs/intents/025-attempt-rerun-and-counting-procedure.md)
turns the decisions above into one procedure that agents apply themselves,
for the candidate and every rival: each arm counts exactly one whole run; a
grant that ends in a harness fault (classified from the grant's own records)
counts for nothing and the arm is issued again on the same terms, at most
five grants in all, after which P5 records it as `infrastructure_unavailable`
and only that assembler is left out on that sample, its earlier numbers unused
(2026-12-29T18:19Z "Only that assembler");
a measured outcome or a proven assembler failure stands; a counted outcome
whose evidence was lost runs once more, once for each loss (2026-12-29T16:24Z
"Yes to both": a rule-4 rerun whose own folder is later lost runs again);
a wall-time failure whose own kernel accounting shows processor time under a
tenth of the limit and the disk holding it up over a quarter of the limit is a
harness fault, for Ivanka and every rival alike (2026-12-29T17:21Z "Adopt the
rule"; a run without such accounting keeps its count);
exact computation budgets stay fixed.
Further grants under it use `ivanka.p1.sanctioned-rerun-procedure-025.v1`.
Only a case the procedure does not decide goes to the founder.

## Release certificate

[Intent 026](docs/intents/026-release-certificate.md) defines the two last
facts of the work graph. `authenticated_adapter_ready` cites a passing
`python -m benchmarks.release_certificate adapter` report (signed snapshot,
locatable evidence, no pending candidate obligation, deterministic query).
`current_full_certificate_verified` cites a passing `verify` of a certificate
that binds a signed tag, its measured source and image, the snapshot, the
evidence bundle, the work-graph result with every Beta Release prerequisite done,
and green check runs on the tag target. Neither command writes Git state.

## Production readiness

Founder decision, 2026-12-21 UTC: "the end goal now should be production
readiness", and "production readiness means Ivanka replaces IVA in MiCall
on real samples." [Intent 027](docs/intents/027-production-readiness.md)
records the milestones and their order: output-locking tests before any
refactoring; blind test data (a remote jailed sandbox returning only
metrics; the founder sets up the remote side and the secret FASTQs) in
parallel, with its scoring rule locked before the first run; realistic
reads and coverage; a simpler model-based core; formal worst-case time and
space bounds last. Rejected: a wrong-sequence penalty and noise-aware
resource checks. Not adopted: keeping very close strains apart. The work
graph's former Release node is now Beta Release; ProductionMilestones
points to Intent 027, ProductionIntegration (after it) integrates the
results into `workplan.py`, and Production Release is its outcome. Production
Release also requires Beta Release to stay done (founder, 2026-12-21: "Add
it").

Founder decisions, 2027-01-02 UTC, on the blind test: "i want no difference
between the code that runs those blind samples and the current ones"; the
results go to their own public branch ("Yes, public branch"); images come
from GitHub Packages, and "benchmarks reference those images from github
uniformly, not exceptionally". So hidden samples are a physical cohort of
the open campaign (B### names), run on their host by
`benchmarks/durable/host.py` and published on `benchmark-hidden`; every host
pulls every image from `ghcr.io/ottojung/ivanka-benchmark-images`
([blind-test.md](docs/bench/blind-test.md)).

## Resource checks compare cost per share of best

Founder decision, 2026-12-20 UTC ("With gentler factors", message
cmsg_01HXcEhREUNnAc1NnrFquBucUzsVFvcnSArsC8tvvATso6; asked for at 00:04Z
and 00:05Z as smooth quality-aware scoring for both the time and RAM
checks, factors proposed at 03:35Z, and "i don't want the weighting to
exclude any samples" at 03:48Z): QR0, QR+, QT0 and QT+ compare raw cost
divided by each arm's share of the best output on that sample.

- Synthetic samples: share = hybrid alignment / best hybrid alignment on the
  sample (known truth).
- Physical samples: share = covered alignment / max(100, best) times
  best NLL / NLL (exact mean pair NLL) times unclipped share
  ((1000 - soft clips) / (1000 - fewest soft clips)).
- Zero output counts as one point, so no cost is infinite. A factor missing
  for any arm is left out for every arm of that sample. No sample is
  excluded by the weighting; only the existing rule that resource checks
  compare complete seven-tool rows decides which rows are compared.

Evidence at the decision: the literal product (likelihood ratio and
fewest-clips / clips) collapsed shares (Ivanka's median 0.32 on physical
samples) and failed 24 time and 116 RAM floors on synthetic rows; the
tempered factors give physical median shares of 0.96-0.99. Not W: W(S) is
one weight per sample; the share is per arm, the M(S) part of the Dec 3
score. This supersedes the half-of-best cutoffs below.

Superseded history:

Founder decision, 2026-12-12 UTC: in QR0, a rival that built under half of
what the best rival built on a sample (hybrid alignment on synthetic samples,
covered alignment on physical ones) does not set that sample's RAM floor.
Such a rival is cheap because it assembled almost nothing, so it is no fair
bar for memory. Evidence at the decision: 17 of 297 rows with every rival
measured had a near-empty cheapest rival; on cycle_bursts-s006 IVA set a
367 MB floor with alignment 11 while MegaHIT and SPAdes used 444-446 MB.

Founder decision, 2026-12-19 UTC ("Extend the rule", message
cmsg_01HXcEhREUNnAc1NnrFquBucKhqJ3gC9z53HyUzPR3Qj68): the same rule applies
to QT0, the retired-instruction floor. Evidence at the decision: on H418
(systematic_errors-s001) velvet built alignment 605 against the best rival's
9870 and ran in 1,121G instructions, a floor of 1,602G that MegaHIT (1,636G),
SPAdes (1,709G) and Ivanka (1,683G) all missed while writing the same 9,057-nt
genome. QR+, QT+ and every other floor keep all rivals.

## Main carries only measured Ivanka builds

Founder request, 2026-12-21 UTC, after v0.1.0-beta.1: "set up Antonina
workers ... to constantly improve Ivanka, like basically work on the
maximization task without violating any of the P0 to P5." The maximization
task is the QMET! node (Maximize MAG_EXTRA on identical comparator panels).
This supersedes the promotion rule in the next section wherever they differ.

- Main's Ivanka build tree (`src`, `Cargo.toml`, `Cargo.lock`, `build.rs`,
  `source_lints`, `tests`, the paths tag binding compares) is always the build
  tree of a measured source listed in
  [benchmarks/measured_builds.json](benchmarks/measured_builds.json).
  `python -m benchmarks.measured_builds check` verifies a commit; on every push
  to main the canonical suite asserts it
  (`test_measured_builds.test_main_carries_a_measured_build`). Changes outside the build tree (benchmarks, docs,
  scripts, site) land on main as before.
- Ivanka source improvements go on branches from `maxloop/next`, the
  integration branch. Before one is merged into `maxloop/next` it needs green
  Rust tests, formatting, the CI clippy set and reference isolation, a native
  output-identity and metric comparison against the current `maxloop/next` on
  the cohort inputs (disclosing every changed output), and one independent
  approving review of the exact commit. Native proxies never claim QMET!.
- The measuring loop on marceline-dev (s6 service `ivanka-maxloop`, files in
  `/workspace/ivanka-maxloop`) measures each new `maxloop/next` build tree with
  one full candidate campaign, publishes it, builds its private evidence and
  queries the live work graph. It lands that build on main, appends it here and
  signs the next `v0.1.0-beta.N` tag only when P0, P1, P2, P3, P4, P5, PX,
  EvidenceAdapter, ReliabilityAudit and DiagnosticValidation are completed and
  the QMET! objective strictly exceeds the current main build's on the same
  snapshot and comparator panel. Otherwise main keeps its build, and the
  verdict with the failing checks is posted on the board for the developers of
  `maxloop/next` to fix forward or revert.
- Intent 025 governs every attempt, rerun and count in these campaigns.
- Founder decision, 2026-12-30 UTC: "should still make tags for good builds."
  A measured build whose live work graph reports P0 to P5 done, but whose
  QMET! objective does not beat main's, is still tagged: the next
  `v0.1.0-alpha.N`, signed, on the exact commit the build was measured from.
  The message says that it is not a beta and does not replace main's build,
  lists what passed and what was not run, and gives its QMET! objective
  beside main's, with the image, snapshot and work graph readback digest as
  for other tags. Main and its build stay as they are. The first such tag is
  `v0.1.0-alpha.13` on build 1efc0e23.
- Builds main has carried, newest last (details in `benchmarks/measured_builds.json`):
  `v0.1.0-beta.1`, source 49807814, image 8b5167f1, QMET! 0.19738 on snapshot
  752953f3; `v0.1.0-beta.2`, source f6a9b22e, image 820c6e7d, landed
  2027-01-02: every gate above completed on snapshot bd5ae32c, QMET! 0.19776
  against beta 1's 0.19689 on that snapshot and the same comparator panel.

## Main is the current best established assembler

Founder decision, 2026-12-01 UTC: keep the best established Ivanka
implementation on the default branch, not stranded on experimental branches,
draft PRs or release-only tags. Promote demonstrated improvements promptly;
do not wait for unrelated milestones. Main is the
development champion, not necessarily a fully qualified production release.
Full release acceptance and all immutable evidence requirements remain unchanged.

Before promotion, review the exact source, compare actual frozen-MiCall
integrated scores with the current champion on relevant cases and controls,
and run canonical Rust tests, formatting, CI lint and reference-isolation
checks. Use available comparable evidence under the current score definition;
disclose unmeasured scope and regressions. Native proxies alone are not sufficient to assert final pipeline
improvement. Prefer the best defensible coherent source, never a per-sample
maximum assembled from different versions. Integrate source without
overwriting newer infrastructure; preserve exact benchmark source/image
provenance and old tags. Do not recover missing historical RAM solely to promote a development improvement.
Preserve the demonstrated December 4 P0 numerical pass. Revert a demonstrated
regression or replace the champion with a better evidenced source promptly.

Alpha.7 (exact source 7dbdbaefb1155f634a760034287cc9d480099bf9)
is the initial established champion: physical-198 milestone, no claim of
P1 or full production qualification. Historical P1 experiments are retained; synthetic cohort preparation and actual admission-witness runs proceed alongside P0.
Alpha.8 is the signed December 4 numerical P0 source checkpoint
(`dab46923ab98aa92f664d9d79a45008d959af43e`), with the same assembler
source as the exact measured PR807 candidate. Preserve the P0 checkpoint; the tag is not a production release.
The current development champion retains the scoped disjoint-component
membership, secondary-cycle repair, ordered compact read-index and joint
original-pair cover fallback, and adds conservative read-backed reservoir
recovery, ambiguous-pair mosaic splitting, distributed collinear split
recovery, conservative collinear pair refinement and bounded residual
abundance-graph recovery, with lossless adaptive read-index packing and
exact solid-seed count prefiltering (exact measured source
`0a8c65dc524a2987502948edfec5d48a3b04b9bc`).
See [combined memory promotion evidence](docs/bench/p1-combined-memory-development-champion-20261206.md),
[residual graph promotion evidence](docs/bench/p1-residual-graph-development-champion-20261206.md),
[collinear refinement promotion evidence](docs/bench/p1-collinear-refinement-development-champion-20261206.md),
[collinear split promotion evidence](docs/bench/p1-collinear-development-champion-20261206.md),
[mosaic promotion evidence](docs/bench/p1-mosaic-development-champion-20261206.md),
[reservoir promotion evidence](docs/bench/p1-reservoir-development-champion-20261206.md),
[joint-cover promotion evidence](docs/bench/p1-pair-cover-development-champion-20261205.md),
[compact promotion evidence](docs/bench/p1-compact-development-champion-20261205.md),
[scoped promotion evidence](docs/bench/p1-scoped-development-champion-20261205.md)
and [preceding combined champion](docs/bench/p1-combined-development-champion-20261205.md).
This is not a second P0 gate evaluation or a P1 pass.
Review stale stacked PRs and close or supersede only proven incorporated or
abandoned proposals, preserving their branches, provenance and negative results.

## Required execution intents

**All twenty-one intent records are cumulative and binding. New requirements do
not supersede the reference-blindness, dominant-sequence, original 198-sample
Ψ qualification, provenance, or source-quality requirements.** See
[the complete intent index](docs/intents/README.md).

The following are **non-negotiable architectural target contracts**, not
descriptions of what the existing qualifying image already implements:

- **[Intent 001: Rust-only Ivanka execution](docs/intents/001-rust-only-execution.md).**
  All production assembly behavior, including read-backed selection, trimming
  and tiling, belongs inside the Rust executable. MiCall invokes that binary
  directly. Python is restricted to benchmark/test generation, execution,
  scoring, and analysis—not Ivanka's production assembly path.
- **[Intent 002: default direct invocation parity](docs/intents/002-default-invocation-parity.md).**
  MiCall and benchmark runs must use the **same Rust executable and defaults**,
  with an **empty Ivanka child environment**, the required `--reads1`,
  `--reads2`, `--output` arguments and, when available, verified same-sample
  read-derived G2P contigs passed as `--seeds`. Never rely on environment
  tuning, wrappers, hidden configuration, or benchmark-only parameters.

- **[Intent 003: reference blindness](docs/intents/003-reference-blindness.md).**
  No known reference or evaluator score may steer assembly or postselection.
- **[Intent 004: dominant haplotype is a pipeline goal](docs/intents/004-dominant-sequence.md).**
  Ivanka alone need not reconstruct **any** haplotype, not even the dominant
  one. It supplies honest read-derived intermediate evidence, including
  valid partial or empty FASTA. **MiCall with Ivanka integrated** must recover
  the most abundant identifiable viral haplotype. Do not add standalone
  contig completeness, full-length reconstruction, or minority recall gates
  beyond the specified multi-truth raw alignment metric;
  do not fabricate phase or corrupt original-pair evidence.
- **[Intent 021: historical alignment and RAM qualification](docs/intents/021-alignment-ram-qualification.md).**
  Preserves the exact historical criteria and evidence; no longer a current
  work-graph qualification or tag prerequisite.
  The new [qualification catalogue](docs/qualifications.md) and
  [benchmark specification](docs/benchmark-specification.md) define current
  numerical objectives; the [work graph](benchmarks/workplan.py) defines
  dependencies and candidate work obligations. Preserve safety timeouts,
  collect prospective [kernel resource metrics](docs/bench/kernel-accounting.md)
  for every new sample/assembler using the common pre-workload collector.
  Never rerun a completed historical arm solely to fill these fields
  without explicit authorization. Wall-clock timing remains diagnostic.
- **[Intent 007: independent, cohort-driven Assembler Bench](docs/intents/007-assembler-bench.md).**
  Assembler Bench is a **separate benchmark application**, currently hosted
  under `/bench/`, not an Ivanka product dashboard. Each cohort declares its
  own assembler roster; all assemblers receive identical comparison and
  presentation treatment. The public website, schemas and site-specific
  instructions must contain **no project-acceptance or eligibility framing**,
  including the terms "qualifying", "nonqualifying", "qualification",
  "ineligible" and "gate". Present measured data, provenance, failures and
  missingness instead. Ivanka-specific release gates are enforced only by
  Ivanka's private evaluation and project requirements, never the website.
- **[Intent 008: HXB2-derived synthetic truth](docs/intents/008-hxb2-synthetic-truth.md).**
  All new synthetic biological genome truths must be HXB2, random
  homologous HXB2/other-HIV-subtype recombinants, or those with at most
  **5% uniformly random, non-targeted substitutions**. No arbitrarily
  generated random A/C/G/T genome truths; the existing generic-random
  400-case cohort is historical and ineligible for qualification.
- **[Intent 009: assembler-neutral evaluation](docs/intents/009-neutral-metrics-and-pairwise-dominance.md).**
  Assembler Bench is a general, tool-neutral evaluation framework,
  independent of Ivanka's objectives. A cohort may include any assembler
  set; all plots, metrics and comparisons support any tested pair equally.
  Site builders/publishers must derive rosters from cohort data rather
  than the seven original MiCall implementations. Detailed requirements
  are separated into independent Intents 012–015.
- **[Intent 010: upstream MiCall is read-only](docs/intents/010-upstream-micall-read-only.md).**
  **NEVER push anything to or create a PR for `github.com/cfe-lab/MiCall`**,
  by Git, GitHub API, tooling, CI, or delegated agents. Read/fetch is fine.
  Double-check both Git remote push destination and PR base before writes.
- **[Intent 011: MiCall fork is canonical](docs/intents/011-ottojung-micall-fork-provenance.md).**
  Existing seven assembler integrations originate from pinned commits
  of `github.com/ottojung/MiCall`; **their common MiCall base and pinned
  containers are immutable**. No MiCall source fix or rebuild is permitted
  to repair an assembler failure. Reproducibility links must use the
  fork with its full immutable commit SHA.
- **[Intent 016: dedicated MiCall fork branch and container per assembler](docs/intents/016-dedicated-assembler-branches-and-containers.md).**
  Every contender has its own `ottojung/MiCall` branch
  `bench/assembler-<name>`, source-committed tool profile, dedicated
  tool-only container, immutable distinct image ID and full fork-commit
  provenance, sharing only the pinned downstream MiCall base. A combined
  all-contenders image is forbidden even with separate run containers.
- **[Intent 017: reference-based MiCall remap comparator](docs/intents/017-reference-based-remap-comparator.md).**
  Add ordinary reference-based MiCall remap to both benchmark cohorts as
  a diagnostic peer. Reuse the exact frozen clinical workflow and reference
  assets, with distinct method/run identity; no truth access and no fake
  contigs. Remap is excluded from all private qualification gates and
  required denominators. Public Assembler Bench labels the method accurately
  and compares applicable measured metrics without acceptance terminology.
- **[Intent 018: no free-space admission](docs/intents/018-no-free-space-admission.md).**
  Never query available space in benchmark execution or admission paths,
  including builds, retries and watchdogs. No minimum or reservation.
  Independent scratch cleanup and actual I/O error handling remain.
- **[Intent 019: exactly two fast CI jobs](docs/intents/019-two-fast-ci-jobs.md).**
  Only Rust and Python jobs; each strictly under 60 seconds on hosted CI,
  including setup, lint and all tests. No shards or separate/aggregate jobs.
- **[Intent 020: minimal canonical test suites](docs/intents/020-minimal-canonical-test-suites.md).**
  All tests in canonical repository suites. Keep only necessary, fast
  tests; no out-of-suite test invocations or disguised slow suites.
- **[Intent 012: comprehensive diagnostics](docs/intents/012-assembler-diagnostic-metrics.md).**
  All assemblers must have comparable final MiCall quality, mapping,
  coverage/depth, contig structure, runtime/resource and failure metrics,
  with exact units, provenance, denominators and missing-data semantics.
- **[Intent 013: CIGAR soft clipping](docs/intents/013-alignment-soft-clipping.md).**
  Per MiCall mapping stage, count clipped primary reads, events and
  bases plus left/right counts and normalized densities. Keep
  `nuc.csv` clip aggregates separate from actual CIGAR clips.
- **[Intent 014: exact read coverage](docs/intents/014-exact-read-coverage.md).**
  Reproduce both MiCall `exact_coverage` and
  `exact_coverage_overlapped` per-base perfect-read-match tracks,
  default 70-base excluded ends, on a consistently selected final MAX
  consensus, for every assembler. Publish distributions and zero breadth.
- **[Intent 015: all-pairs Ψ dominance](docs/intents/015-pairwise-psi-dominance.md).**
  Display a directed all-assembler Ψ dominance matrix for alignment,
  runtime and joint evidence, proven for all r≥0 or transparently
  marked disproven, incomplete or unresolved. Never presume
  transitivity or an Ivanka-first baseline.


**Current status:** the older Python-wrapped passing image is
historical and does not comply with Intents 001/002. The tagged
`v0.1.0-alpha.3` version implements direct Rust assembly and has
independently passed the original physical 198-sample gate under the
empty-environment, ordinary MiCall invocation (including read-derived seeds when present). The mandatory
expanded HXB2-derived seven-way benchmark and public `/bench/` site
remain incomplete. Preserve all historical evidence and do not claim
full qualification. **Intent 004 is end-to-end:** an isolated Ivanka
contig-to-truth score cannot establish success or failure.

## Shared benchmark host storage discipline

Keep scientific evidence, source, exact image provenance, and reproducible
results; avoid retaining regenerable build and transfer intermediates.

- Reuse existing verified binaries, environments, and source-pinned images
  when they match the required identity. Do not copy entire OCI stores or
  retain duplicate image transfer tarballs. A prospective binary-only image
  may share verified immutable base layers; do not edit or retag frozen images.
- For local development tests (not benchmark execution), prefer an explicit,
  agent-owned disposable Cargo target directory. Use Antonina's registered
  cache helper when available. Avoid debug symbols and incremental artifacts
  when the test does not need them. Never use a shared target directory for
  concurrent unrelated builds, or change production/benchmark build flags
  merely to save space.
- Founder clarification (December 5): no historical run is entitled to
  permanent storage by default. Record an explicit remaining purpose for
  retained runs; remove obsolete, proven-inactive run trees completely
  when no original input, live reference, or immutable evidence dependency
  remains. Scratch archives are exceptional, never automatic.
- Retain necessary binaries, receipts, logs and scientific outputs outside any
  disposable cache. Before retiring a cache or transfer artifact, prove it
  is regenerable, no live process uses it, and no unique evidence is lost;
  record exact paths, identity/provenance and measured reclaimed bytes.
- Before retiring whole checkouts or run trees, run the read-only
  `scripts/benchmark_dependency_audit.py` on installed/runtime service scripts,
  publication registries, and explicitly retained plans. Preserve referenced
  Git common directories/alternate object stores, pinned inventories and
  terminal evidence. A static no-reference finding is never deletion authority;
  independently prove absence of live processes and scientific dependencies.
  Keep runtime checkouts self-contained, separate from disposable development
  checkouts. Never remove a pinned private evidence root merely because public
  scores have already been published.
- Benchmark artifact retention is default deny across the entire terminal
  arm directory, using the only allowlist in `benchmarks/retention_policy.py`
  ([Intent 022](docs/intents/022-opt-in-benchmark-artifact-retention.md)).
  No generic extensions or directory retention, no automatic scratch
  archives. Historical cleanup uses `python3 -m benchmarks.clean_run RUN_PATH --apply`.
  Benchmark scratch retirement requires the existing worker and evidence
  guards. For every proven-dead terminal attempt (including pilots and
  retryable failures), preserve final scientific/native outputs, extracted
  diagnostics and receipts, then delete regenerable scratch rather than
  creating scratch archives. Preserve ambiguous or unresolved ownership;
  do not remove frozen
  artifacts, substitute receipts, rerun successful arms, or bypass the shared
  worker lock. Under [Intent 018](docs/intents/018-no-free-space-admission.md),
  no available-space check or threshold gates benchmark execution or builds,
  including the former workspace reserve; do not introduce a project-specific
  PX incremental storage ceiling. Independent scratch cleanup and explicit
  handling of real I/O errors remain.

## Comments and source readability

Write **useful, timeless comments**. Explain the reason behind a non-obvious
choice, an invariant, a proof obligation, an ownership boundary, a data contract,
or a subtle failure mode. Document public interfaces and algorithms whenever
their behavior or limitations cannot be understood from names and types alone.
Keep comments concise and accurate; update them whenever the code changes.

Comments describe **the code that exists now**. Never narrate superseded
implementations, removed features, old workarounds, dates, past incidents,
temporary migration steps, PRs, or the history of how the code evolved. Do not
comment out dead code. Avoid comments that merely restate a statement.
Use Git history and release documents for historical information, not source
comments. A reader should be able to understand the current code without
knowing its development history.

Every Rust source file must remain within **50 nonblank, noncomment lines**,
and every directory under the Rust source and lint trees must have **at most
10 direct entries**, counting files *and* subdirectories. Keep imports
confined to sibling modules. All Rust sources must pass **default rustfmt**
without custom formatting overrides: run `cargo fmt --all -- --check`.
Refactor code into well-named helpers or coherent modules rather than
compressing expressions or using comments to evade the limits.

**NON-NEGOTIABLE SCIENTIFIC BOUNDARY: IVANKA IS REFERENCE-BLIND.**
Never supply a known viral reference genome, alignment panel, HXB2, subtype
template, benchmark scoring reference, or reference-derived candidate-ranking
score to Ivanka **or any wrapper/contig selector acting on its output**.
Never choose an assembled contig because it better matches the benchmark panel,
even if doing so would improve PSI. Ivanka uses original paired sequencing reads, and optionally externally
supplied contig seeds derived independently from those same reads. MiCall may use reference
sequences downstream; the independent evaluator may use them solely for
measuring, **never to steer the candidate**. The optional `--seeds`
FASTA input is allowed for read-derived sample contigs (including suitable
G2P-derived contigs), never for reference-derived or reference-selected
sequences. Callers and benchmark agents must verify seed provenance. Reference-guided 21-mer matching, reference-coordinate diagonal
ranking, and other reference-conditioned output selection are forbidden,
regardless of apparent benchmark gains.

**Enforce** this with `python benchmarks/reference_isolation.py` and its
CI regression tests. This is a validity prerequisite for the existing
benchmark, not another biological performance metric.

The HXB2/subtype reference inputs explicitly required by Intent 008 belong
**exclusively to the benchmark's synthetic-truth generator and independent
post-assembly evaluator**. This permission does **not** relax the absolute
ban on HXB2, subtype templates, benchmark truth, ancestry coordinates,
or reference-conditioned output selection entering any assembler. Keep
truth out of every candidate container/mount/CLI/environment. Clustered
**read errors** may be studied, but **truth mutations** must be uniformly
sampled at ≤5%, not intentionally clustered.

**Benchmark-integrity contract.** The current canonical cohort is 198 physical + 464 synthetic (662 total), and the per-arm current resource policy is 2,400 seconds / 4,000,000,000 bytes sampled RSS; the historical 400-case and 3,000-second/5-GiB policies are superseded, not retroactive. Sampled RSS does not prove kernel-enforced memory isolation. See [ordered work](docs/bench/ordered-work-20261121.md). Current numerical objectives are defined in the qualification catalogue;
historical proofs retain their exact revision and are not current release certificates. Preserve every observation and
do not silently change acceptance criteria or introduce extra requirements.
**Storage discipline:** reuse existing immutable image layers instead of
creating duplicate full OCI stores and transfer archives. For prospective
namespaces, see [read-only image reuse](docs/bench/readonly-image-reuse.md);
a preflight is not permission to launch a container. Retire disposable
transfer archives after verified import and preserve source-image identities.
Never retire an archived store while a consumer references it.

Before retiring disposable work directories, preserve necessary pinned
metadata and evidence in their durable stores. The
[private metadata preservation utility](docs/bench/image-version-publication.md)
can deduplicate still-present small JSON planning metadata by its exact
digest. Its copies are preservation-only: they do not replace the original
source path, establish replayability, or authorize deletion of other
referenced artifacts. Do not treat a published numeric record as a backup
of its source files. Keep private source and metadata archives protected.



**Historical evidence replay:** never mount, bind-mount, remount or unmount
paths under plain `podman unshare`. It joins a persistent shared mount
namespace; even read-only backup mounts can obstruct all benchmark
containers. For historical path-view reconstruction, invoke
`scripts/with_private_replay_namespace.sh COMMAND [ARG ...]` instead.
It creates a fresh private mount namespace and verifies the initial workspace
identity before executing the replay. Use read-only backup sources, keep
results in an explicitly owned evidence directory, and verify the live store
from the ordinary host afterwards. This is a replay helper, not permission
to launch an assembler or alter the live namespace. See
[historical replay isolation](docs/bench/historical-replay-isolation.md).

On an Antonina-managed host with the managed build-cache CLI installed, use
an explicitly registered per-agent compiler cache for new Rust builds:

```sh
export CARGO_TARGET_DIR="$(antonina agent cache --id "$ANTONINA_AGENT_ID" --init)"
export CARGO_INCREMENTAL=0
export CARGO_PROFILE_DEV_DEBUG=0
```

Use this only for regenerable compiler intermediates. Copy necessary exact
binaries and their hashes, test receipts, logs and scientific results to a
separate evidence directory before the agent becomes terminal. Do not put
source, immutable OCI data, or unique artifacts under the managed target.
Do not claim or move another agent's existing target directory; only reuse
an existing unregistered target if its owner and lifetime are established,
and leave it to the owner or the audited terminal-cache retirement process.
If the registration command is unavailable, use a small explicitly owned
temporary target, preserve evidence, and retire it on completion. Never
introduce host-wide launch caps or a PX-specific incremental storage limit.


Keep inputs, image lineage, measurements and scoring authentic. For synthetic inputs with multiple qualifying truths, the mandatory seven-way
alignment gate uses **exclusive raw assembler FASTA-to-truth scores**.
Physical and single-truth synthetic inputs use final MiCall output.
Reference-independent quality metrics are defined in the private qualification catalogue; the public benchmark remains neutral. The canonical
source-pinned Assembler Bench must also publish privacy-safe, useful
side-by-side result reports on Ivanka GitHub Pages under `/bench/`.
Only the newly required HXB2-derived synthetic-truth cohort can satisfy
the expanded numerical gate; never grandfather results from generic
random-genome tests.

- **The biological goal belongs to MiCall as a whole:** with Ivanka
  integrated, the pipeline must recover the **most abundant identifiable
  haplotype** (or honestly report a predominant consensus with uncertain
  phase). **Ivanka has no independent qualitative completeness gate**. Its FASTA
  can be empty or contain fragments; however, the multi-truth numerical
  metric rewards distinct raw reconstructions of qualifying strains.
- Never emit a directly contradicted recombinant as a known haplotype.
  Unknown pair phase does not establish a physical viral genome.
- Original read-pair attribution and MiCall's downstream minority-allele
  reporting still matter. Do not confuse optional minority *contigs*
  with optional preservation of original *molecular evidence*.
- A lower contig burden can be beneficial if the **MiCall final dominant
  result**, source-phase evidence, and required downstream outputs remain
  defensible. Optimize the specified hybrid benchmark, not unrelated
  standalone contig length or apparently complete haplotype assembly.
- Follow [docs/testing-improvement-procedure.md](docs/testing-improvement-procedure.md)
  for historical procedures; the qualification catalogue governs the new numerical predicates.
- Never modify frozen originals or import controls from a different
  MiCall image. Report failures and negative findings explicitly.
