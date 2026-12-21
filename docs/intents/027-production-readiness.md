# Intent 027 — Production readiness and its milestones

Founder instructions, December 21, 2026 UTC:

> now let's please think about other long term milestones for Ivanka.

> ok let's sum up what milestones we need to add and think about how do we
> need to continue the development. the end goal now should be production
> readiness.

> alright. let's encode these choices into the docs.

> and yes, production readiness means Ivanka replaces IVA in MiCall on real
> samples.

Release `v0.1.0-beta.1` completed the work graph's former `Release` node,
now named `Beta Release`. This intent records the next goal and the
milestones the founder chose for it. It adds no qualification, threshold or
numerical objective, and it changes no existing check.

## Goal

**Production readiness means Ivanka replaces IVA in MiCall on real
samples.** The `Production Release` node of the
[work graph](../../benchmarks/workplan.py) stands for this goal.

## Milestones

1. **Output-locking tests.** Before any refactoring of the assembler, add
   many tests that try to prove unchanged semantics: they break on any
   semantic change to the assembler's output.
2. **Blind test data.** The current inputs are known, so tuning on them
   risks overfitting. A hidden benchmark source: a remote service accepts an
   uploaded podman image, runs it in a jailed sandbox (for example with no
   internet access) on secret FASTQ files, and returns only benchmark metrics
   (for example alignment scores, RAM usage and run time), never aligned
   sequences or other outputs. The founder does the remote setup, including
   getting the secret FASTQ files.
3. **Realistic reads and coverage.** A new read simulator with 2x250 and
   2x300 reads, indel errors and real contamination, plus within-patient
   diversity and HCV genotype 1b to 6 and HLA-B cases that match the real
   samples. This also covers low depth: at 13x coverage Ivanka gives an
   empty output today.
4. **Simpler, model-based core.** Today every assembly decision is a count
   or ratio cutoff, spread over about 20 reshaping stages. A graph or
   likelihood model replaces them. The output-locking tests of milestone 1
   come first; the refactoring starts only after them.
5. **Formal complexity argument.** A formal argument for Ivanka's time and
   space complexity: tight upper bounds on the worst-case run time and the
   worst-case space. A model-based core makes these bounds much easier to
   prove, so the two milestones fit together.

## Order

The founder asked to encode this order:

1. Output-locking tests first. They guard every later change.
2. Blind test setup in parallel, since part of it waits on the founder. Its
   scoring rule is locked before the first blind run.
3. Realistic reads next, which widens the benchmark before more tuning on
   the current 662 cases, and fixes low depth.
4. Simpler core, measured against the locked tests, the wider benchmark and
   the blind test.
5. Complexity bounds last, written against the new core.

## Considered and not adopted

- **Penalizing wrong sequence: rejected.** The penalty already exists as
  increased run time: more sequence means more downstream MiCall work.
- **Noise-aware resource checks: rejected.** Average run times should still
  be fine.
- **Keeping close strains apart (phasing very close mixtures): not
  adopted.** The founder is not sure what it means in practice or how to
  test it. It stays open until the founder decides.

## Work graph

Three nodes follow from this intent:

- `ProductionMilestones` points to this intent and is done once every
  milestone above is done. Each milestone is its own node, in the order
  above: `OutputLocking` (fact `output_locking_complete`), `BlindTest`
  (`blind_test_ready`) and `RealisticCohort` (`realistic_cohort_complete`)
  can be worked at once; `ModelCore` (`model_core_complete`) depends on all
  three; `ComplexityBounds` (`complexity_bounds_complete`) depends on
  `ModelCore`.
- `ProductionIntegration` depends on `ProductionMilestones`. It requires
  properly integrating the results of the milestones into
  `benchmarks/workplan.py`: replacing the fact placeholders of this intent
  with checks on the new evidence (the output-locking tests, the blind test
  metrics, the realistic cohort and the new core). Its fact is
  `production_workplan_integrated`.
- `Production Release` is the outcome of `ProductionIntegration` and depends
  on it. It also depends on `Beta Release`, so the beta release must stay
  done (founder decision, December 21, 2026 UTC: "Add it"). Its fact
  `production_release_verified` holds when Ivanka replaces IVA in MiCall on
  real samples. The integration work defines how that is checked.

Blind scoring rule (founder decision, 2026-12-21 21:47 UTC): "for the
hidden inputs, the requirements should be the same as with open inputs."
Each hidden sample is scored as a physical sample under the open
benchmark's qualification catalogue and Intent 025 procedure, against the
same six rivals; checks that need known truth do not apply.
[docs/bench/blind-test.md](../bench/blind-test.md) holds the locked rule.

This intent defines no threshold or acceptance number beyond the founder's
words above.
