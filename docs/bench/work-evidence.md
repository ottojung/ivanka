# Live work-graph inputs

The private live query uses the existing benchmark-data publisher's pinned
signer, exact Git ref and snapshot digest checks. It reads the current
published canonical manifest and one explicitly selected integrated image,
never per-case maxima from different Ivanka versions or overlay builds.
Display preference is not a qualification choice. Without a shared
campaign, the default recommends a jointly evaluated coherent image by measured qualification progress,
preferring the verified incumbent on ties and otherwise using stable
older-source order. If no such image exists, it anchors to the verified
performance checkpoint or established physical evidence and marks the
target provisional. All unselected recommendations are provisional.
No samples are combined across candidate images.

The query reports every integrated candidate's scoped qualifications,
measurement coverage, additional first attempts, comparable failures and
all matched pairwise descriptions. Each scope reports `alignment_dominance`
(QA+ for that scope) with its status, empirical coverage and completeness.
The synthetic scope separately reports `alignment_floor` (QA0), including
the existing per-sample violations. The legacy `alignment_empirical_pass`
field describes dominance only, not the joint qualification.
If cohorts do not overlap, it proposes
a bounded development bridge of up to 36 new attempts. CandidateSelection
is a launch prerequisite for P0/P1; a provisional anchor retains its
local measured pass, but its unfinished campaign cannot launch. Candidate
execution gaps in P5 and EvidenceCollection are explicitly deferred.
See the [work plan](ordered-work-20261121.md) for the bridge protocol
and independent fresh-input generalization audit. A coordinator selects
one exact integrated image in the ordinary shared campaign.json file.
The --candidate-identity option only inspects an image and does not
select a campaign. The query does not allocate workers or change main,
the publisher, or the measured source.

```sh
PYTHONPATH=benchmarks python -m benchmarks.qualification_cli --work
```

An already fetched local snapshot repository can be supplied with
`--snapshot-repository`; its pinned commit must match the current remote
benchmark-data tip. The main and benchmark-data refs are re-read after
the query inputs have been collected. If they changed, retry. The default
remote read uses an isolated temporary bare repository and deletes it on
completion. It does not mutate any live benchmark checkout.

## Public projection

The adapter derives canonical manifest verification, conservative PX
terminal progress, synthetic reliability audit coverage and available
alignment, sampled RAM, reliability and stage-explicit diagnostic values
from the verified snapshot. It uses the covered alignment axis for
physical and single-truth synthetic rows, and the exact bound raw
registry for multi-truth synthetic rows. Missing raw values do not fall
back to final alignment. Replacement variants cannot silently alias the
original published sample IDs. The existing signed publisher's canonical
source/input binding is the trust boundary for public cases.

The adapter does not infer uncovered exact coverage from a generic
coverage metric, uncovered clipping from a mapping metric of unknown
stage, instruction comparability from an unbound public counter, or
exact byte counts from rounded MiB. Such values require private evidence.
It never asserts synthetic admission from the benchmark alignment score,
or interprets a mere failed outcome as irreducible.

The newest annotated semantic version tag is discovered numerically
(including alpha/beta/rc number). Verify its exact annotated tag and
pinned signer. For a signed tag that explicitly names the measured
assembler source and frozen-MiCall image, verify that exact image in
the signed version registry and compare the tagged and measured Git
trees for src, Cargo.toml, Cargo.lock, build.rs, source_lints and tests.
This reconciles documentation-inclusive checkpoints without rerunning
them or pretending the tag target was the measured executable.
Alpha.8 is a physical-only checkpoint: its missing synthetic evidence
stays missing. Compare only measured matched axes and retain current
candidate obligations; never require a historical full-cohort rerun
merely to reconstruct a tag identity. A tag without matching evidence
is explicit TagBaseline work. Do not silently fall back to an older
tag. An explicit tag argument is for inspection; a conflicting private
tag record is reported, not adopted. Existing tags are
immutable. The query never creates a tag. A live candidate is already
tagged only if both its measured source and integrated image agree with
the verified tag binding. The same source with a different or missing
image is a reconciliation task, not an automatic tag request.
When the current panel includes valid private original-rival metric
records, apply those same observations to the tag comparison panel.
Both panels retain their own exact candidate measurements; existing
signed rival observations must agree. This permits matched comparison
without transferring candidate evidence between images.

