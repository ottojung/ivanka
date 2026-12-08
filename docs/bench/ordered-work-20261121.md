# Ivanka work plan — qualification-driven development

Current proposal, December 8, 2026. The [qualification algebra](../qualifications.md)
defines objectives; the [benchmark specification](../benchmark-specification.md)
defines measurement and evidence. This document only orders work. Historical
plans below are retained for provenance, not current instructions.

## Immediate objective and ordered milestones

The founder's December 8 request for a single coherent integrated P0/P1
numerical-pass candidate and signed source tag remains the immediate
milestone under [Intent 021](../intents/021-alignment-ram-qualification.md).
Do not silently replace it with a stronger new certificate or two images.
Keep its exact frozen historical gate definitions, including r>=1.
The December 4 checkpoint remains valid for its exact source; verify
preservation on the new candidate. No full release claim from this tag.

After that milestone, use the following order (proposed work ordering;
the qualification definitions do not depend on it):

| Priority | Target | Done means |
| --- | --- | --- |
| P0 | Physical numerical baseline, preserve QA+ over Physical and scoped QR0/QR+ | Verified physical pass for the coherent candidate |
| P1 | Synthetic alignment and scoped RAM; deliver the requested joint P0/P1 tag | Admitted cohort; one coherent candidate satisfies both legacy numerical gates; pursue stronger QA0 and QA+ synthetic |
| P2 | QA0, QA+, QR0, QR+ across their defined domains | Demonstrated new-spec alignment and RAM numerical passes, including the new 95%-of-worst synthetic floor |
| P3 | QT0, QT+ | Demonstrated instruction-count numerical passes; wall time remains diagnostic |
| P4 | QMET+ | Demonstrated broad diagnostic dominance |
| P5 | Complete[QA0, QA+, QR0, QR+, QT0, QT+, QMET+] | Complete, independently attested evidence and numerical passes; repair missing/failed rivals without rewriting history |
| Ongoing | QMET! | Improve magnitude on comparable panels while preserving achieved qualifications |
| PX | Additional ten assemblers and remap | Continuous ordinary guarded measurements and signed publication |

This is ordered acceptance, not serial execution. Keep scientific work,
metric implementation, admission, diagnostic backfills and operational
recovery moving concurrently wherever useful. Highest outstanding
qualification gets priority for candidate optimization; ready P1 work
gets first claim on the shared worker during the initial milestone.
Thereafter ready work for the highest outstanding priority gets first
claim. Never hold the worker idle merely for source/CI readiness; PX
and remap backfill whenever no higher-priority ready owned execution
request exists. Let active arms finish naturally. No SAVAGE-specific
engineering before the evidence-completion phase; ordinary PX continues.

Preserve demonstrated higher-priority qualifications and promote
independently measured coherent improvements to main promptly.
Use fast stratified native experiments followed by small frozen-MiCall
integrated comparisons and formal coherent-version runs; native proxies
are not formal evidence. Do not optimize individual physical losses
merely because they exist. Measure progress by real experimental outcomes,
not PR count. Preserve evidence and publication contracts, never weaken
guards, and never modify frozen MiCall.

## Migration work

The [Python qualification catalogue](../../benchmarks/qualifications.py)
and [numerical CLI](../../benchmarks/qualification_cli.py) implement the
algebra on prevalidated panels, with exact arithmetic, existing all-real
r>=1 proofs, and regression tests. Integrate a source-attested panel adapter
and certificate verification before formal new-spec claims. Evaluate the stronger QA0 and new
resource/diagnostic blocks on authenticated retained evidence first.
Audit synthetic W>0.9 independently of current admission; report
violations and seek explicit cohort decisions before replacing cases.
Validate chosen diagnostic variants on known-truth controls and pin
their exact versions before using QMET results for qualification.
Historical absent instruction measurements remain missing; inventory
coverage and plan any necessary prospective evidence collection explicitly.
Do not authorize reruns of completed historical arms solely for absent
metrics, change frozen images, or stall scientific work waiting for new
evaluator infrastructure. No new-spec pass is claimed by documentation.

## Historical work plan (superseded where inconsistent)

## Ordered Ivanka qualification and exploratory benchmark programme

