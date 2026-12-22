# Ivanka's cumulative, binding intents

> Current objective definitions: [qualification algebra](../qualifications.md) and [benchmark specification](../benchmark-specification.md); ordering: [work plan](../bench/ordered-work-20261121.md). Intent 021 records historical qualification definitions and evidence; it is not a current milestone or tag requirement. Older priority and gate descriptions below are historical where inconsistent.


**These requirements are conjunctive except where a later founder decision explicitly supersedes an earlier requirement.** Intent 018 supersedes free-space admission thresholds, and Intent 023 supersedes adversarial internal coordination requirements. Numerical objectives and work scheduling are defined by the current algebra and graph linked above. P0 and P1 are separate alignment checks on one coherent candidate, P2 adds pooled RAM, P3 adds retired instructions, P4 adds diagnostics, and P5 resolves evidence independently after PX. Admission requires one witness among 17 assemblers with at least 90% length and 50% similarity for each generating truth. Historical criteria and results remain immutable, not current gates.

| Intent | Binding requirement | Status |
|---|---|---|
| [001 — Rust-only production execution](001-rust-only-execution.md) | The entire read-to-FASTA implementation is Rust; MiCall directly invokes its binary | Implemented in native alpha.3; 198 gate passed, expanded pending |
| [002 — unconfigured, identical invocation](002-default-invocation-parity.md) | Empty child environment, three required read/output arguments plus optional same-sample read-derived G2P `--seeds`, built-in defaults, same MiCall execution during benchmarks | Verified on native alpha.3 with original 198; expanded pending |
| [003 — reference blindness and evidence](003-reference-blindness.md) | No known/reference-derived genomes, reference panel, or scoring feedback influence assembly or contig selection | Binding now; continue enforcing |
| [004 — numerical benchmark objective](004-dominant-sequence.md) | Maximize source-attested MiCall benchmark scores; synthetic evaluation scores every generating truth at ≥15% abundance, without a contig-count mandate | Binding now; quantitative |
| [005 — authentic 198-sample qualification](005-physical-198-qualification.md) | Historical IVA gate; current P0 uses weighted physical alignment against all six rivals | **PASS for tested native v0.1.0-alpha.4** on 198/198; expanded seven-way remains NOT PASSED |
| [006 — expanded seven-assembler qualification](006-expanded-qualification.md) | 198 original real + 464 diverse synthetic samples; current algebra and graph define alignment, resource and diagnostic qualifications | **Required now for completion/release; not yet passed** |
| [007 — independent Assembler Bench](007-assembler-bench.md) | General-purpose, cohort-driven assembler comparison application; no project-specific acceptance vocabulary in the website, each cohort defines its own assembler roster | Published at `/bench/`; remove legacy project-centric presentation and deploy cohort-driven rosters |
| [008 — source-pinned viral truth](008-hxb2-synthetic-truth.md) | HXB2/recombinant HIV plus four source-pinned mutated HCV/HIV and HCV/V3 families, each with ≤5% untargeted mutations | **464-case source model implemented; expanded gate pending** |
| [009 — assembler-neutral framework](009-neutral-metrics-and-pairwise-dominance.md) | General comparison contract for any tool in a cohort; no privileged Ivanka baseline or separate experiment class; delegates metrics to 012–015 | **Binding; current public UI still needs migration** |
| [010 — cfe-lab/MiCall read-only](010-upstream-micall-read-only.md) | Never push anything or create/modify PRs on `cfe-lab/MiCall`; allow fetch/read only, guard all push/PR destinations | **Binding immediately** |
| [011 — fork MiCall provenance and immutable base](011-ottojung-micall-fork-provenance.md) | Seven source-pinned fork integrations share an **unmodifiable** MiCall base; bugs are reported, never fixed in MiCall | **Binding; no baseline changes permitted** |
| [012 — comprehensive assembler diagnostics](012-assembler-diagnostic-metrics.md) | Final MiCall quality, depth/read-support, mapping, contig structure, runtime/resources, errors, provenance and comparable missingness for every tool | **Required; full publication incomplete** |
| [013 — SAM/CIGAR soft clipping](013-alignment-soft-clipping.md) | Clipped reads, events, bases, left/right clips, counts and densities; distinct from `nuc.csv` clips | **Required; all-tool capture/public presentation incomplete** |
| [014 — exact read coverage](014-exact-read-coverage.md) | Two distinct per-base exact-read-match coverage tracks, full-span and 70-base-end-trimmed; distributions, zero breadth and provenance | **Required; current sidecars expose only full-span counts** |
| [015 — directed all-pairs Ψ](015-pairwise-psi-dominance.md) | Proof-backed all-r alignment/runtime/joint dominance matrix with incomplete, disproven, unresolved and self states | Public matrix available with incomplete/failure states; full seven-way proof cannot pass given genuine terminal failures |
| [016 — dedicated assembler branches and images](016-dedicated-assembler-branches-and-containers.md) | One dedicated fork branch, tool-only image and unique digest per assembler with identical MiCall baseline and exact-commit provenance | **Seven dedicated remote branches and separately built images verified; first seven-way MiCall smoke passed; full expanded gate pending** |
| [017 — reference-based MiCall remap](017-reference-based-remap-comparator.md) | Add ordinary reference-based reconstruction to both cohorts as a diagnostic comparison method, without any private acceptance effect | **Binding; execution and publication pending** |