## Shared coordination and evidence

Follow [Intent 023](../intents/023-cooperative-benchmark-development.md).
Assume honest cooperating agents. The shared directory defaults to
/workspace/ivanka-work-evidence; override with IVANKA_WORK_EVIDENCE or
--evidence-root for experiments. Use ordinary files; no signatures,
keys, protected accounts, artifact envelope or receipt store.

- campaign.json selects one coherent source and image for all agents.
  Its fields are source (commit), identity (integrated image digest)
  and manifest (real and synthetic source manifest digests). Copy the
  current manifest from the query's provenance.candidate_selection.manifest
  and the agreed candidate's exact source and identity from its profile.
  Agree on the change through normal coordination; replace the JSON
  file atomically. No special authorization mechanism is required.
  The selection remains valid when benchmark-data advances on the same
  source/image and expected cohorts. Missing or incompatible campaign
  records leave the recommendation provisional, without launching its
  full campaign. Inspection flags do not change the shared record.
- current.json is a single ordinary JSON document with schema
  ivanka.work-evidence.v2, snapshot, source, identity, and records (list).
  Each record has a kind and an evidence string locating the actual
  measurement, receipt, or reproducible check. For metric, resolution and
  resolution_batch records, use the absolute path of the original report
  on the benchmark host. Do not store paths relative to a producer's
  checkout: another agent must be able to replay the same report from its
  own working directory. The live bundle reader and retained-refresh refuse
  relative replayable paths rather than guessing a base or omitting a record.
  Bind to the snapshot being evaluated to avoid accidentally mixing
  incompatible evidence.
- synthetic-cohort.json adopts the [Intent 024](../intents/024-reconstructable-synthetic-cohort.md)
  cohort. Fields: schema ivanka.synthetic-cohort.v1, rule (the intent's
  repository path), manifest (the signed synthetic source manifest digest)
  and selection plus selection_sha256: the absolute path and digest of one
  `p1_admission_inventory.select` result whose all_witnessed is true. A
  replaced parent's row then holds only published measurements of its
  replacement input (input variants of the parent alias) for every tool;
  an unmeasured arm stays absent and is never borrowed from the original
  input, so missing rivals follow the P3 missingness rules. The verified
  record is the synthetic_admitted proof. Without it the original cohort
  is used and admission stays open.

Example evidence record (illustrative only):

```json
{"kind":"fact","name":"synthetic_admitted","verified":true,"evidence":"path/to/admission-readback.json"}
```

| kind | Payload (in addition to evidence reference) |
| --- | --- |
| fact | name from FACTS, verified=true |
| resolution | sample, tool, metric (or execution), reason |
| resolution_batch | metric, reason, members: list of {sample, tool} missing-metric obligations |
| metric | sample, tool, metric, exact value; supplement missing value or confirm equal one |
| repeat_noise | axis (ram/instructions), sample, nonnegative measured span |
| tag_baseline | tag (exact annotated performance checkpoint) |

Resolution reasons are irreducible_assembler_failure for a genuine
failed execution, or historical_unrecoverable / not_applicable for an
unavailable metric. An unattempted execution cannot be resolved as a
failure. A failed candidate against a successful rival remains work. A frozen physical
pipeline can also finish with exit zero but no covered consensus. To
resolve such an original-rival execution, bind the terminal receipt to
its canonical inputs and image, and verify its zero covered MAX count,
empty covered table and exact output digest. The ambiguous alignment
error alone is insufficient. The uncovered output may still be present;
neither a numeric zero nor an uncovered score is substituted.
A physical original-rival execution whose original attempt and its
source-pinned retry both ended at the current contract caps (the
2400 s limit, the 4,000,000,000-byte memory guard, or a kernel
out-of-memory kill) is also a terminal failure under the contract; the
founder decision of 2026-11-21 forbids costly reruns of original
rivals. Bind both published checkpoint pins, their logs and, for the
memory guard, the exact guard-log event
(`work_retained_rival_refresh.resource_contract_failure_records`).

