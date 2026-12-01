# Intent 021: Alignment and peak RAM qualification

**Binding founder decision, 2026-11-30; RAM completeness clarified 2026-12-01 UTC. Supersedes the comparative runtime,
IVA-only milestone, and completeness-as-a-P0/P1/P2-blocker requirements in
005, 006 and older workplans.** MiCall and historical results remain frozen.

For P0 (198 physical samples) and P1 (464 synthetic samples), independently,
compare Ivanka with each of IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet.
Use the final MiCall alignment score Q and comparable whole-container
peak RAM R in bytes (lower is better).

**Founder metric correction, 2026-12-01:** Q is computed from the final
coverage-unfiltered MAX consensus (`conseq_all.csv`), not the clinical
100-fold-filtered `conseq.csv`. Keep the scoring/reference/truth math
unchanged. MiCall already emits coverage-unfiltered consensus with minimum
coverage 1; do not change MiCall, or substitute native/unstitched outputs.
The previous covered score is an optional diagnostic, alongside distinct
low-coverage diagnostics, not an acceptance gate. No numeric gate may mix
old and new score origins. Preserve all previous immutable receipts and
derive versioned, digest-bound offline rescores when available. Missing
verified uncovered output is unavailable, not a zero score or assembler
failure. Verified empty uncovered output may score zero under the same
scoring rules. The later founder override below reopens P0 for work ordering;
the per-case, individual-truth, dominance, RAM and reference-blindness
requirements remain unchanged. See Antonina issue `Sjzr8cwpuaMbbqRWwivgwN-safer` for
implementation and migration status. For every rival, using all valid paired alignment observations and RAM observations only from
samples with comparable RAM measurements for all seven roster members, require strict signed-power dominance
for every real r >= 0: Psi(Q_I - Q_A, r) > 0 and Psi(R_A - R_I, r) > 0.
An axis with no paired evidence is unresolved, not a victory and not a
P0/P1/P2 blocker. A nonempty measured axis must still prove strict dominance.

For each sample, use available successful original rivals with valid evidence
for alignment. Evaluate RAM only if Ivanka and all six qualifying rivals have
comparable RAM measurements for that sample (including RAM dominance inputs):

- Q_I >= 0.9 max(Q_A) AND Q_I >= min(Q_A).
- R_I <= min(R_A)/0.7 AND R_I <= max(R_A).

The RAM efficiency floor (relaxed to 70% by the founder on 2026-11-30)
is expressed as efficiency (1/R), not as a percentage of the largest
memory consumption. Equivalently, require 7 R_I <= 10 min(R_A).
The alignment floor remains 90%. The worst bounds are inclusive and independent of the
best-relative bounds. Preserve the individual >=15% synthetic-truth 90% floor.
Do not pool physical and synthetic cohorts or choose only favorable pairs.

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
current target, because the new uncovered metric may invalidate the earlier
scheduling pass. Diagnose physical failures and the fragility of the metric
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