| [018 — no free-space admission](018-no-free-space-admission.md) | No available-space checks or thresholds may gate benchmark execution or builds; independent cleanup and actual I/O error handling remain | **Binding immediately; remove all runtime and admission checks** |

| [019 — exactly two fast CI jobs](019-two-fast-ci-jobs.md) | Rust and Python only; each strictly under 60 seconds on hosted CI, including setup, lint and tests | **Binding; two-job structure implemented; latest hosted main runs are under 60s (Python 42–45s, Rust 14–16s) after the uv-based dependency install, and the unchanged canonical Python tests now run across worker processes inside the single Python job; a hard reliability bound remains a founder acceptance decision** |
| [020 — minimal canonical test suites](020-minimal-canonical-test-suites.md) | All necessary tests in their canonical repository suites, no out-of-suite tests or redundant slow work | **Binding; canonical suites implemented, redundant slow work being removed, out-of-suite tests being placed** |

| [021 — alignment and RAM qualification](021-alignment-ram-qualification.md) | Historical alignment and RAM definitions; current predicates in qualification algebra | **Historical numerical definitions; superseded where inconsistent with current algebra** |

| [022 — opt-in benchmark artifact retention](022-opt-in-benchmark-artifact-retention.md) | Explicit per-arm allowlist, sealed metric evidence, standalone historical cleanup | **Binding; no generic file extension retention** |

| [023 — cooperative benchmark development](023-cooperative-benchmark-development.md) | Assume honest agents and benchmark optimizers; simple shared coordination and scientific provenance, no adversarial internal security machinery | **Binding immediately** |

| [024 — reconstructable synthetic cohort](024-reconstructable-synthetic-cohort.md) | Every synthetic case must have an admission witness among the assemblers other than Ivanka; cases without one are replaced by versioned cases that have one | **Binding immediately** |

| [025 — attempt, rerun and counting procedure](025-attempt-rerun-and-counting-procedure.md) | One counted run per arm; harness faults are reissued on the same terms (at most five grants), measured outcomes and proven assembler failures stand, lost evidence reruns once, exact budgets stay fixed | **Binding immediately; agents apply it without case-by-case founder questions** |
| [026 — release certificate and evidence-adapter check](026-release-certificate.md) | `authenticated_adapter_ready` and `current_full_certificate_verified` are established only by passing `benchmarks.release_certificate` reports; the certificate binds a signed tag, its measured source and image, the snapshot, the evidence bundle and a work-graph result with every Beta Release prerequisite done | **Binding; adds no qualification** |
| [027 — production readiness](027-production-readiness.md) | Production readiness means Ivanka replaces IVA in MiCall on real samples; milestones in order: output-locking tests, blind test data, realistic reads and coverage, a simpler model-based core, formal complexity bounds; work-graph nodes ProductionMilestones, ProductionIntegration and Production Release | **Binding; adds no qualification yet** |