A batch records the exact missing metric obligations covered by one
actual investigation. For example, inventory retained pre-counter
receipts and record which sample/tool members lack instruction counts.
The reader checks compatible source/image/snapshot, metric domains,
duplicates and conflicts with measured observations. Preserve the
underlying evidence for reproducibility. These checks address accidental
scientific errors; they do not attempt to defend against malicious
agents. No need to copy or sign receipts merely to report a fact.

Live output groups pending obligations by action, metric and status,
with counts by assembler and examples. Use --details for the individual
rows. The EvidenceAdapter and Release facts are established by the checks
of [Intent 026](../intents/026-release-certificate.md). Manual panels and
facts remain useful for provisional calculations; live mode uses shared
records for consistency. The graph stores no completion state and does
not itself establish a release certificate.

The synthetic reliability audit reports each original alias, its family,
exact weight (a rational string when known), successful frozen rivals and
any missing rival weight values. Its strict W > 0.9 test preserves the
existing distinction between measured low reliability, unknown reliability
with successful rivals missing weight evidence, and no successful rival.
Family counts are descriptive, not new acceptance criteria. The graph still
requires all original weights measured for its automatic audit fact; it
does not adopt replacement cases, discard low weights, or replace unknown
weights with zero. The live audit additionally reports every original
rival attaining the published minimum, with its exact raw-unmapped and
additional low-depth loss fractions derived from the signed sufficient
statistics. Tied witnesses remain separate. Missing or inconsistent
component evidence is reported as unavailable without replacing the
published weight. These fractions explain the existing value; they do
not introduce a second threshold or change the arithmetic gate.

On the signed 2026-12-08 snapshot `c038b1d5ad169de4eb796106fcb38a86c390216b`,
375/464 original synthetic samples exceeded 0.9, 73 had W <= 0.9, and the
16 low-depth samples H289–H304 had no successful original rival. Every
successful-rival row had sufficient weight evidence. This original-input
audit is distinct from the separate admission and calibration selection.

### Reusing exact-coverage measurements without an assembly rerun

`benchmarks.work_exact_coverage` is a read-only recovery utility for the
six original frozen rivals. It validates the signed snapshot's archived
arm proof and existing exact-coverage profile, independently rebinds the
original read pair and covered/uncovered tables before and after inspection,
and compares the actual measured covered sequence with the first-longest
eligible uncovered whole-seed MAX sequence. Regional rows and unknown
seeds cannot change the uncovered target selection.

When the sequences are exactly identical, the existing full-span
zero-position count and length yield the exact uncovered breadth
`(length-zero_count)/length`. A different sequence, missing or inconsistent
source, or empty eligible output does not produce a metric. There is no
fallback to covered measurements for changed outputs. The output includes
both the original coverage table and uncovered source pins and a list of
ordinary proposed work-evidence records; it does not modify the shared
campaign, benchmark history or evidence bundle. The selected candidate is
a binding for the proposal only; no candidate metric is borrowed from a
different image.

A bounded actual-source pilot on signed snapshot c038b1d5 recovered
24 of 57 rival arms by exact sequence equality and refused the other 33
because their uncovered selected sequence differed. This is an artifact
reuse result, not a qualification pass or a new assembly attempt.

### Recalculate missing uncovered coverage from retained outputs

