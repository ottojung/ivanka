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

From the repository root, using the current candidate's prevalidated panel:

```sh
python -m benchmarks.qualification_cli panel.json --work
```

The query returns every node, its local check, transitive ancestors,
blocking dependencies and the ready frontier. Agents should investigate
every ready node (distributing independent work among owners). A node is
done exactly when its current local check is true and every dependency is
currently done. There are no stored completed flags or once-passed nodes.
New measurements or source changes may reopen any qualification node
and invalidate the completion of its descendants. A blocked node's local
check is still evaluated, so useful preparation is visible.

The graph takes externally verified current facts for checks that need
admission witnesses, source tags, signed snapshots, or calibrated metrics.
Use the Python interface `GRAPH.query(Context(panel, facts))` or explicit
`--fact NAME` options; absence is false. These facts are inputs to the
query, not persisted achievements, and must be independently verified
against the exact current source/evidence or relevant immutable tag.
The CLI is not an authenticator. The signed-snapshot adapter remains
work in the graph, not a prerequisite to provisional analysis.

## Graph

```mermaid
flowchart TD
    P0 --> P2
    P1 --> P2
    Admission --> P2
    Manifest --> P2
    P0 --> Tag
    P1 --> Tag
    Admission --> Tag
    Manifest --> Tag
    P2 --> P3
    P2 --> P4
    DiagnosticValidation --> P4
    P3 --> P5
    P4 --> P5
    EvidenceAdapter --> P5
    ReliabilityAudit --> P5
    P4 --> QMETmax["QMET!"]
    P5 --> Release
    Tag --> Release
    PX
    Infrastructure
    Publication
    EvidenceCollection
    DevelopmentReview
```

| Node | Local completion check / task |
| --- | --- |
| P0 | Current candidate attempts, available physical alignment and RAM observations, legacy scoped numerical predicates |
| P1 | Current candidate attempts, available synthetic alignment and RAM observations, legacy scoped numerical predicates |
| Admission | Source-attested admission witnesses for all 464 synthetic samples |
| Manifest | Verify the full current cohort identities, not a caller-selected sample subset |
| Tag | Verify the requested coherent integrated P0/P1 numerical tag under the exact historical Intent 021 evaluator |
| P2 | QA0, QA+, QR0, QR+ |
| P3 | QT0, QT+ and candidate counter observations where complete rival rows exist |
| DiagnosticValidation | Calibrate and pin the six diagnostic variants |
| P4 | QMET+ and candidate diagnostic obligations |
| EvidenceAdapter | Verified signed-snapshot panel adapter and certificate verifier |
| ReliabilityAudit | Audit synthetic W>0.9, without silently altering admission |
| P5 | Numerical pass and complete evidence for all seven Boolean qualifications |
| QMET! | Continuous optimization on matched panels; never done |
| Release | Independently verify full current certificate and deployment readiness |
| PX | All ten additional assemblers and ordinary remap benchmark observations complete; otherwise continue |
| Infrastructure | Always false: inspect actual operational state and recover real stalls |
| Publication | Always false: verify signed publication and terminal receipt progress |
| EvidenceCollection | Always false: collect prospective metrics, backfill retained artifacts, audit missing evidence |
| DevelopmentReview | Always false: review measured candidates, promote improvements, maintain code/test quality |

Dependencies make milestones cumulative. For example P3 includes all of
P2, P0, P1, Admission and Manifest, plus its local QT predicates. P4 is a
parallel branch after P2; P5 joins both. PX and standing operational
duties have no prerequisite and cannot be blocked by scientific
qualification. A standing false check explicitly requests agent
inspection; it does not claim that the infrastructure is broken.

## Work obligations versus qualifications

No data means no numerical counterexample, so a Boolean Q may pass
vacuously. QT0 and QT+ can pass before instruction data exist and reopen
when newly measured evidence disproves them. Numerical uncertainty on
nonempty observations is still unresolved. Do not invent values.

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

Preserve the founder's requested coherent P0/P1 numerical tag as an
immediate task, without requiring stronger new-spec qualifications first
or mistaking the tag for full production qualification. P0 and P1 use
legacy scoped criteria for planning; the exact legacy evaluator and
authenticated tag evidence remain the acceptance authority for Tag.
The December 4 checkpoint stays valid for its exact measured source,
not for every future candidate.

Use rapid stratified native experiments and small integrated comparisons
with frozen MiCall, followed by formal coherent-source evaluation.
Native proxies are not formal evidence. Promote independently measured
improvements promptly; preserve earlier achieved quality checks on
comparable evidence. Individual physical losses are not automatically
defects. Measure actual experiments, not PR count.

Give ready owned P0/P1 executions first claim on the shared benchmark
worker while pursuing the initial tag, then coordinate ready scientific
work. PX/remap backfill whenever no ready higher-priority owned execution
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