## Rules for changes and claims

- **Score the right output.** The biological reconstruction target is
  MiCall's **covered final MAX sequences** for physical and single-truth synthetic cases, and exclusive raw contig alignment for multi-truth synthetic cases. Every generating truth at ≥15% counts toward the synthetic score. No extra contig-count gate. Ivanka may validly emit no contigs,
  but MiCall's mandatory end-to-end gates must still pass.
- **Apply explicit supersession.** The current qualification algebra supersedes historical numerical checks, including those in Intent 021 where inconsistent. A Rust-only
  rewrite must still satisfy scientific reference blindness and the numerical
  conditions. Architectural compliance alone is not a numerical pass.
- **Distinguish evidence from intent.** The old alpha.2 passing image
  used a Python wrapper and cannot establish 001/002. The tagged
  Rust-only alpha.3 and later **v0.1.0-alpha.4** each have independently
  recorded original 198-case results; the latter source-attested 662-case
  evaluation preserves **198/198 native physical Ivanka successes and strict
  all-r Ψ PASS against IVA**, but still fails full expanded qualification.
  Each tagged version and its evidence remains immutable.
- **No benchmark leakage.** Real-data tuning does not constitute independent
  held-out validation. Preserve provenance and report negative results.
- **Benchmark infrastructure is also a requirement.** The canonical
  comparison must be reproducible through Assembler Bench and openly
  reviewable under the deployed `/bench/` GitHub Pages route; an
  unpublished local CSV/JSON report is not sufficient.
- **No grandfathering synthetic truth.** A historical run on arbitrary
  random genomes is diagnostic evidence, **not a qualifying cohort**
  under Intent 008. A replacement source-pinned mixed-virus cohort must be generated
  and independently validated before use in the strict expanded gate.
- **Never mutate MiCall in the benchmark, including the fork.**
  The MiCall clinical base and its seven pinned integration images are
  frozen without exception; do not fix even known MiCall bugs, rebuild
  patched images or silently swap commits. Upstream `cfe-lab/MiCall`
  additionally remains strictly read-only. The fork is the source of
  the *existing* pinned integrations, not permission to change them.
  See the [binding base policy](../bench/frozen-micall-base.md).
- **MiCall images must originate from the fork.** Build from
  exact committed `ottojung/MiCall` revisions, not ad hoc runtime
  patching; the public Bench must link to precise fork commits.
- **Metric contracts are independent and cumulative.** Intent 009 now
  covers the tool-neutral interface; 012 covers general diagnostics,
  013 CIGAR clipping, 014 exact perfect-read coverage and 015 directed
  signed-power Ψ dominance. No requirement was removed by splitting
  the old combined document; all four specialized measurements/visuals
  are mandatory for the public Bench.
- **Keep existing contributor safeguards.** The timeless-comment rule,
  50 nonblank noncomment Rust lines per file, at most 10 entries per Rust
  directory, sibling-only imports, default rustfmt, stricter CI lints,
  AGPLv3 license, read-pair provenance and unmodified source data remain
  in force as specified in [AGENTS.md](../../AGENTS.md) and the
  [testing procedure](../testing-improvement-procedure.md).

The authoritative technical procedures remain
[the assembly objective](../assembly-objective.md),
[the physical benchmark procedure](../testing-improvement-procedure.md),
and [the expanded benchmark](../../benchmarks/expanded/README.md).
The public benchmark site requirement is specified independently in
[Intent 007](007-assembler-bench.md).