`benchmarks.work_uncovered_coverage_backfill` accepts the same archived
source arguments, signed snapshot and candidate identity as the reuse
audit. Set PX_EXACT_COVERAGE_MODULE to the frozen MiCall exact-coverage
source (its bytes must match SOURCE_SHA256). Use a fresh output
directory. The calculator runs serially on the original pair per case,
selecting exactly the longest eligible uncovered whole-seed MAX sequence
for each successful original rival. Equal sequences within one case
share a calculation; distinct sequences are separate contigs in the
same exact coverage call. Never share a result across input pairs.
The frozen algorithm counts every exact placement independently for
each contig. This groups only the offline diagnostic, not assembly or
mapping. Source bindings are checked before and after calculation.
`--compare-scalar --no-reuse --aliases ...` independently measures
each distinct sequence and checks both complete depth-track digests and
summaries against the grouped calculation. The first actual-source
control on snapshot 8db58d94 covered 41 successful rival arms across
eight physical and synthetic cases, with exact grouped/scalar agreement.

For unchanged sequences the existing profile can be reused. A different
uncovered sequence is recalculated rather than substituted. Retain the
full and interior track summaries, exact count ratios and depth-vector
digests for fresh calculations, and the original profile/coverage-table
binding for reused measurements. Missing or inconsistent source evidence
is explicit; a missing eligible sequence is not a zero-coverage contig.
The per-case journal records completed work even if a later calculation
fails. A complete report proposes ordinary metric records for the
inspected candidate's evidence bundle. It does not adopt the shared
campaign, change signed benchmark history, or assert qualification.

### Refresh retained rival coverage across published snapshots

The completed coverage report is source-bound and independent of the
inspected Ivanka candidate. To prepare a fresh ordinary work-evidence
bundle after benchmark-data advances:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_rival_coverage_bundle \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_CURRENT_BENCHMARK_DATA_COMMIT \
  --candidate-identity CURRENT_INSPECTED_IMAGE \
  --coverage-report /path/to/complete/backfill/report.json \
  --out /path/to/new/proposal
```

The utility compares the original rival's exact image/input/receipt and
uncovered-stage digest against the new signed snapshot. Reused profiles
must still match; fresh count ratios must agree with the full-span
track evidence. Changed or absent arms are explicitly refused, never
silently rebased. The candidate identity binds the output bundle only;
no Ivanka measurements are transferred. An optional --existing-bundle
preserves unrelated records only when already bound to the same current
snapshot/source/image; stale facts or resolutions require their own
reconciliation. Equal existing metric values are retained, conflicting
values or prior resolutions are refused. The generated current.json is
validated by the normal work-evidence reader. A coordinator adopts it
through ordinary atomic shared-file coordination; the utility never
edits the shared record.

The actual completed original-six report on 8db58d94 has 3,629
measurements (2,712 calculated, 917 reused). All 3,629 were independently
rebound to 58402e0e; the ordinary shared work query then reported 12,901
pending obligations instead of 16,530, with only the provisional
candidate's 198 exact-coverage values still missing. This does not
select a campaign, resolve other metrics, or claim release qualification.

### Refresh retained original-rival clipping evidence

The offline uncovered-reference clipping reports can be combined into a
new proposal without rerunning any assembler:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_rival_softclip_bundle \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_CURRENT_BENCHMARK_DATA_COMMIT \
  --candidate-identity CURRENT_INSPECTED_IMAGE \
  --aligner-sha EXACT_ALIGNER_SHA256 --aligner-version EXACT_VERSION \
  --existing-root /path/to/current/work-evidence \
  --report /path/to/report1.json /path/to/report2.json \
  --out /path/to/new/proposal
```

Only matching original-rival source and uncovered-stage identities with
positive mapped-primary denominators become metric records. The reader
checks exact rational clipping rates, original pair counts, explicit
missingness and (when supplied) histograms and shared calculations.
No Ivanka metric is copied across candidates. Existing evidence must
already match the snapshot and candidate, and unrelated resolutions
are unchanged. The output is a proposal for separate scientific review
and ordinary coordinator adoption, not a release qualification.

### Refresh an already-adopted retained-rival bundle