> **Binding current work order (December 3, 2026 UTC):** P0 remains the first qualification gate, then P1, P2 and P3. Development is concurrent: prioritize unmeasured cases expected to affect strict all-r Psi; progress actual synthetic cohort calibration/witness acquisition; keep PX and infrastructure work moving in parallel. Individual physical score losses are normal, not standalone optimization objectives. Weighted covered alignment governs P0; unweighted covered alignment governs P1. Both retain complete-row RAM checks. Synthetic admission requires one of the 17 assemblers to meet >=95% length and >=50% similarity for every truth. Missing comparator/RAM evidence remains P3 work. Preserve running arms and immutable evidence; no new P1 qualification claim before P0 passes. Historical rules below are superseded where they conflict.

> **Current policy:** [Intent 021](../intents/021-alignment-ram-qualification.md) supersedes older runtime gates, IVA-only P0 and failure/completeness blockers for P0–P2 below. Historical evidence is unchanged; use alignment and peak RAM, and defer competitor failures to P3.

**Effective November 21, 2026. Founder-ordered execution policy.**

> **Live status (November 24, 2026, reconciled for Intent 018 on November 29):**
> see [current workplan status](current-workplan-20261124.md) for the alpha.7
> tag, the independently verified P0 `ORIGINAL_IVA_GATE_PASS`, the 464-case P1
> candidate, and the founder-ordered **removal** of the project-specific PX
> incremental ceiling, plus the exact-in-main verification behind the
> stale-PR cleanup. **[Intent 018](../intents/018-no-free-space-admission.md)**
> (binding, November 29) further supersedes every free-space reserve or
> threshold, including the dated 32 GiB/24 GiB/8 GiB figures recorded below;
> those figures remain accurate historical evidence for their policy versions
> and are not active gates. No available-space check may gate benchmark
> execution, builds or retries; independent scratch cleanup, identity and
> exclusive-worker rules, and explicit real-I/O-error handling remain.
> Cohorts are the current 198 physical + 464 synthetic cases, with ten PX
> tools and **P1 first claim, PX/remap continuously backfilling**
> ([priority guidance](p1-fast-loop-priority-20261128.md)). No frozen evidence,
> result or acceptance threshold was rewritten.

