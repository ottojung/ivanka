# Expanded seven-assembler benchmark — mandatory v2 acceptance gate

> **Current policy:** [Intent 021](../../docs/intents/021-alignment-ram-qualification.md) supersedes older runtime gates, IVA-only P0 and failure/completeness blockers for P0–P2 below. Historical evidence is unchanged; use alignment and peak RAM, and defer competitor failures to P3. From 2026-12-08, every current PSI gate requires strict positivity for every real r >= 1; PSI(0) is diagnostic only. The older thresholds below are historical where superseded by Intent 021.

> **FROZEN MiCall baseline — unconditional.** Never patch, rebuild with
> altered MiCall code, swap or update the shared MiCall base image or
> clinical processing stages to fix a failure, even if a bug is proven or
> Haploflow cannot complete. Document the problem and preserve an honest
> failed/incomplete result. Optimize Ivanka's Rust implementation and
> external benchmark tooling only. Keep the source-pinned seven images
> unchanged. [Binding policy](../../docs/bench/frozen-micall-base.md).
>

> **Current objective: scientific v6 (November 17, 2026).**
> Optimize the integrated MiCall benchmark score over **every
> generating truth at ≥15% nominal abundance**. Four source-pinned
> HCV/HIV and HCV/V3 mixture families join the existing 25 families:
> **29 × 16 = 464 synthetic**; with the 198 physical inputs there
> are **662 qualifying cases**. The synthetic score is
> `10000 × mean(best_local_alignment_i / truth_length_i)`;
> each required truth has its own additional 90%-of-best-comparator
> floor. See [Intent 006](../../docs/intents/006-expanded-qualification.md)
> and [scientific v6](../../docs/scientific-synthetic-v6.md).
> Historical 400-case pipelines, source identities and raw scores
> remain separately inspectable, but can never count as v6.
>
> **Historical: November 17, 2026 scientific v5 restart (superseded by
> v6 above).** The default HXB2
> generator has been redesigned (matched biological truths across
> read-stress families, empirically aggregated per-cycle quality,
> sparse 3–24× depth, modeled insert mixtures, and tie-aware 50:50
> evaluation). That 400-case v5 cohort was regenerated and later carried
> unchanged into v6's 25 original families. Old v1/v2/v3/v4/v5 records are
> **historical only**, not evidence for v6 qualification. The current source code
> supports a distinct seed-900–903 holdout, reserved for post-freeze
> evaluation. See [scientific v5](../../docs/scientific-synthetic-v5.md)
> (historical). Its 50-minute / 5 GiB per-arm limits are superseded by
> 2,400 seconds / 4,000,000,000 bytes (see AGENTS.md).


**Historical execution order (November 18):** This order was used to
measure the 662 cases for the first releases. First finish the 198 physical
samples for all six non-Ivanka assemblers, including their eligible frozen
resource retries. Next complete those **same six assemblers on all 464
synthetic cases**. Only then run Ivanka, physical 198 first and synthetic
464 last, using preserved original six-arm evidence without recomputation.
The four complete historical synthetic cases and all partial arms remain
unaltered. No MiCall base or container changes are allowed.
See [six-first scheduling](../../docs/bench/six-first-handoff.md).

**New mandatory conditions:** Under
[Intent 007](../../docs/intents/007-assembler-bench.md), canonical runs
must execute every assembler **as integrated into MiCall** and publish
reviewable, independently verified results on Ivanka's GitHub Pages
`/bench/` path. Under [Intent 008](../../docs/intents/008-hxb2-synthetic-truth.md),
all new biological synthetic truth must be **HXB2 or random
HXB2/other-HIV-subtype homologous recombinants**, optionally with
≤5% uniformly random, untargeted substitutions. **Generic random
A/C/G/T genomes are forbidden.** The legacy v1 generic-random generator and its 400-case dataset are
**historical diagnostics only**; the default generator is HXB2-derived.
The earlier source-pinned 400-case cohorts (including scientific v5) are
historical. The current synthetic cohort is the 464-case
[scientific v6](../../docs/scientific-synthetic-v6.md) cohort; together
with the 198 physical inputs it forms the 662 cases measured by the
full MiCall-integrated comparison. Release `v0.1.0-beta.1` passed
P0–P5 on all 662 cases, with its certificate on the `benchmark-data`
branch. The Assembler Bench Pages report is at `/bench/`.