When benchmark-data advances, use the cited reports of the existing
retained-rival records rather than calculating them again or copying
the old snapshot label:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_retained_rival_refresh \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_CURRENT_BENCHMARK_DATA_COMMIT \
  --existing-root /path/to/current/work-evidence \
  --aligner-sha EXACT_ALIGNER_SHA256 --aligner-version EXACT_VERSION \
  --out /path/to/new/refresh
```

The command rechecks each adopted coverage or clipping observation
against the new original-rival source and the original cited report.
It also rechecks previously reviewed historical instruction-counter
noncapture batches against the exact terminal receipt and archive
identity. It retains the same records in their original order, never
adopts other measurements from those reports, and never changes a
candidate identity. Already-adopted fact records are carried only when
unchanged and still backed by their cited evidence, and repeat-noise spans
are re-derived from the signed snapshot's own repeat receipts on both
resource axes before they are carried. Other artifact kinds require
separate reconciliation.
Under an adopted intent 024 cohort, the readback panel is the same
replacement-input panel the live graph uses: metric records and batch
members that describe a replaced parent's superseded original input are
removed from the proposal and counted in the readback
(`superseded_records`), while records the reader still accepts are kept.
By default a missing cited artifact refuses the refresh. If an already
adopted candidate's report no longer exists, or a report without retained
source has lost its singleton prepared manifest,
`--omit-missing-candidate-sources` prepares a partial proposal: all omitted
records and missing paths appear in readback.json. The old bundle is
unchanged; omissions are unresolved evidence, not historical-unrecoverable
resolutions or numerical observations. Malformed, conflicting and other
unsupported evidence still refuses the refresh. Keep source batches and
diagnostic reports outside disposable agent directories.

The ordinary bundle reader validates the result on the signed snapshot.
The command emits a proposal and before/after digests; a coordinator
checks that the publication and original bundle have not advanced
before atomically adopting it.

For a **snapshot-only** refresh with no changed records, omissions or
supersessions, use the cooperative adoption helper. Copy the exact two
digests from the preparation readback:

```sh
python -m benchmarks.work_snapshot_adoption \
  --existing-root "$EVIDENCE_ROOT" --proposal "$PROPOSAL_DIRECTORY" \
  --expected-old-sha256 "$OLD_SHA" --expected-proposed-sha256 "$PROPOSED_SHA" \
  --adopt
```

Without `--adopt` it is a read-only check. With it, cooperating writers
serialize using the stable `.current-adoption.lock` file, check both
digests and the live publication ref, preserve an exact content-addressed
backup, fsync and replace the bundle atomically. It refuses changes to any
non-snapshot field, record or JSON scalar type. It does not perform the
scientific revalidation itself: use only a proposal from the canonical
refresh command. A refresh that changes or removes records still needs
explicit reconciliation. Other writers of `current.json` should take the
same lock; legacy scripts that ignore it cannot receive the same
concurrency guarantee.

### Retain candidate diagnostic sources

New candidate diagnostic reports keep the exact small original
`case.json`, `terminal_evidence.json` and `conseq_all.csv` bytes in the
report itself. Their existing binding remains unchanged. For refresh,
replay the case result against the current signed version's evidence
digest, verify the original canonical read pair and uncovered table
digest, and apply the same metric validators. This avoids depending on
an entire disposable execution directory for future diagnostic refresh.
It is not a full execution archive or a new publication proof; native
and other stage artifacts are not reconstructed. Missing original reads
or an unavailable exact signed case still prevents replay.

Copy already validated reports to a new directory without recomputing
measurements:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_synthetic_diagnostics \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_CURRENT_BENCHMARK_DATA_COMMIT \
  --identity EXACT_CANDIDATE_IDENTITY \
  --retain-report /path/to/fast/H001.json /path/to/likelihood/H001.json \
  --aligner-sha EXACT_ALIGNER_SHA256 --aligner-version EXACT_VERSION \
  --out /path/to/new/retained-reports
```

