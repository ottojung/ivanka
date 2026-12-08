# Ivanka contributor and agent orientation

## Qualification algebra and work planning (December 8, 2026)

Read [qualification algebra](docs/qualifications.md),
[benchmark specification](docs/benchmark-specification.md), and the current
[work plan](docs/bench/ordered-work-20261121.md). The algebra defines
objectives; the work plan defines their priority. These supersede conflicting
older objective/scheduling prose below after adoption. Preserve all
historical gate evidence and the immediate requested coherent P0/P1 numerical
milestone and tag under Intent 021. New-spec evaluator implementation and
certificates are separate migration work; no new pass may be claimed before
independent evaluation. Retired instructions (not wall-clock runtime) are
the new computational-work objective. Missing evidence recovery is deferred
to the new evidence-completion phase; historical P3 references mean that
phase, not the new instruction priority. MiCall freeze, reference blindness,
source integrity and neutral publication remain binding.


## Non-negotiable: MiCall is frozen

**Do not fix or modify MiCall, no matter which defect, performance issue,
crash or timeout is discovered.** The common MiCall clinical base and all
seven source-pinned images must remain unchanged. MiCall bugs are
diagnostic/reporting opportunities only, not implementation work.
Historical fork-only patch permissions do not override this prohibition.
Change only Ivanka Rust or external benchmark tools without affecting
MiCall's execution. Never propose, merge or deploy a MiCall patch as a
benchmark fix. See [binding frozen-base policy](docs/bench/frozen-micall-base.md).


