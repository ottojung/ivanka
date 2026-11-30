# Intent 021: Alignment and peak RAM qualification

**Binding founder decision, 2026-11-30. Supersedes the comparative runtime,
IVA-only milestone, and completeness-as-a-P0/P1/P2-blocker requirements in
005, 006 and older workplans.** MiCall and historical results remain frozen.

For P0 (198 physical samples) and P1 (464 synthetic samples), independently,
compare Ivanka with each of IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet.
Use the unchanged final MiCall alignment score Q and comparable whole-container
peak RAM R in bytes (lower is better). For every rival, using all valid paired
observations for each metric separately, require strict signed-power dominance
for every real r >= 0: Psi(Q_I - Q_A, r) > 0 and Psi(R_A - R_I, r) > 0.
No paired evidence is unresolved, not a victory.

For each sample, over available successful original rivals with valid evidence:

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
A successful Ivanka arm needs valid alignment and comparable RAM evidence.
Numerical pass and completeness are separate; full release qualification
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
