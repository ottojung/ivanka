# Intent 021: Alignment and peak RAM qualification

**Binding founder decision, 2026-11-30; RAM completeness clarified 2026-12-01 UTC. Supersedes the comparative runtime,
IVA-only milestone, and completeness-as-a-P0/P1/P2-blocker requirements in
005, 006 and older workplans.** MiCall and historical results remain frozen.

For P0 (198 physical samples) and P1 (464 synthetic samples), independently,
compare Ivanka with each of IVA, ABySS, Haploflow, MEGAHIT, SPAdes and Velvet.
Use the final MiCall alignment score Q and comparable whole-container
peak RAM R in bytes (lower is better).

**Latest founder correction, 2026-12-01 23:25 UTC:** preserve both final
covered (`conseq.csv`) and uncovered (`conseq_all.csv`) alignment scores.
Use useful reconstruction regret from **covered** scores for qualification.
**Founder correction, 2026-12-02 UTC:** for each sample define
U(Q)=(Q/10000)^5 and D_A=max_{B != A} U(Q_B)-U(Q_A), where B ranges
over observed successful arms of the fixed seven-assembler roster excluding
A itself. Negative regret rewards strictly better reconstruction than every
other observed assembler. Zero is a tie for best; positive is a deficit.
Missing evidence is unavailable, not zero; fewer than two observed covered
scores means regret is undefined for every arm. The physical
scale is a fixed reference-panel point scale, not known-truth identity.
The initial implementation sets the per-case regret cap to 0.10; this is an
implementation parameter for founder review, not a separately specified
founder threshold. Old relative/worst alignment and individual truth floors
are replaced by this regret cap; preserve per-truth provenance and scoring
arithmetic. For each rival compare actual signed differences D_A-D_I
with strict all-r signed-power dominance (lower regret is better). The
leave-one-out ceilings are different for each tool, so do not substitute
U(Q_I)-U(Q_A). Optimize the signed regret itself without clipping at zero.
The public benchmark computes the same formula on its own observed roster.
The RAM rules are unchanged: R_I <= min(R_A)/0.7 AND R_I <= max(R_A),
and strict Psi(R_A-R_I,r)>0 for all real r>=0, on complete comparable
seven-tool RAM rows only. No paired evidence is unresolved, not a victory.
Do not pool physical and synthetic cohorts.

Each synthetic sample must have a real, source-attested integrated covered
alignment score >=9000 from at least one roster member, including Ivanka.
This is normalized balanced alignment, not literal base identity.
The original cohort and all measurements remain immutable. New calibration
candidates preserve their parent and recipe digests; coverage estimates alone
do not qualify them. Until witnessed, candidates are not replacement rows.
Track redesign and website implementation under Antonina issue
`uXqQqZcuAoj6zJhrFuRPO8-resident`.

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
current target, pending a demonstrated physical pass under the latest covered-regret metric. Diagnose physical failures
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