**Start with [README: Pipeline objective](README.md#pipeline-objective-enable-dominant-recovery-in-micall)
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


## Current work order (binding, December 1, 2026 UTC)

Before accepting an assignment or launching a run, fetch the current default
branch and read its latest AGENTS.md and Intent 021. Do not use a stale
worktree or historical board comment as policy authority.

**Historical founder override, December 3, 2026: parallel development.** P0 was
reopened and remained the first qualification gate until the December 4 numerical pass below. P0/P1/P2/P3 acceptance
order is unchanged, but independent work must proceed concurrently:
prioritize high-impact unmeasured physical cases for strict all-r Psi,
advance synthetic cohort calibration and witness acquisition, maintain PX
throughput, and fix concrete infrastructure problems. Do not simply wait
for P0 runs or investigate isolated physical alignment losses as defects.
Individual negative physical differences are normal; aggregate strict
Psi dominance against each qualifying competitor is the objective.
Allow running arms to finish naturally. Share available resources with
synthetic calibration while preserving ordinary PX execution; no new
qualification or speculative P1 assembler optimization is implied.
The latest founder correction uses weighted covered alignment for P0;
uncovered alignment remains a separate diagnostic. Use verified retained
scores; no mixed origins or fabricated values.
Incomplete RAM rows remain P3 work, not a P0 numerical failure.
A scheduling decision is not a fabricated formal release proof.

Founder decision, December 1: **defer SAVAGE-specific engineering until P3.**
Keep the currently verified adaptive SAVAGE image in ordinary PX scheduling;
preserve successful and failed observations, including timeouts and resource
limits. No dedicated optimization, repair builds/pilots, special scheduling
tie-break, or SAVAGE-specific staffing before P3. Generic recovery required
for honest ordinary benchmarking remains allowed. Do not interrupt existing
arms. This supersedes older SAVAGE-specific urgency, not the PX roster or
scientific evidence rules.

## Founder metric correction — December 3, 2026 UTC

Publish **covered** and **uncovered** final MiCall alignment separately.
For P0, weighted covered alignment (1-UM)*C/M is the active alignment
qualification metric; the founder confirmed no per-sample alignment floor. UM is the shared minimum estimated unmapped-to-covered fraction
among the six original rivals, never Ivanka, remap or PX. Use actual
weighted differences for strict all-r dominance, without a new per-case
floor. M=max(100,best observed covered C in the comparison roster).
Zero UM is valid; missing UM remains unavailable. See Intent 021 and
Antonina issue `pJp3feSMFUO2LCsvzbct45-rigid`.
For P1, use unweighted hybrid alignment and strict all-r Psi against each original
rival. No UM/M weighting. Require Ivanka >=90% of the best observed qualifying rival on each sample (combined hybrid score); no worst-rival or individual-truth floor. Every synthetic
case requires ONE of the original seven or ten PX assemblers (17 total,
excluding remap) to witness >=90% reconstructed length and >=50% nucleotide
similarity for every generating truth separately, including both in mixtures.
The same witness assembler must satisfy both thresholds for all truths.
This replaces the >=9000 admission rule. See Intent 021 and
docs/bench/p1-unweighted-admission-20261203.md. Preserve parent data and
results; new calibration candidates require new guarded execution evidence.
MiCall, provenance, abundance and reference blindness stay frozen.
Founder correction, December 5: for synthetic inputs with multiple truths at
nominal abundance >=15%, use exclusive raw assembler alignment, not final
MiCall consensus. Founder override: historical unstitched CSV is an accepted fallback when native FASTA is absent. Both coverage axes use the
same raw value. Physical and single-truth synthetic inputs retain final
MiCall scores. Missing both usable FASTA and unstitched CSV is unavailable, never zero or a final-score
fallback. Do not launch benchmark reruns to recover deleted historical FASTAs
without separate authorization. Admission and RAM remain unchanged. See
[raw scoring](docs/bench/raw-multitruth-alignment-20261205.md).
Founder correction, December 4 (Pacific time): the per-sample worst-RAM
bound allows up to 105% of the worst rival; the 70% inverse-RAM efficiency
floor and strict all-r RAM dominance remain unchanged.
Track implementation and calibration in Antonina issue
`uXqQqZcuAoj6zJhrFuRPO8-resident`. P0 remains the first qualification gate; develop calibration concurrently.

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
Comparable seven-way RAM remains deferred to P3; this is not full
qualification. See [the pinned numerical P0 readback](docs/bench/p0-numerical-pass-20261204.md).
Following the existing founder order, advance P1 while preserving this
P0 evidence and continuing ordinary PX work. The earlier P0-reopen
instructions explain the historical priority, not a requirement to
repeat an already demonstrated numerical pass.

**Founder priority, December 4:** ensure unattended PX and automatic
new-measurement collection/publication liveness. Track real terminal receipt
and independently verified signed-snapshot progress, not merely process
uptime. Repair concrete stalls and maintain automatic recovery; never weaken
the guard, invent unavailable measurements, or interrupt active benchmark
arms to force a progress signal. Keep the scientific P1 work active in
parallel. See Antonina issue `6OOON8wW7uVmwUblvp5G9t-moderate`.

## Main is the current best established assembler

Founder decision, 2026-12-01 UTC: keep the best established Ivanka
implementation on the default branch, not stranded on experimental branches,
draft PRs or release-only tags. Promote demonstrated improvements promptly;
do not wait for unrelated milestones or completion of P1/P2/P3. Main is the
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
provenance and old tags. Do not recover missing P3 RAM solely to promote a development improvement.
Preserve the demonstrated December 4 P0 numerical pass. Revert a demonstrated
regression or replace the champion with a better evidenced source promptly.

Alpha.7 (exact source 7dbdbaefb1155f634a760034287cc9d480099bf9)
is the initial established champion: physical-198 milestone, no claim of
P1 or full production qualification. Historical P1 experiments are retained; synthetic cohort preparation and actual admission-witness runs proceed alongside P0.
Alpha.8 is the signed December 4 numerical P0 source checkpoint
(`dab46923ab98aa92f664d9d79a45008d959af43e`), with the same assembler
source as the exact measured PR807 candidate. Advance P1 while preserving
the P0 checkpoint; the tag is not a production release.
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

## Durable priority and scheduling board

The founder-approved P1 scientific fast-loop and benchmark-worker priority
policy is recorded on the durable Antonina board issue
`13mh3jxJbwPnB2hIZ9JdZx-blush`. Operational details are in
[docs/bench/p1-fast-loop-priority-20261128.md](docs/bench/p1-fast-loop-priority-20261128.md).
This is scheduling/process guidance only: it does not change the intents or
any frozen qualification or resource acceptance condition, except that Intent 018 supersedes free-space admission and Intent 021 supersedes comparative runtime and phase completeness requirements.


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
- **[Intent 021: alignment and RAM qualification](docs/intents/021-alignment-ram-qualification.md).**
  Supersedes earlier comparative runtime and IVA-only P0 requirements in
  005/006. P0 uses weighted covered alignment; P1 uses unweighted hybrid alignment.
  P1 additionally requires the 90%-of-best-rival combined hybrid score floor. Both require strict alignment and RAM Ψ(r)>0 for every finite real r>=1 against each original
  rival, and 70% inverse-RAM efficiency and 105%-of-worst-RAM bounds on
  complete RAM rows. Synthetic admission requires a single witness among 17 assemblers
  with >=90% reconstructed length and >=50% similarity for every truth.
  Founder 2026-12-08: Ψ(0) is descriptive, not a gate; demonstrate P0 and P1
  on one exact coherent integrated candidate and tag the verified numerical
  milestone, without claiming full release completeness.
  RAM and missingness
  remain as specified in Intent 021. Qualification order is P0, P1, P2, P3; independent development runs concurrently.
  Do not make
  recovery of missing evidence a P0–P2 priority or blocker; resolve in P3.
  Keep existing timing instrumentation, collection and publication unchanged;
  timing is diagnostic only, never a qualification or optimization objective.
  Preserve safety timeouts. Never change MiCall. Investigate asymptotic bounds later.
  Collect the new [prospective kernel resource metrics](docs/bench/kernel-accounting.md)
  for every newly executed sample and every assembler. Never rerun an already
  analyzed sample solely to fill these metrics; absent historical fields stay
  absent. The new metrics are additional diagnostics, not new acceptance inputs.
  Use the shared collector before workload execution in every new benchmark
  launcher, including source-pinned ports; do not modify frozen MiCall.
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

**Benchmark-integrity contract.** The current canonical cohort is 198 physical + 464 synthetic (662 total), and the per-arm current resource policy is 2,400 seconds / 4,000,000,000 bytes sampled RSS; the historical 400-case and 3,000-second/5-GiB policies are superseded, not retroactive. Sampled RSS does not prove kernel-enforced memory isolation. See [ordered work](docs/bench/ordered-work-20261121.md). Current qualification is governed by Intent 021 (weighted covered alignment and complete-row RAM); historical IVA/runtime and alignment-floor
proofs are not current release certificates. Preserve every observation and
do not silently change acceptance criteria or introduce extra requirements.
**Storage discipline:** reuse existing immutable image layers instead of
creating duplicate full OCI stores and transfer archives. For prospective
namespaces, see [read-only image reuse](docs/bench/readonly-image-reuse.md);
a preflight is not permission to launch a container. Retire disposable
transfer archives after verified import and preserve source-image identities.
Never retire an archived store while a consumer references it.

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
Other standalone scores are diagnostic only. The canonical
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
  for historical procedures; Intent 021 governs the current numerical gates.
- Never modify frozen originals or import controls from a different
  MiCall image. Report failures and negative findings explicitly.