The command verifies the existing report against its original singleton
batch, then verifies the copy produces precisely the same metric records.
It does not edit the original report or shared bundle. The coordinator may
use the new report paths after validating the same source and metric values.
An absent original receipt cannot be manufactured from a same-alias or
even content-identical table from another execution. If an ordinary report
was previously validated and adopted before its batch disappeared, a
historical recovery may instead preserve that exact report and prior
bundle, recover its byte-identical uncovered table, and reproduce the
deterministic diagnostic values on the original canonical reads. Explicit
`historical_source` report metadata names the preserved prior report and
bundle with their exact digests and embeds the recovered uncovered bytes.
The readback verifies the current signed case, source/image, read pins,
table digest, old diagnostic proofs and exact previously adopted values.
This is historical measurement recovery, not reconstruction of a terminal
seal or a new execution. Retired instructions remain unresolved without
the original comparable accounting receipt, even when the prior count
agrees with the signed numerical projection. Do not use this path for
a never-adopted report. The ordinary and retained-seal validation paths
remain unchanged.

If an independently reviewed search establishes that the original candidate
accounting receipt has been lost, record an exact candidate-specific
`resolution_batch` with reason `historical_unrecoverable`, citing the
receipt census and previously adopted historical fast reports. The refresh
reader rebinds the signed image, cases and prior numeric projections,
checks that the original receipt has not reappeared and emits no numeric
counter. Candidate inspection carries this resolution only for the exact
same image; a later recovered receipt requires explicit reconciliation.
This resolves P5 missingness, not QT0, QT+ or a complete numerical row.

Original-rival exact likelihood refused by both the primary cell budget and
its one explicit retry budget is resolved only under the founder decision
of 2026-12-18 in AGENTS.md. Write the reviewed roster with
`python -m benchmarks.work_likelihood_budget_resolution --snapshot-repository
REPO --snapshot COMMIT --members ROSTER.json --out /abs/report.json`
and add the printed `resolution_batch` (metric `likelihood`, reason
`not_applicable`). The retained refresh rebinds every member to its signed
uncovered-stage retry refusal, binding and charged cells, and refuses a
published value, a measured retry, a primary refusal alone, the candidate,
or changed budgets. It supplies no numeric value.

### Inspect one measured candidate using retained diagnostics

For an exact integrated image, build a private inspection bundle without
re-running assemblies or changing the shared qualification target:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_inspection \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_CURRENT_BENCHMARK_DATA_COMMIT \
  --candidate-identity EXACT_INTEGRATED_IMAGE \
  --rival-root /path/to/current/work-evidence \
  --candidate-root /path/to/previous/same-image-inspection \
  --report /path/to/retained/diagnostic.json \
  --aligner-sha EXACT_ALIGNER_SHA256 --aligner-version EXACT_VERSION \
  --out /path/to/new/inspection
```

The prior candidate root and new diagnostic reports are optional. Original
rival metrics and complete rival-only resolution batches are rechecked
against the current signed snapshot; prior candidate metrics are reused
only from that exact source/image and their own cited reports. New reports
use the same diagnostic reader. Equal duplicate values keep the earlier
evidence reference; conflicting values require investigation. Facts,
candidate resolutions, repeat noise and tag state are not transferred.
The result is an ordinary private bundle and an inspection-only profile,
not a launch or qualification decision. The shared record is untouched.

### Reuse an existing measured integrated candidate

An already published integrated image can be measured on additional canonical
inputs without rebuilding it or reconstructing a historical COPY receipt.
The reuse record binds the exact source/image in a signed benchmark-data
snapshot to the present immutable image, its frozen MiCall parent, and the
actual sole added binary layer. It is not a build or qualification claim.

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.expanded.retained_integrated_image \
  --snapshot-repository /path/to/local/signed/snapshot.git \
  --snapshot EXACT_BENCHMARK_DATA_COMMIT --source EXACT_SOURCE_COMMIT \
  --image EXACT_IMAGE_ID --out /path/to/retained-image.json
```