**Binding founder freeze correction — November 23, 2026:** MiCall shared source, remapping/stitching/preprocessing, and all seven original assembler images and historical results were explicitly **frozen before benchmarking**, reaffirmed November 18. It was a violation to implement the common native/G2P deduplication in draft [ottojung/MiCall PR #22](https://github.com/ottojung/MiCall/pull/22) and then use it to rerun Ivanka and IVA. **All 198 modified-source prospective Ivanka results, 198-case historical-cross-version Ψ diagnostics, and partial modified-source IVA results are NONQUALIFYING FOR THE FROZEN BENCHMARK.** Preserve their evidence but never use them as a frozen P0/P1 pass, or finish/restart those modified-source services. The prospective IVA service was explicitly stopped and unenrolled at 03:39 UTC; its operator-stopped final attempt is **not** a scientific failure. **Do not merge PR #22**, alter the seven frozen images, or recompute completed original comparator runs. Continue P0 by developing **Rust Ivanka only**, using the original frozen common MiCall pipeline and untouched frozen competitor evidence; investigate the original R042 102-versus-179 deficit within Ivanka. The prior future-source P0 milestones on this page are retained solely as **historical diagnostics of an unauthorized experimental source branch**, not valid progress toward acceptance. [Source freeze and correction audit](frozen-micall-qualification-restoration-20261123.md). The frozen seven-image manifest SHA256 remains `9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f`.



The previous seven-assembler trial is FINISHED, not passed: 198 authentic physical and 464 multi-truth synthetic samples, with seven terminal assembler attempts each. Preserve all 4,634 terminal results, 40-minute/4 GB resource observations, binary/source hashes, original results, and all failed cases. The seven frozen MiCall images and common clinical code are immutable. No completed terminal arm may be repeated or silently reclassified.

The archived native Rust implementation is [v0.1.0-alpha.4](https://github.com/ottojung/ivanka/releases/tag/v0.1.0-alpha.4); it passed the original physical 198-case comparison with IVA, but the expanded seven-assembler gate is not passed. The new work does not retroactively improve the tagged version.

**Current source-attested checkpoint (November 22, 23:54 UTC):** all **128/128 prospective source-affected physical cases** have genuine successful new-source executions, comprising 125 ordinary + three preselected controls; **125/125** ordinary cases independently pass both **provisional** 90% historical IVA and best-available-old-rival floors (5 gains, 7 regressions, 113 ties). This is **not** future-version all-r Ψ or version-consistent seven-way qualification. The required **70 source-unique true in-container runtime** stage has started under supervised `/run/service/ivanka-p0-unique-physical`; **14/70** completed at this snapshot, no original completed trial rerun. PX source integration for all ten additional NONQUALIFYING tools remains done, but actual OCI/pilots are incomplete; a rootless Podman common base build **exceeded the real 8 GiB incremental footprint** due eight abandoned Buildah working containers. The eight orphaned **PX-only** containers were removed with verified exact graphroot, reclaiming **8.74GB**; source-pinned failure-cleanup and error classification fixes have merged ([#385](https://github.com/ottojung/ivanka/pull/385), [#386](https://github.com/ottojung/ivanka/pull/386), [#387](https://github.com/ottojung/ivanka/pull/387), [#388](https://github.com/ottojung/ivanka/pull/388)). The independent original PX 32GiB free / 8GiB total incremental limit has **NOT** been relaxed; do not repeat the oversized common-base image build until a smaller source-pinned plan or hard quota is proven. Original seven OCI manifest unchanged. See [the detailed physical and experimental disk evidence](p0-source-unique-and-px-storage-20261122.md). Founder order and qualification criteria remain binding.

**P0 scientific gate update (November 23, 00:01 UTC):** Beyond the 125/125 provisional per-sample 90% floors, a real signed-power Ψ all-`r≥0` diagnostic against each original historical rival on valid overlaps showed three important **score-Ψ nonpasses**: Haploflow (125 paired; Ψ(0)=−0.064), ABySS (93 paired; maximum observed Ivanka loss −15 exceeds maximum gain +10), and SPAdes (76 paired; Ψ(0)=−0.092 and Ψ(1)=−0.658). IVA, MEGAHIT and Velvet score Ψ diagnostics are positive, as are all six runtime Ψ diagnostics. These are **subset and older-source comparator results**, not a final future-version rejection or acceptance; missing original rival outcomes must stay missing. See [the signed 125-case six-rival PSI matrix and outstanding scientific obligations](p0-source-unique-and-px-storage-20261122.md). This risk is **P0 Ivanka-controlled physical quality work**, not permission to prematurely repair original rival failures (P3 last). Continue genuinely timed source-unique 70 cases before final 198-case assessment.

**Newer definitive P0 status, November 23 at 03:15 UTC:** all **198/198 genuine future-source physical Ivanka executions** complete (128 affected, 70 source-unique fully re-timed). Full independent 33-reference report SHA **87e71bf74ae90bac5807f62a0e9399e5d00ac126b246a2a082183d2383d179a6**, **198/198 provisional 90% historical IVA and best-available-old-rival floors**, and score + runtime strict all-real-r Ψ **positive** on each historical successful paired subset (IVA198, Haploflow171, MEGAHIT188, ABySS106, SPAdes130, Velvet157). **NOT same-version seven-way qualification.** The required genuine source-consistent IVA retiming of all 198 physical cases is running under S6 /run/service/ivanka-p0-updated-micall-iva (one worker, source and resource bounded). Early first 26 same-source pairs meet 90% floor and positive score Ψ but have **negative runtime Ψ**, 20 runtime losses vs six wins, mean -1.471 seconds: inspect, not a final all-198 verdict. The shared R042 source fix scores 179 for BOTH prospective IVA and Ivanka (historical score 102). The six-rival old-vs-new diagnostic is not a release gate. Local 33-panel masked-X exact-score SIMD optimization merged PR #392, no changed science objective. All old frozen 4,634 results and hash manifest protected, PX ten added source-only adapters remain NONQUALIFYING without built images, original 32GiB/8GiB/one-worker PX policy unchanged; P1 synthetic still after true P0. Full [new P0 factual report](p0-full198-prospective-status-20261123.md).

## Hard order of work

| Priority | Action | Antonina | Start condition | Done means |
| --- | --- | --- | --- | --- |
| **P0 now** | Make Ivanka-controlled physical-198 numerical checks pass with all available competitors; fix R042 without losing the IVA win | [P0](https://github.com/ottojung/ivanka/issues?q=R042), Antonina Fz2R6jPtA0dzrkMgVuxD0f-solomon | Immediate | Source-attested strict all-r weighted covered alignment dominance against each original rival, complete-row RAM rules; no alignment floor; distinguish numerical pass from completeness |
| **P1 after P0** | Fix synthetic-464 ≥15%-abundant-truth and combined-score accuracy, and preventable Ivanka failures | Antonina jshCHOLY4i9mLYkjfdFyPv-cervical and T2y9Fb0AoUMQ7m9Xep89s0-emergency | P0 Ivanka-controlled candidate stable and independently tested | All 464 cases have one 17-tool admission witness meeting both thresholds for every truth; strict all-r unweighted covered alignment dominance against six rivals, complete-row RAM rules; Ivanka >=90% of best original rival combined covered C per sample |
| **PX parallel** | Integrate, pin and benchmark exactly 10 extra assemblers, as **experimental, nonqualifying** | Antonina V9roZ0y80gjXs7WrOCgNbH-moral | May start alongside P0/P1, bounded by disk/CPU admission and no interference | All ten named tools have honest source-pinned adapter/image attempt and at least a physical and synthetic pilot, or a documented concrete infeasibility; no automatic admission to original seven-way gate |
| **Parallel diagnostic remap (added November 26)** | Benchmark ordinary reference-based MiCall remap on both cohorts; compare all applicable public metrics, outside private qualification | Antonina RkRqnfTardxTOd6hkMiM65-mustered; [Intent 017](../intents/017-reference-based-remap-comparator.md) | Source, evidence and shared admission verified; no displacement of P0/P1 or PX | Honest reference-based results for 198 + 464 cases, neutral public comparisons, explicit N/A metrics, private acceptance invariance |
| **P2 after P0/P1** | Improve physical-198 diagnostic metrics, especially exact-coverage breadth and uncovered-base counts | Antonina JMCkOBUsChiTrgkuFnvKLF-looking | P0/P1 core numerical work stable; read-only baseline may run immediately | Measured, source-pinned Pareto improvement, no regression to primary physical/synthetic requirements, no fake depth or phase |
| **P3 last** | Address genuine failures of original other assemblers | Antonina sLZHpthPngZe2pXb0cYae1-entering | P0, P1 and P2 completed | Prospective, independently versioned fair reliability study; no modifications to frozen MiCall or original seven images, no silent requalification |

The order is normative even when some earlier Antonina issue descriptions contain conflicting historical requests. Progress is allowed and acknowledged within each phase, without falsely declaring the full gate passed.

**Logical qualification dependency:** the original strict seven-way gate requires a valid result from *every* of the seven programs on every required case. The current frozen cohort contains genuine comparator failures, which prevent full seven-way qualification even if P0 and P1 improve Ivanka. Their remediation is intentionally P3. Until P3, report **Ivanka numerical checks pass/fail on paired valid evidence** separately from **full seven-way gate fails due to incomplete/failed competitor evidence**; do not weaken the latter gate.

**P0 evidence update (November 22, 2026):** A prospective Rust variant emitting only Ivanka's strongly read-supported 324-base R042 contig still failed (final MiCall 306-base selection; 102 vs required 161.1). That negative result does **not** establish universal impossibility of an Ivanka-only correction: SPAdes contributes *zero* native contigs and obtains score 179 with the same two downstream-injected G2P contigs; Velvet contributes 68 native contigs and also obtains 179. The native-output context affects or correlates with the downstream selection; causation must be isolated without using evaluator scores or references as assembler inputs. Read the [bounded P0 native-contig-context investigation](p0-r042-downstream-output-context-20261122.md) before delegating another candidate. Do not merge the failed earlier R042 heuristics. P3 rival repairs remain last and frozen MiCall remains immutable.

**P0 measured progress (November 22, 2026):** The general native/G2P duplicate-contig defect is addressed prospectively in *draft*, separately versioned [MiCall PR #22](https://github.com/ottojung/MiCall/pull/22). The initial 17 source-affected, independently timed physical results all meet the provisional historical 90% floors, including genuine score regressions; R042 independently improves 102→179. The [source-attested P0 status, remaining runtime/strict-Ψ work and the separate 24 GiB P0 versus 32 GiB/8 GiB PX admission policies](p0-prospective-physical-boundary-20261122.md) must be consulted before declaring physical success or launching more jobs. This does **not** make the full seven-way gate pass, does not modify frozen historical results, and does not advance comparator-failure repairs out of P3.

**P0 resource interruption and safe resumption (November 22, 18:24 UTC):** The original 128 source-affected physical cases reached 101 ordinary successful prospective executions plus three separate certified controls. The last completed independent 33-reference posthoc audit covers 98 ordinary cases, **98/98 provisional ≥90% historical-compared score floors** (4 improved, 7 regressed, 87 tied), not a future-version all-r or seven-way pass. One subsequent case was interrupted by a **24 GiB disk watchdog** during remap, misclassified by the old wrapper as scientific failure; its complete partial scratch and original signed failure receipt were preserved losslessly with file-by-file SHA. Rebuildable compiler caches and archival duplication were reclaimed without touching source or historical data. P0-only disk reservation increased to **max(512 MiB, 128× input)**, controller and deferred 70 unique-case runtime runner source-sha-pinned, with PX's **32 GiB free + 8 GiB TOTAL incremental** cap strictly unchanged. The supervised P0 process was safely restarted on the unfinished sample at 18:23 UTC; it must still pass true execution and scoring. See [the disk incident and complete audit receipts](p0-disk-safety-recovery-20261122.md) and [the updated P0 qualification plan](p0-prospective-physical-boundary-20261122.md). Every original successful case is reused; no full P0/P1/PX scientific success is implied.

## Baseline and goals

- Physical cohort: Ivanka **198/198** success and IVA **198/198** success; all samples meet ≥90% of IVA; strict all-real-r≥0 signed-power Ψ for alignment and runtime both pass (mean **+3.5858586 alignment points** and **80.8999858 seconds saved**). One extra physical case, anonymized R042, scores **102 vs best 179**, below 90% of the best competitor. Do not regress any existing physical pass.
- Synthetic: Ivanka **448/464** success, with **16** low-depth failures shared by all seven; among **364** cases where all seven succeed, **47** fall below the combined-score 90% floor and **68** below an individual abundant-truth floor (76 per-truth comparisons).
- All primary cases are compared using the already frozen MiCall output methodology. Never use truth, evaluator references or scored outputs to select or rank assembler contigs; source-blind read evidence only.
- Budget: **2400 seconds** and **4,000,000,000 bytes sampled RSS** per new invocation. Sampled RSS is not a proven kernel-enforced hard cap. Run later candidates in new distinct artifact/image namespaces. Do not recompute original comparator executions.

## Additional 10 candidate assemblers — nonqualifying

The source-pinned [machine-readable registry](../../benchmarks/assembler_bench/exploratory_candidates.json) enumerates exactly these distinct tools, their original source repositories, and ten verified upstream **source commits without built images**. The list is not evidence that any are installed, built, benchmarked or approved:

1. [SKESA](https://github.com/ncbi/SKESA)
2. [IDBA-UD](https://github.com/loneknightpy/idba)
3. [Minia](https://github.com/GATB/minia)
4. [Ray](https://github.com/sebhtml/ray)
5. [Unicycler (short-read-only)](https://github.com/rrwick/Unicycler)
6. [Tadpole / BBTools](https://github.com/bbushnell/BBTools)
7. [SOAPdenovo2](https://github.com/aquaskyline/SOAPdenovo2) — **source-only, high-risk 4 GB memory feasibility**
8. [Fermi-lite](https://github.com/lh3/fermi-lite) — **source-only, requires faithful unitig FASTQ→FASTA conversion**
9. [PenguiN / plass](https://github.com/soedinglab/plass)
10. [SAVAGE (de novo mode only)](https://github.com/HaploConduct/HaploConduct)

**Source-license correction (November 22):** Original candidates VICUNA and PEHaplo remain in the registry's preserved source-blocker history, but neither had an auditable distributable image path at its pinned revision. Their two **source-only** active slots now hold license-verified SOAPdenovo2 and Fermi-lite. See the [pinned source evidence and exact remaining engineering limitations](px-licensed-source-replacements-20261122.md). This is a candidate-roster correction, **not** two extra built or piloted assemblers. SOAPdenovo2's upstream stated 5 GB generic minimum may be incompatible with our strict 4 GB bound; it must fail closed if so. Source pins/images/experimental status are kept separate.

**Source-adapter build repair (November 22):** An independent pinned-commit audit found impossible whole-clinical-tree equality guards in seven existing fork adapter branches and malformed Dockerfile variable expansions in six; these were repaired with allowed-path checks and **8/8 focused tests on each repaired branch**. The eighth branch already had an appropriate guard. Their exact source-only fork SHA-40s are now recorded *separately* from the upstream tool source commits in the registry; see [the forensic repair and evidence requirements](px-dedicated-branch-guards-20261122.md). No new tool image or benchmark pilot is certified. The 32 GiB free-space / 8 GiB incremental budget remains unchanged and currently prevents builds.

**Ten source adapters now committed (November 22):** All ten proposed, source-licensed nonqualifying assemblers now have their own verified `ottojung/MiCall` source-only branches and independent upstream source pins, including the Fermi-lite and SOAPdenovo2 replacement branches. Source-only tests pass (Fermi-lite 24, SOAPdenovo2 12). This satisfies only the **source-integration prerequisite**, **not** the PX benchmark completion criterion: no new native binaries, OCI images, genuine physical/synthetic pilots, or full ten-way measurements are certified. The existing 32 GiB minimum free shared disk, 8 GiB total incremental storage, 40-minute/4GB process observation and one-worker PX gates **remain hard-blocking**. See the [up-to-date source and native-hash evidence](px-dedicated-branch-guards-20261122.md). No early addition to the seven qualifying assemblers, no recomputation of frozen 4,634 runs, no P1/P2/P3 precedence change.

For each: verify license/dependencies and reference-blind mode; pin a full source commit or immutable release source, native binary SHA and separate reproducible OCI digest; introduce a separate dedicated fork branch under ottojung/MiCall with adapter-only integration, without modifying its frozen common clinical code or the seven original images; run 1 real + 1 synthetic paired FASTQ canary with source-verified MiCall outputs, truthful failures, exact metrics and timing. Grow coverage gradually only if resources allow. All added programs are **separate experimental observations** and are excluded from the original seven-way qualification, all qualifying ranks and the formal pass denominator. New membership requires an explicit future founder decision and new separately versioned qualification definition.

### Exploratory disk and execution admission

**Before any substantial experimental job**, create an independently testable admission and continuous stop mechanism:

- **Isolated Podman store (verified 2026-11-21):** use source-controlled /workspace/ivanka-exploratory-ten-20261121/storage.conf, whose graphroot/runroot are only under /workspace/ivanka-exploratory-podman-20261121; never reuse the frozen seven-image Podman store. The current separate project root is /workspace/ivanka-exploratory-ten-20261121, with immutable initial store-baseline receipt budget-baseline.json (SHA256 e482773a20157b8585783bd6c3a9f3c5f351470805474d94c361454e47e28698). One 1 GiB admission smoke passed with 46,534,176,768 B free and negligible new storage. A pilot still requires a correctly enforced reservation and **continuous** disk watchdog; a successful admission check alone is not permission to launch.


- **No project-specific maximum incremental disk footprint (updated November 24, 2026)** across the 10-tool exploration: real OCI layers, cached images, outputs, logs and live scratch are still measured fail-closed and reserved per arm, but no invented project cap is enforced. Existing original source FASTQs should be shared read-only, not duplicated into ten scratch trees. Keep **at least 32 GiB free** on the shared /workspace filesystem, with enough extra reservation to complete the next bounded job; otherwise **pause without deleting irreplaceable data**.
- **At most one extra explorer worker**, each bounded by 2400s and 4GB observed RSS, and yield to the P0/P1 work and other projects. Require an operator-visible verified admission receipt and bounded allocation before dispatch. A monitoring-only disk check is not a true kernel hard quota: launchers need enforceable reservation/stop controls and fail closed if they cannot account for OCI/shared-store growth.
- Keep independently hashed, immutable small final outputs, consensus metrics, outcomes, source proofs and failure receipts. Delete only **provably disposable exploration scratch** after its outcome has been published and all hashes verified. Preserve every frozen benchmark artifact and unrelated projects (including qai-repo), no workspace-wide purges.
- Do **not** launch all ten full 198+464 cohorts unless the demonstrated disk policy and durable storage provision support it. Partially completed exploration is published explicitly as partial; do not assert the ten-tool trial is complete just because pilot runs exist.

### Supervised pilot/build execution

The experimental launcher at \`benchmarks/assembler_bench/exploratory_runtime/cli.py\` admits only **registered, nonqualifying** projects against the verified baseline and dedicated Podman configuration. It requires a global exclusive worker lock and a 1–4 GiB explicit preflight reservation, records SHA256-hashed local logs and terminal outcomes, and polls every second for accumulated project+OCI storage, free shared disk space, sampled process-group RSS and 2400-second runtime. It stops its *own* process group on any exceeded or unreadable measurement. A separate source-pinned candidate may be built only in \`--mode build\`; a paired-read pilot \`--mode pilot\` requires independently audited *image-pinned* status. Parent PX must maintain that promotion; the ten source-pinned entries are not yet pilot-eligible.

For example, a future approved source-pinned image build is invoked **only by its responsible worker** with an appropriate separately attested build command:

~~~sh
PYTHONPATH=benchmarks python -m assembler_bench.exploratory_runtime.cli \
  --registry benchmarks/assembler_bench/exploratory_candidates.json \
  --baseline /workspace/ivanka-exploratory-ten-20261121/budget-baseline.json \
  --tool skesa --mode build --reserve-bytes 1073741824 \
  -- podman build --file /path/to/source-pinned/Containerfile \
      --tag localhost/ivanka-exploratory-skesa:<exact-source-revision> \
      /path/to/source-pinned/context
~~~

This is a command **template, not evidence that such an image or branch has been built**; the builder must first verify the exact source, tool CLI, license and committed MiCall adapter, then confirm the image uses the dedicated store from the launcher environment. Do not use detached container modes. The sample's source inputs, opaque paths and private sequencing identities must remain private.

**Limit of enforcement:** this is a conservative user-space polling watchdog with a 1 GiB emergency margin, **not** a kernel hard filesystem quota, per-container hard memory enforcement, or a guarantee against subsecond multi-GiB write bursts, malicious child detachment or storage outside the dedicated roots. Prior to running larger cohorts, the operator must independently verify that all writes are rooted inside the monitored directories and available disk remains safely above 32 GiB. If these conditions cannot be demonstrated, stop at pilots, disclose the blocker, and provision quota-backed storage rather than risk the frozen results or other users.

## Physical diagnostic objectives (after primary gates)

Record both exact-coverage tracks (whole-read placements and internal positions after excluding 70 bases at each read end) on the same pinned final-MAX consensus target. Compare zero-covered fraction, longest exact-uncovered stretch, true breadth ≥1/3/10/100, quantiles, approximate depth separately from exact support, mean/total read depth, CIGAR soft-clipped bases/events, concordance, and resource metrics. Missing exact-consensus targets remain unavailable with reasons, **not zero**.

Treat these as *secondary, assembler-neutral Pareto objectives*, not extra hidden qualification gates. Maximizing raw exact-coverage counts alone is not always meaningful because repeated placements can inflate counts and lose distinct biological support; avoid duplicated molecules and contradicted recombinant phase. Require read-derived consistency and preserve the 198 physical qualification and synthetic abundant-truth checks.

## Evidence and governance

- Frozen image-manifest SHA256: 9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f.
- Original source-attested public report: [Assembler Bench](https://ottojung.github.io/ivanka/bench/).
- Canonical board parent: gnH53PTanvp2DIpZ40ibNj-advised. The above five named issues supersede ordering text in historical tasks.
- Existing source-blindness, complete data/provenance, original-score methodology, upstream MiCall immutability, and all-r Ψ rules remain unchanged.
