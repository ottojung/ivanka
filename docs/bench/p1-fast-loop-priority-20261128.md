# P1 fast loop and benchmark-worker priority (operational)

> Current ordering and qualification objectives are defined by the [work plan](ordered-work-20261121.md) and [qualification algebra](../qualifications.md). This note retains the fast-loop process, ownership and no-idle worker policy; historical gate and priority descriptions are superseded where inconsistent. Preserve the immediate coherent P0/P1 tag milestone.


> **Binding current work order (December 3, 2026 UTC):** P0 is reopened; P1 after demonstrated P0 numerical pass, then P2 and P3; PX continuously parallel. P1 uses unweighted covered alignment and strict all-r Psi; synthetic admission requires a single 17-tool witness of >=90% length and >=50% similarity for each truth. See [implementation plan](p1-unweighted-admission-20261203.md). [Intent 021](../intents/021-alignment-ram-qualification.md) requires complete seven-assembler RAM rows for both RAM floors and RAM Ψ. Incomplete RAM is P3 work, never a numerical failure. Do not launch P1 optimization until P0 passes or optimize incomplete RAM rows such as R098. All conflicting dated instructions below are historical; the MiCall freeze and scientific evidence requirements remain binding.

> **Current policy:** [Intent 021](../intents/021-alignment-ram-qualification.md) supersedes older runtime gates, IVA-only P0 and failure/completeness blockers for P0–P2 below. Historical evidence is unchanged; use alignment and peak RAM, and defer competitor failures to P3.

Status: founder-approved 2026-11-28 UTC. The durable authority is Antonina
board issue `13mh3jxJbwPnB2hIZ9JdZx-blush` (chatgpt-operator,
2026-11-28T04:31:50Z). This note records scheduling and experiment-process
decisions only. It adds **no** formal gate, changes none of the eighteen
binding intents, and does not alter any scientific or resource acceptance
condition: reference blindness, 15% abundance, the 90% floor, strict all-r
dominance, 40 min/4 GB, the frozen MiCall base and seven original
images/results, or exclusive-worker ownership.
[Intent 018](../intents/018-no-free-space-admission.md) (binding, November
29) supersedes earlier free-space admission rules: no available-space check
or threshold may gate execution, builds or retries; independent cleanup and
explicit real-I/O-error handling remain.

## Worker priority

- P1 has first claim on the shared benchmark worker. PX and remap may backfill
  only when no eligible P1 experiment is queued.
- Finish the current arm naturally; never kill it to preempt. The coordinator
  grants P1 a contiguous session, not a new grant per case. The existing shared
  lease/guard remains; under Intent 018 there is no free-space reserve gate.
  When a P1 job is immediately ready,
  drain PX at the next case boundary. No idle holding when no eligible P1 job
  exists.
- **Founder 07:59 UTC reconfirmation, clarified on the board at 08:08 UTC:**
  "P1 first" is a claim on the worker, not a reservation created by source,
  CI or review readiness alone. PX must keep backfilling continuously whenever
  P1 has no READY execution request with an active owner. Pre-stage the exact
  command, owner and rollback before arming the owner-bound STOP; keep the STOP
  lifetime minimal and restore PX immediately on release or verified failure.
  Never blindly retire an orphan STOP or interrupt an active arm. This adds no
  new gate, no new coordinator and no reservation semantics.

## Two lanes

- **DEVELOPMENT (nonqualifying):** rapid native synthetic experiments and small
  integrated comparisons with the frozen MiCall images. Uses the existing
  native runner and OS resource limits; no OCI image build is required. Native
  scores are diagnostic only and are never reported as final MiCall scores. No
  truth/reference inputs to assembly. Preserve immutable attempt inputs,
  binary hash, argv, outcome, timing, output hash and distinct posthoc scoring;
  no elaborate new attestations. The existing 40 min/4 GB cap, one benchmark
  worker and no concurrent timing arms still apply, and no available-space
  gate applies under Intent 018; stricter existing native caps are fine.
  No global guard bypass, no frozen edits.
- **FORMAL qualification:** full 464 synthetic + 198 physical cases with exact
  provenance, frozen comparator evidence, and all existing floors plus all-r
  score/runtime gates. Formal physical regression and all-r qualification stay
  mandatory.

## Ownership

One coordinator, one persistent science owner who owns the candidate queue and
results through execution (not merely PR preparation), and one owner per
algorithm change. Stop duplicate audits/report-only agents and unnecessary new
policy layers. Use existing focused tests before a development experiment; use
CI and independent source review for formal integration. Report concrete
results, not PR count.

## Experiment discipline

- Use a short, predetermined, stratified native panel of roughly 2-3 cases
  each of PCR jackpot, equal strains, coverage hole, complex mixture,
  minority, clonal and discordant controls, including historical problem and
  held-out control cases. Use existing tools/data, with no new framework.
- Compare each proposed algorithm change **separately** against
  `950fe331`/current best, with alternating arm order; combine only measured
  winners. Reserve a holdout panel and evaluate it after decisions, never
  optimizing toward truth or known test sequences.
- Report combined and individual abundant-truth violations (explicitly labeled
  native proxies), regressions, runtime, failures and the number of real
  experiments.

## Integrated path

Run the small integrated frozen-MiCall panel as soon as an existing safe
build/deployment permits; do not let formal image admission block native
science. Whenever a promising candidate passes that panel, continue a full
464-case prospective run, targeting at least once every 24 h when feasible;
keep the current full run resumable and do not rerun an unchanged candidate.
A matched runtime diagnostic may guide work but is not acceptance evidence;
do not build further proof machinery unless it blocks a concrete needed run.