Pass that ordinary record as `--receipt` and its SHA-256 as
`--receipt-sha256`, together with `--retained-image`, to the existing
`scripts/core_parallel_campaign.py`. The existing bounded runner selects
the canonical physical or synthetic roster, rechecks measured identity and
the actual added layer, and retains the reuse record in the prepared manifest.
It does not invent a portable-postbuild receipt. All live guard, resource,
input, reference-blindness and terminal evidence checks remain unchanged.
Check-only preparation does not launch any arm. Coordinate first attempts
with the current bridge or selected campaign, and register the execution
source with the publication collector before any armed run. A retained image
record alone does not authorize an experiment.

### Historical original-run RAM noncapture

A reviewed audit of successful original-rival physical arms can resolve the
evidence collection obligation as historical noncapture, without assigning a
peak RAM value. Rebinding checks the exact terminal receipt digest, image,
covered score, absent resource record and full missing roster against the
signed current snapshot. This is not a RAM qualification pass; no alternate
container's peak is substituted. If a missing arm later gains a comparable
measurement, reconcile the old noncapture batch against the new snapshot
rather than silently keeping it.

### Discover missing ordinary candidate diagnostics

The same backfill command can discover ordinary singleton batches from the
publication registry instead of manually listing campaign directories. Use
the adopted bundle for selection and the exact matching signed snapshot for
validation:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_synthetic_diagnostics \
  --snapshot-repository /path/to/local/signed-data --snapshot SIGNED_COMMIT \
  --identity IMAGE --registry /workspace/ivanka-version-publication-registry \
  --existing-root /workspace/ivanka-work-evidence \
  --aligner /path/to/minimap2 --aligner-sha SHA256 --aligner-version VERSION \
  --scratch /path/to/owned/scratch --out /path/to/new/reports
```

Use `--aliases R037 R038` to restrict discovery to assigned ordinary aliases
in the signed version. Duplicate or unknown aliases are refused. The discovery
report lists the requested scope and any requested aliases not pending in
that mode (already measured, resolved in the adopted bundle, or lacking a
successful signed arm). This is
only a work-selection filter, not a new evidence or qualification rule.
Use `--likelihood-only` and a separate output directory for likelihood
reports. Discovery only selects successful original cases missing a
unresolved metric of the requested mode from the matching bundle. Explicit
individual and batch metric resolutions with reasons historical_unrecoverable
or not_applicable are respected for selection only. They supply no numeric
value and are not changed by discovery. It locates
ordinary registered core campaign sources by the exact signed case
digest, not by an alias alone; the ordinary binder rechecks the
selected batch. Valid existing reports in the output directory can be
replayed without a surviving batch. The command reports missing sources
and registry read errors explicitly, and processes the available cases.
A missing source or a diagnostic refusal remains unresolved. The
read-only lookup can use an exact archived registration manifest when
the original is absent; that does not recover its referenced campaign
or outputs. Registry errors name the failed lookup stage and matching
sample aliases, so an unavailable case is not confused with one that
was never registered. Discovery
does not launch assemblies, adopt records, or mark obligations resolved.

### Backfill ordinary candidate diagnostics from signed singleton batches

Use the existing retained diagnostic reader for a completed campaign or an
explicit subset of singleton result directories across several campaigns:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_synthetic_diagnostics \
  --snapshot-repository /path/to/local/signed-data --snapshot SIGNED_COMMIT \
  --identity IMAGE --batch /path/to/arm1/result /path/to/arm2/result \
  --out /path/to/private/fast --aligner /path/to/minimap2 \
  --aligner-sha PIN --aligner-version VERSION --scratch /path/to/scratch
```