**MiCall source requirement:** Every assembler's MiCall integration
and all MiCall benchmark containers must be committed, built and pinned
to exact revisions of [`ottojung/MiCall`](https://github.com/ottojung/MiCall)
([Intent 011](../../docs/intents/011-ottojung-micall-fork-provenance.md)).
The upstream `cfe-lab/MiCall` must never receive pushes or PRs
([Intent 010](../../docs/intents/010-upstream-micall-read-only.md)).
Audit the existing frozen images' source identity before qualification.
Any nonconforming image remains nonqualifying: **do not patch, rebuild or
migrate the frozen MiCall base** to make the evidence pass.
The public `/bench/` pages must link to exact full fork commit SHAs.
**Tool isolation ([Intent 016](../../docs/intents/016-dedicated-assembler-branches-and-containers.md)):**
all seven contenders require their own `ottojung/MiCall` branches
`bench/assembler-<tool>` and separately built dedicated tool-only
containers, each from its exact branch commit and same downstream
MiCall base. The previous combined all-tools image is historical-only.

**This benchmark is required now for Ivanka completion and future releases.**
It is an additional strict qualification, **not** a replacement for the
original 198-sample IVA comparison or its all-r Ψ conditions. Every one of
the 662 cases and all seven tools must be accounted for; incomplete runs
**do not pass**. **No seven-way pass has yet been established.**

## Scope and acceptance

- **Real:** exactly 198 unchanged paired FASTQs, same independently verified
  33-reference MiCall FINAL-MAX scorer, same updated-MiCall base and
  1,800-second per-arm limit. Each assembler must be exposed through the same
  MiCall reads1/reads2/output boundary using an image with immutable source,
  binary and MiCall-base provenance.
- **Synthetic:** 29 prespecified families × 16 fixed seeds = **464**
  cases: 25 HXB2-derived stress/mixture families plus four mixed-virus
  HCV/HIV and HCV/V3 families. All hidden truth genomes
  satisfy Intent 008: HXB2, random homologous HXB2/other-subtype recombinants,
  and optional ≤5% uniformly sampled substitutions; no arbitrary random
  genome generation or truth-level engineered repeats, inversions, GC
  profiles or targeted mutation clusters. Freeze parent accessions,
  alignments, seeds, ancestry, exact mutation sites and FASTQ/truth SHA256s.
  Keep every truth inaccessible to every assembler. The independent
  local alignments use the frozen dominant truth or the two equally
  dominant truths in a 50:50 mixture, with the same final MiCall scorer.
- **Competition:** IVA, Haploflow, MEGAHIT, ABySS, SPAdes, Velvet and
  Ivanka. All seven must produce an attributable attempted result for each
  input. Missing executables, missing result rows, undiagnosed tool
  failures, partial cohorts, missing binary hashes and timed-out runs
  **cannot be converted into Ivanka wins**.
- **New gate:** for **each of the six rivals**, separately on the 198 real
  and 400 synthetic samples, require both **final MiCall** signed-power
  local-alignment Ψ(r)>0 and full-pipeline runtime Ψ(r)>0 for
  **every real r>=0**. Additionally, **MiCall with Ivanka** must score
  at least 90% of **MiCall with the best rival** on each sample.
  Both cohorts use the same maximum local alignment of final MiCall
  MAX consensus sequences to the independently frozen reference panel. Reports must expose individual families and failure reasons.
  Strict all-r testing uses the existing `benchmarks/psi_acceptance.py`.

This is intentionally harder than the old IVA-only benchmark. It may be
impossible to satisfy in every scenario with today's assembly strategy,
which is precisely what makes the failures informative. A *failed*
competitor run must be diagnosed, rerun under fixed conditions or marked
an incomplete comparison, not rewarded with a fictitious score.

## Included synthetic stresses

The families are **read-level** stresses, never exemptions to the
HXB2-derived truth requirement. Families that used to fabricate
truth-level repetitive sequences, inversions or unusual GC composition
must be redesigned without altering the allowed truth genome.

`clonal`, `iid_errors`, `quality_decay`, `cycle_bursts`,
`homopolymer_slippage`, `systematic_errors`, `gc_dropout`,
`amplicon_hotspots`, `coverage_hole`, `low_depth`, `ultradeep`,
`pcr_jackpot`, `mate_quality_asymmetry`, `strand_bias`,
`adapter_tails`, `contaminated`, `minority_5pct`,
`minority_30pct`, `equal_strains`, `tandem_repeat`,
`inverted_repeat`, `overlapping_mates`, `long_inserts`,
`discordant_pairs`, `complex_mixture`.

The old **ineligible** generic-random v1 cohort is preserved at
`/workspace/ivanka-expanded-synthetic-v1-20261112`, with manifest
SHA-256 `dbcd7a1328e3e84c1a82d1fed7677fcbcd5e02a9a4efe230be79bc9efb372491`.
It was used for 400 × 7 exploratory diagnostics, not qualification.
Do not regenerate it for active tests or promote its scores into a
passing benchmark. The replacement HXB2-derived 400-case cohort has been generated and
independently replay-validated. Its current fixed v2 manifest and
attestation are committed under
`benchmarks/expanded/references/hxb2-400-v2-{cohort,validation}.json`,
with cohort SHA-256
`314e9b67429b332a900ec98829144d3b065d6473733eefaf9337a89e17ce3ea6`
and verification SHA-256
`7d21ff441b2a0297baecb830ad6e67421e72d878e4398dc4a79acc3b932c2cb3`.
The private working copies of the **synthetic** FASTQs and hidden truth are
on `marceline-dev` under
`/workspace/ivanka-hxb2-qualified400-v2-20261112`.
This cohort has **not** passed a seven-assembler integrated MiCall run.

The model includes correlated errors, read-cycle-specific errors,
homopolymer one-base insertions/deletions, hard coverage gaps, technical
contamination, within-sample coverage fluctuations, PCR jackpots,
incorrect pairs and several haplotype abundance patterns — not merely
uniformly random substitutions. The generator is **not** a calibrated
biological simulator; measured real library profiles, quality-score
calibration, read-start distribution, fragment-size mixture and systematic
bias should later be added, and untouched cases locked for validation.

## Source-attested fork MiCall qualification attempts

Use the **dedicated branches and per-assembler images** from
`ottojung/MiCall`, not runtime-patched variants or mutable image tags.
For the same immutable image map of seven full SHA256 IDs, source
checkout and independent attestation, the new fork-specific runners
revalidate installed source and actual binary identities before launch:

```sh
python3 -m benchmarks.expanded.fork_micall_synthetic \
  --data /path/to/verified-hxb2-400 \
  --images /path/to/seven-immutable-image-ids.json \
  --fork /path/to/seven-dedicated-source-roots.json \
  --base <immutable-fork-base-image-id> \
  --attestation /path/to/independent-fork-attestation.json \
  --out /path/to/fresh-synthetic-results --jobs 10
python3 -m benchmarks.expanded.fork_micall_real \
  --data /path/to/frozen-original-real198 \
  --images /path/to/seven-immutable-image-ids.json \
  --fork /path/to/seven-dedicated-source-roots.json \
  --base <immutable-fork-base-image-id> \
  --attestation /path/to/independent-fork-attestation.json \
  --out /path/to/fresh-real-results --jobs 10
```

The synthetic runner can resume using `--resume`, provided the original
source manifest matches identically. It audits the previous results
stream and recovers independently verified per-case checkpoints, and
reclaims successful-arm scratch after scoring. Failed cases remain
recorded as failures, not Ivanka wins. The real runner compares each
competitor with a fresh original IVA control on the fixed 198 samples.
Neither runner independently declares passing qualification: use the
strict separate-cohort seven-way gate and obtain genuine complete
successes, runtime evidence and 90% per-case alignment floors first.
Use `--limit` (synthetic) or `--sample`/`--tools` (real) only for explicitly
**unqualified** development smoke tests.

## Large benchmark scratch retention

A 400-case seven-arm MiCall run produces substantial intermediate
`scratch/` files. The source-pinned runner still measures complete
in-container MiCall execution, then scores final consensus and commits
`matrix.json`, `execution.json` and the streamed case row. Only **after
that commit** does it verify all final-output hashes and delete
successful-arm `scratch/` directories; failed-arm scratch remains for
troubleshooting. Final MiCall CSVs, stdout/stderr and monotonic timing
are never deleted. Scratch does not contribute to a result's recorded
timed interval and is reproducible from pinned reads and images.

An existing long-running benchmark can be cleaned safely without
changing its numeric records or image commitments:

```sh
PYTHONPATH="$PWD:$PWD/benchmarks" python3 -m benchmarks.expanded.micall_retention \
  /path/to/checkpointed-run
```

Add `--follow --watch-pid <runner-PID>` to reclaim newly committed
successful cases until the run completes or its original process exits.
The retention tool checks each case against its full checkpoint and
pinned source/result hashes before removal; interrupted/uncommitted
cases are never modified. This is disk management, not a qualification.

## Tool profiles (reviewed interface, default-oriented)

| Tool | Input CLI | Expected output |
|---|---|---|
| Ivanka | **target:** direct Rust binary, empty environment, `ivanka --reads1 R1 --reads2 R2 --output F` | `F` |
| IVA | `iva -f R1 -r R2 -t 2 out` | `out/contigs.fasta` |
| Haploflow | `haploflow --read-file BOTH.fastq --out out --filter 100 --strict 0` | `out/contigs.fa` |
| MEGAHIT | `megahit -1 R1 -2 R2 -t 2 -o out` | `out/final.contigs.fa` |
| ABySS | `abyss-pe k=41 B=128M j=2 name=assembly in='R1 R2'` | `assembly-contigs.fa` |
| SPAdes | `spades.py -1 R1 -2 R2 --phred-offset 33 -t 2 -o out` | `out/contigs.fasta` |
| Velvet | `velveth out 31 -fastq.gz -shortPaired -separate R1 R2`; `velvetg out -ins_length 270 -exp_cov auto` | `out/contigs.fa` |

Haploflow accepts one FASTQ; the adapter **interleaves both original
mates** and includes conversion time. It cannot be assumed to exploit
pair geometry. Other tools retain paired input. All argv are explicit
arrays; no shell injection. Profiles are fixed *before* test-score
inspection. The current `velveth` profile assumes gzip inputs and a
270-nt fragment; use a prespecified input-specific insert estimate for
real mixtures instead of silently changing settings per result.

Tool interfaces: https://github.com/hzi-bifo/Haploflow,
https://github.com/sanger-pathogens/iva,
https://ablab.github.io/spades/running.html,
https://manpages.debian.org/trixie/abyss/abyss-pe.1.en.html,
https://github.com/dzerbino/velvet.

## Workflow

**Legacy source warning:** `benchmarks/expanded/synthetic.py`
generates arbitrarily random A/C/G/T biological truths. Preserve its
old outputs for historical audit, but **do not run it to create new
synthetic biological tests or qualification data**. A new deterministic
generator must use pinned HXB2 and subtype references, random
recombinant ancestry, and ≤5% uniformly random mutations, with an
independent preflight validator (Intent 008). Generating truth is
benchmark-only; reference FASTAs must never enter any assembler.

The following preserved standalone runner commands are **development
interfaces only** until the HXB2 cohort is replaced and all assembler
arms run under MiCall via Assembler Bench:

Pin every installed assembler executable and check the resulting hashes into
a frozen run manifest. **Qualification requires the default Rust-only
Ivanka binary invoked directly by MiCall**; the historical packaged Python
read-backed wrapper is not eligible. The existing local harness remains
exploratory until its Ivanka executable identity and MiCall child environment
are verified against Intents 001 and 002:

```sh
python3 -m benchmarks.expanded.pin_tools --out /results/binary-pins.json
python3 -m benchmarks.expanded.run_synthetic \
  --cohort /data/expanded-synthetic --out /results/synthetic \
  --binaries /results/binary-pins.json --threads 2 --timeout 1800
```

The synthetic runner outputs a fully attributable `results.jsonl` and
per-assembler `execution.json` containing elapsed time, input/output
paths, tool SHA256 and command/exit status. Biopython is required for the
hidden-truth scorer. Tools are **not** silently installed and no fake
results are used. This local runner is a *development harness*; formal
cross-platform qualification must isolate each assembler in its own
source- and binary-pinned container with only the reads mounted, not the
truth. These seven source-labeled containers are built and smoke-tested on
`marceline-dev`; their immutable IDs must be pinned for every formal run.

For **both the real and the synthetic qualifying cohorts**, Assembler
Bench must run the assemblers via their real MiCall integration; the
standalone synthetic adapter path does not qualify by itself.
For the real cohort, build six independently pinned compatible MiCall
candidate images, including the direct default Rust-only Ivanka.
They must all share the exact updated-MiCall base and implement the same paired-input
contract. Record the full image IDs in a seven-key JSON manifest, then
use `python3 -m benchmarks.expanded.run_real --images IMAGES.json
--data /data/original-198 --out /results/real-raw --jobs 10`.
This re-runs both IVA control and each candidate on all original reads;
no cached control imports are permitted.

Convert six full physical paired-run result sets into a seven-assembler
sample matrix with `python3 -m benchmarks.expanded.real_matrix
RUNS.json --output /results/real.jsonl`, where `RUNS.json` maps the six
candidate names to `{"image_id":"<64 hex>", "results_jsonl":"..."}`.
Combine with the synthetic matrix:

```sh
python3 -m benchmarks.expanded.combine \
  /results/real.jsonl /results/synthetic/results.jsonl \
  --output /results/expanded-gate.json
```

The qualification command returns nonzero until all 598 cases
and every assembler meet every criterion. The final MAX local
alignment uses match +1, mismatch -1, gap open -2, gap extend -1
and both DNA orientations. Every score is a raw alignment point
total; standalone contig-level evidence cannot satisfy this gate.

The actively eligible synthetic cohort has a **MiCall-compatible,
Illumina-style paired FASTQ header** with a separate read descriptor:
`@synthetic:family:seed:fragment 1:N:0:1` and `2:N:0:1`.
The v2 HXB2 cohort has valid biology but historical one-token FASTQ
headers; it cannot be substituted for the new **v3** source-attested
MiCall-integrated benchmark. The v3 source manifest and independent
attestation are pinned in
`benchmarks/expanded/references/hxb2-400-v3-micall-{cohort,validation}.json`,
with SHA-256 of `cohort.json`:
`a390ba4ecec60e2dcf2af8d7a933d7c399e401e5a44a42ac7adf868f2b341113`.

The MiCall-integrated runner invokes every assembler through
the same complete MiCall pipeline. It mounts reads and output only;
evaluation occurs after MiCall exits. Every final MAX sequence in
conseq.csv is assessed using the shared local-alignment scorer, with
the frozen majority generating truth (or both tied generating truths
in a 50:50 mixture) as the reference panel.
Missing final output or invalid provenance fails closed. Example:

```sh
python3 -m benchmarks.expanded.micall_synthetic \
  --data /data/hxb2-micall-400 \
  --images /results/seven-full-image-ids.json \
  --out /results/integrated-synthetic --jobs 10 --timeout 3000
```

`--limit 1` is a diagnostic development smoke **only**, never a
passing run. Qualification uses the full 464-case v6 cohort and the
198 physical inputs.

The synthetic cohort additionally needs independent HXB2 ancestry
validation; old random-genome cohort scores remain ineligible. Passing a local combine step
alone is still insufficient: independently verify HXB2 truth ancestry,
MiCall integration and public `/bench/` publication under Intents 007/008. The strict evaluator
intentionally has no option to reduce cohorts or skip a tool in
production. The functions support smaller test matrices only through
explicit Python unit-test parameters.

## Final MiCall local alignment

The common scoring function is
benchmarks.reference_panel.best_panel_alignment. Both cohorts supply
final MiCall MAX sequences and their independently fixed reference panel.
Alignment is local, uses both DNA orientations, and returns unnormalized
points. A synthetic sample has one generating truth as the reference,
except a 50:50 case which has both equally dominant generating truths;
the physical panel uses its pinned references.
Neither scoring panel enters an assembler or MiCall process.

The evaluator for a completed synthetic MiCall output is
benchmarks.expanded.micall_dominant.evaluate_final_alignment. A missing
final MAX output is a failed integrated MiCall result. Both cohorts use
the identical score-origin value micall_final_max_reference_panel_v1,
and the 598-case site preserves the raw alignment points.

## Isolated seven-image synthetic diagnostics (not canonical MiCall qualification)

This currently available supplementary runner executes all seven candidates as separate,
source-labeled images descended from the identical updated-MiCall base,
never gives a container access to its hidden reference truth, and records
the exact image ID and command for each run. Native Ivanka uses the exact
ordinary three arguments with Podman's `--unsetenv-all`; no
`IVANKA_*` environment variable, wrapper, or optional CLI flag exists
inside that assembly call.

```sh
python3 -m benchmarks.expanded.podman_synthetic \
  --cohort /data/expanded-synthetic \
  --images /results/seven-image-pins.json \
  --out /results/synthetic-isolated --jobs 10 --timeout 1800
```

Each image is pinned by its immutable full ID, the source manifest SHA256
is checked, both input reads are mounted **read-only**, and the original
genome/hidden-truth directory is **not mounted**. Only once the assembler
exits does the benchmark-only Python **diagnostic** evaluator score
its raw FASTA. This is not a MiCall pipeline result and cannot satisfy
the mandatory synthetic qualification. In particular, the standalone
local-alignment diagnostic must evaluate **both DNA strand
orientations**; a reverse-complemented reconstructed genome is
scientifically identical. Recorded `seconds` excludes truth-scoring time
but includes container startup and adapter input preprocessing. The real
cohort separately uses in-container MiCall monotonic timing.

The resulting matrix declares `score_origin =
assembler_fasta_diagnostic_v1` and a standalone timing origin. The
strict combined gate rejects these stage labels. The next canonical
Assembler Bench must run **MiCall** on synthetic reads and score
its final MAX sequences, withholding truth from the pipeline
until its output is frozen.

The optional `--limit` is for development smoke tests only; the
unmodified fail-closed gate still requires exactly 400 synthetic cases,
all 198 real cases, and all seven tools in every case. Failed tools are
recorded as incomplete comparisons—not converted to zero-score victories
for Ivanka. Every output FASTA and tool image ID is retained for independent
rescoring and reproducibility.

This runner may be reused for supplementary checks after the HXB2-derived
cohort is generated, but the actual qualifying comparison must exercise
the full MiCall integration and publish its results through Assembler
Bench. No standalone-only synthetic output qualifies.

The first exploratory all-tools run is retained on `marceline-dev` at
`/workspace/ivanka-expanded-podman-full400-20261112`; its
`orientation-corrected-diagnostics.jsonl` independently rescores the
recorded FASTAs but is **not a qualified timed result**. The original
timestamped execution records are never rewritten.

## Hard limits and next steps

1. Keep all seven source-attested images pinned to the exact updated-MiCall
   base and verify executable hashes before qualification.
2. Install these wrappers in genuine isolated containers and freeze immutable
   image SHA256s, CPU/memory limits, tool versions and profiles.
3. Run A/B on 198 real samples plus 400 synthetic, recording per-arm
   runtime and explicit FASTQ/truth/provenance checks.
4. Measure repeats, phase switching, genome fraction, minority haplotype
   recall, misassemblies, molecule-level read assignment and peak memory as
   diagnostics, and examine family-stratified results before modifying Ivanka.
5. Ensure a distinct untouched validation seed set is never tuned against,
   and independently validate genotype/minority effects before clinical use.

`docs/assembler-comparison-20261112.md` explains the observed
Ivanka-versus-IVA strengths and testable weaknesses.
[The first 400-case synthetic retrospective](
../../docs/expanded-synthetic-diagnostics-20261112.md) summarizes the
mechanism-stratified outputs, real fail-closed competitor issues and the
candidate whole-contig retention rationale. It is diagnostic evidence,
**not** a passing seven-way qualification. Running a few smoke
tests does not qualify Ivanka against six assemblers.


## Retrospective source-level diagnostics

When the private frozen physical JSONL becomes accessible, run:
```sh
python3 -m benchmarks.expanded.analyze_results   /workspace/ivanka-read-tiling-overlap512-physical198-20261111/results.jsonl   --output /results/ivanka-iva-retrospective.json
```
The read-only report includes project-stratified outcomes, best-contig
length/count distributions, runtime–alignment correlations, 12 largest
regressions per metric and anonymous sample identifiers. The canonical
`qualify_updated_micall.py` remains the independent authority for
original input/file/image SHA256 qualification. The retrospective script
does **not** infer causes from those correlations.


## Pinning the MiCall competitor entry point

A competitor container must contain both
`benchmarks/expanded/micall_entrypoint.py` (installed as
`/usr/local/bin/ivanka`) and `benchmarks/expanded/adapters.py`
(installed beside it). Its audited `/etc/ivanka-expanded-tool` must contain
exactly one of `haploflow`, `megahit`, `abyss`, `spades`, `velvet`.
The matching binaries and libraries must be installed in the immutable
image, and `org.ottojung.expanded.assembler` must identify that tool.
The direct Rust Ivanka executable **must not** be replaced by this
Python adapter; it exists solely for the six external competitors in the
benchmark infrastructure. Any wrapper-based Ivanka result is unqualified.

Future image recipes must explicitly extend the fail-closed reviewed-source
list in `reference_isolation.py`; the old guard refuses unreviewed Python
copies, including nested scripts. The new independent hidden-truth scorer
must **never** be copied into a candidate image.

The current runner measures both MiCall arms afresh for each comparator.
It randomizes the order of the six full runs, but cannot alone eliminate
cross-run host interference. An improved design should interleave tool
executions by sample under identical resource constraints, with repeated
timing trials and an independent confirmation of hardware comparability.

## Validated external tool requirements

The official Debian 12 ABySS package requires a Bloom-filter memory budget
(`B=128M`) or MPI process count; the memory-efficient Bloom option is
selected consistently for every sample, together with two threads. SPAdes'
automatic PHRED offset detection cannot disambiguate constant high-quality
synthetic FASTQ records, so `--phred-offset 33` declares the known FASTQ
encoding for **all** samples. Haploflow's `--strict 0` enables recovery
of lower-abundance viral strains, as documented upstream; it is fixed for
all samples rather than tuned by the sample's truth. The five upstream
assembler image source recipes are in `benchmarks/expanded/images/`.
These options were fixed during interface validation, before any
seven-way cohort comparison or selection on score outcomes.

## Resumable HXB2 v4 full-MiCall seven-way attempt

To avoid losing verified work to container or host interruptions, the
integrated MiCall synthetic runner supports **`--resume`**.
Each complete per-sample matrix is committed atomically, and reuse
requires the same validated HXB2 cohort, the same seven immutable
images, exact runner/evaluator/timer source hashes, and matching
MiCall output/result hashes. A partial case is moved to an
`_interrupted/` archive; it is rerun from scratch with all
earlier output retained for audit. The resumed JSONL is rebuilt from
verified per-case records and has no duplicates. Reusing corrupt,
changed or mismatched evidence is a hard failure.

The HXB2 **v4** pinned manifest
(`references/hxb2-400-v4-micall-high-depth-cohort.json`)
uses the same 400 hidden HIV truths and ancestry as v3, but
10,000 paired reads for ordinary cases instead of 900. See
[the reference provenance and depth comparison](references/README.md).
The v3 cohort remains immutable and its low-depth missing-tool
outcomes are not silently discarded.

```sh
python3 -m benchmarks.expanded.micall_synthetic \
  --data /workspace/ivanka-hxb2-depth10000-400-20261112 \
  --images /workspace/ivanka-expanded-image-pins-whole-20261112.json \
  --out /workspace/ivanka-hxb2-seven-way-400-full-20261112 \
  --jobs 10 --timeout 1800
# After a verified interruption: rerun the identical command with --resume.
```

A `run_manifest.json` identifies immutable inputs and instrumentation;
`attempt_completion.json` distinguishes **all cases attempted**
from **benchmark qualified**. Any failed/empty/ambiguous tool arm
remains fail-closed. The mandatory original 198-real plus full
400-synthetic all-r Ψ gate remains unchanged; neither the v4 depth
change nor resumability constitutes a PASS.

## External-assembler binding in the physical 198-sample runner

The fresh full-MiCall real-data runner distinguishes **two audited
executable classes**. Ordinary Ivanka must remain the exact native Rust
ELF with empty child environment and only `--reads1`, `--reads2`,
`--output`; the native verification mode is **unchanged**.

The five other external assemblers use a source-pinned Python adapter
installed at the same MiCall entry point **only inside their explicitly
labeled competitor images**. `run_real.py` supplies
`--candidate-assembler NAME` **to the benchmark runner**, never to the
assembler. That benchmark-only mode requires all of the following:
the immutable image ID and common MiCall layers; the matching
`/etc/ivanka-expanded-tool` name; byte-identical SHA256 of both
reviewed `micall_entrypoint.py` and `adapters.py`; precisely three
necessary CLI arguments; and the same MiCall AST-enforced
`subprocess.run(..., env={})` execution. No references, arbitrary
settings, opt-in Ivanka tuning, or replacement of the native Ivanka
ELF are permitted. The mode is rejected by the original
18/198-sample Ivanka qualification and cached-control paths.

This fix enables valid external competitors to pass their actual
MiCall integration verification without weakening the Rust-only
contract. It does **not** automatically qualify any tool's real-data
scores or runtimes; all 198 × 7 complete physical runs and the
all-r Ψ gates remain mandatory.

### Source-attested fork containers

Intent 011 requires a separate image/source proof before **new**
qualification runs. Prepare seven full OCI image IDs built from a
clean exact ottojung/MiCall commit, and use
benchmarks.assembler_bench.fork_image_attestation to verify the
installed MiCall implementation, all assembler binaries, the shared
downstream base, the native Ivanka ELF and IVA's compatible samtools.
Preserve the resulting hashed attestation alongside run inputs.
Historical patched/upstream images must never be renamed as compliant
or treated as evidence for the new full-cohort gate.


## Branch-specific qualification attestation

For full qualification, supply a JSON file mapping the seven assembler
names to clean, published, exact-commit fork branch checkouts using the
--fork argument. Use a matching live-verified attestation created by
benchmarks.assembler_bench.dedicated_image_attestation, and exact pinned
image IDs for the seven branch-built images. The dedicated verifier
checks source commits, branches, the shared MiCall base, installed
downstream modules, executable hashes, tool isolation, and OCI layers.

Legacy single-commit fork attestations can only be used as diagnostic
historical evidence; they do not satisfy the mandatory dedicated
branch and container requirement. Never substitute shared-commit
images for distinct branch-built images in a qualifying 598-case run.

## Requalifying one changed Ivanka executable

When Ivanka changes but the other six MiCall assembler images are
identical, python3 -m benchmarks.expanded.fork_ivanka_requalification
executes **only** the newly source-attested Ivanka image. Before any
execution it verifies all seven dedicated MiCall branches, installed
image and binary hashes, cohort truth evidence, and the exact Rust
source commit embedded in the Ivanka image. This full-MiCall runner
retains the original final MAX alignment point score and monotonic
in-container runtime, with immutable case checkpoints and an exact
image/runner manifest for safe resume.

The resulting one-arm evidence is **not** a seven-way benchmark pass.
Unchanged rival executions can be reused only after checking their
original image IDs, tool outputs, source attestation, frozen input
hashes and cohort identities. A separately verified seven-way join,
not this runner, is responsible for all-r Psi and floor qualification.
No archived case is silently rebadged as a fresh execution.

## Reusing six unchanged rival MiCall executions

The companion benchmarks.expanded.reuse_unchanged_rivals command
compares an independently attested seven-assembler source profile to
an Ivanka-only requalification profile. It checks both frozen runner
manifests, all seven OCI image attestations, original executed inputs,
full original matrix.json and source execution.json files, and the
new changed-Ivanka checkpoint and source commit. Only the six
**byte-identical** rival images can be reused. The result retains the
per-arm original/new image IDs and independently hashed execution
files so that readers can distinguish executions across profiles.

The output is diagnostic overlap evidence, never an assertion that
the whole 400-case benchmark has passed. Source-identity differences,
mixed rival images, modified final MAX output, or a mismatched HXB2
truth manifest abort the join. Failed arms are retained exactly as
recorded; they cannot become successful measurements.

### Paired-read reconstruction comparison

`python -m benchmarks.expanded.paired_reconstruction_support --help`
describes an offline diagnostic for two MAX-consensus CSVs produced from the
same paired FASTQ input. Supply SHA-256 pins for all four inputs. By default
all MAX sequences are considered; `--longest` restricts each side to its
longest sequence(s). The report compares strand-canonical exclusive k-mers
and counts original FASTQ pairs containing exact windows meeting the minimum
Phred threshold at every base. Each pair is counted once per k-mer and once
per mutually exclusive support category.

This is a local read-evidence diagnostic, not a truth oracle or a
qualification metric. It does not establish whole-genome phasing, repeat
copy number, or independence of sequenced molecules. An empty exclusive
set has undefined median support, not zero support. The output contains
counts and provenance hashes rather than sequences, names or input paths.

### Local anchored-allele readback (diagnostic only)

`python -m benchmarks.expanded.anchored_allele_support` compares two
SHA-256-pinned consensus CSVs using the same two pinned original FASTQ mates.
It selects a unique longest MAX path from each set (reverse-complement copies
are equivalent; genuinely distinct ties are refused). It discovers differing
local path lengths between unique collinear exact anchors in both paths.
The quality threshold applies to every base of the entire directly spanning
read, and each original paired record contributes at most one category per
block. The output contains only lengths, offsets, hashes and aggregate counts.

An unspannable or unreported block is not evidence of absence. The diagnostic
does not infer abundance, global haplotype phase, repeat-copy number, or
independent molecules, and does not affect any qualification criterion.

### Paired path geometry (diagnostic only)

`python -m benchmarks.expanded.paired_path_geometry` takes the same four
explicit SHA-256-pinned files as the anchored-allele readback. It compares
unique longest MAX paths using two non-overlapping exact quality-qualified
anchors per mate, requiring every unique hit to agree on orientation and
offset. It distinguishes unresolved, overhang, same-strand, outward and
inward-facing projected geometry. For the same inward-facing pair on both
paths, it reports span differences and empirical span distributions, including
large shifts. The distribution of agreeing spans is descriptive, not a
calibrated insert-size model. No reference, sequence, raw read ID, or patient
path is emitted. This is not a full aligner or evidence of full haplotype phase.

### Anchored length spectrum (diagnostic only)

`python -m benchmarks.expanded.anchored_length_spectrum --help` describes
a complementary direct-span diagnostic with the same four pinned inputs.
It enumerates all observed interior lengths between the shared unique
collinear flanks, not merely exact matches to the proposed paths. A second
stratum requires sufficient sequenced length in the actual sequencing
direction to observe either candidate length. The report separates pair
counts, distinct observed sequence-pair signatures, and ambiguous or
conflicting observations. No raw sequences, read names, or paths appear.
This controls one length-dependent ascertainment difference; it does not
estimate independent molecules, calibrated allele frequencies, or phase,
and does not alter the qualification metrics.

### Physical panel versus known truth concordance

`python -m benchmarks.expanded.panel_truth_concordance --help` compares
the exact physical best-panel local alignment with the known-truth
local alignment on two pinned covered MAX consensus CSVs. It requires
one abundant v2 generating truth, the pinned manifest and truth FASTA,
and the exact panel digest. It reports agreement, inversion, either
kind of one-sided tie, or a tie in both metrics. An authentic empty
covered MAX output scores zero; a missing or malformed CSV is refused.

This is a diagnostic only. It neither changes the qualification metric
nor feeds references to the assembler. It deliberately excludes multiple
abundant truths, since their length-balanced aggregate is not comparable
to a best-single-contig proxy. Neither alignment metric guarantees
global haplotype phase.

### Fresh-seed admission experiments (not cohort adoption)

The same-truth background augmentation ladder cannot repair a biological truth
that the frozen integrated pipeline clips at the stitching stage. In that
situation, a separate, explicitly unadopted development experiment can test a
fresh seed in the same mechanism family. The first experimental block is
original seed + 16 (16–31); it is fixed before observing new outputs, preserves
nominal mixture fractions, coverage/stress recipe, quality profile and truth
model, and never touches the seed-900 validation holdout. The old sample and its
evidence remain unchanged.

Use `python -m benchmarks.expanded.fresh_seed_experiment` with a pinned
admission selection and explicit outstanding parent IDs. The resulting plan
may be executed through the guarded calibration runner. Its readback has
schema `ivanka.synthetic.fresh-seed-readback.v1` and is deliberately rejected
by the same-truth admission inventory. A successful witness is not an adopted
replacement or a P1 pass; adopting changed truths requires a separate reviewed
cohort revision and fresh same-input measurements for all frozen rivals.