For the exact likelihood report, use the same batch arguments with
`--likelihood-only --out /path/to/private/likelihood`; the clipping aligner
and scratch arguments are unnecessary in that mode. Alternatively use
`--campaign /path/to/campaign` for the whole completed campaign; its batch roster is checked before any report is written. The
explicit batch list permits partial signed publication without waiting
for unrelated arms. Each batch must bind to a unique canonical successful
arm of the same exact integrated image in the signed snapshot. Existing
reports are revalidated against the same batch and mode before reuse.
The reports can be passed to the candidate inspection command above or
combined with the current same-candidate evidence using the additive proposal
command below. Diagnostic generation itself never changes shared evidence.

### Prepare a candidate diagnostic append proposal

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_diagnostic_bundle \
  --snapshot-repository /path/to/local/signed-data --snapshot SIGNED_COMMIT \
  --candidate-identity IMAGE --existing-root /workspace/ivanka-work-evidence \
  --aligner-sha PIN --aligner-version VERSION \
  --report /path/to/fast/H*.json /path/to/likelihood/H*.json \
  --out /path/to/new/proposal
```

Each report is validated by the same signed-case diagnostic binder. Relative
command-line filenames are resolved to absolute report paths before they
become evidence references. The existing bundle must already identify the
same snapshot and candidate; refresh it separately if publication advanced.
All previous records are preserved in order, equal duplicates retain their
earlier evidence, and conflicting values or resolutions are refused. The
normal bundle reader validates the proposed file and the readback records
exact before/after counts and digests. A coordinator checks the current
snapshot and original bundle digest, then adopts the proposal atomically.
The command does not modify shared files or select a campaign.

### Sealed native versus final stage diagnostics

For one exact integrated image, compare its retained native FASTA with its
sealed uncovered consensus on the same deterministic original-pair sample:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.work_candidate_stage_diagnostics \
  --snapshot-repository /path/to/local/signed-data --snapshot SIGNED_COMMIT \
  --identity IMAGE --batch /path/to/ordinary/singleton/result \
  --out /path/to/new/private/inspection
```

The existing candidate binder rechecks the signed arm, original reads and
terminal seal. The native FASTA reader also requires a retained pinned FASTA
and consistent sibling sequences; no historical CSV proxy or unpinned copy
can substitute. Each report retains separate k-mer, continuity and fixed
exact likelihood diagnostics, the common sampling counts and source digests.
Identical sequence multisets share a calculation. Budget-exceeded likelihood
remains missing. Add `--include-unstitched` to inspect the intermediate
whole-seed uncovered MAX consensus as well, when its CSV is retained and
pinned by the terminal seal. This is the same whole-seed selection as the
final diagnostic, including eligible additional rows, not an exclusive
haplotype assignment. The existing `same_sequence_multiset` field still
compares native and final only. These are inspection-only stage comparisons, not
publication proofs, new qualification metrics or candidate work records.

### Known-truth calibration readback for the six diagnostic variants

Use `benchmarks.work_diagnostic_validation` with an exact signed snapshot,
a current compatible work-evidence bundle and the already pinned clipping
aligner. It revalidates the published likelihood, continuity and k-mer
proofs and the cited private diagnostic reports, then compares each exact
uncovered-stage diagnostic with uncovered final truth alignment on the
canonical single-scoring-truth synthetic inputs. The original six rivals
and one exact selected candidate image are used; historical base Ivanka,
replacement inputs, PX tools and raw multi-truth alignment are excluded.

The output separates individual metric coverage from the common-six-metric
arm panel, reports exact concordance, discordance and both kinds of ties,
and measures best/worst tie-selection regret against the best truth score
among those same measured arms. It also reports family and per-tool
coverage. A tie is not a strict correct ordering, and no missing metric or
alignment is imputed. The audit is descriptive; the canonical cohort is
not an independent holdout, and it does not set a completion fact, modify
QMET, or establish a new biological acceptance threshold.

Under an adopted intent 024 cohort the readback uses the same
replacement-aware panel as the live graph. A replaced parent's original
input is left out and counted (`replaced_parents_excluded`); it is never
mapped to its replacement input. A frozen rival's replacement-input
calibration report in the bundle is revalidated by regenerating its
records through the signed rival version it names.
