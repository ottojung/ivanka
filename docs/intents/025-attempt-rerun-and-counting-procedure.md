# Intent 025 — Attempt, rerun and counting procedure

Founder instruction, December 18, 2026 UTC:

> don't ask me these questions. instead let's make sure that the decision
> procedure is well specified.

This intent turns the founder's case-by-case decisions of December 12–18
(recorded in [AGENTS.md](../../AGENTS.md)) into one procedure. Agents apply it
themselves, for the candidate and for every rival, without asking. Only a case
the procedure does not decide goes to the founder, and that decision then
extends this text.

## Terms

- **Arm:** one assembler image on one benchmark row and one exact input
  (for an intent 024 replacement, the adopted input variant).
- **Grant:** one single-issuance run slot for an arm. Every grant is kept
  as history; none is deleted or reinterpreted.
- **Outcome class** of one grant, decided from that grant's own retained
  records (its ledger row, guard record, terminal seal, kernel accounting),
  never from a log line alone and never from what someone says about it:
  1. **Measured.** A sealed terminal success. Values outside a limit (for
     example peak RAM above the P2 limit) are measured values, not failures.
  2. **Assembler failure.** A sealed failure caused by the assembler under
     the fixed contract: non-zero exit, the contract wall-time limit, or the
     4 GB memory limit shown by the arm itself (the kernel's cgroup OOM kill
     at 4,000,000,000 bytes, or the shared guard's observed whole-tree RSS
     above it).
  3. **Harness fault.** No trustworthy measurement because the measuring
     infrastructure failed: refused for capacity after the grant, a peer's
     stale heartbeat or other fail-closed gate before launch, lost watchdog,
     container identity or timing, unverified teardown, a restart or outage
     that stopped the arm before it sealed an outcome, or any failure whose
     records do not show the assembler caused it. A container killed by
     SIGKILL (exit 137) whose own complete kernel accounting shows no
     out-of-memory kill is such a failure: something outside the assembler
     stopped it. So is a run stopped at the wall-time limit whose own
     complete kernel accounting shows the machine starved it: processor time
     under a tenth of the limit, and the disk holding the run up (I/O
     pressure "full") for over a quarter of the limit. Both must hold; the
     rule is the same for Ivanka and every rival, and a run without complete
     kernel accounting keeps its count (2026-12-29 "Adopt the rule", for
     velvet H051: 113 s of processor time and 817 s held up by the disk under
     a 2,398 s limit).
  4. **Evidence lost.** A measured outcome or assembler failure whose
     retained evidence no longer lets a required metric be computed (whole
     root purged, or a seal that does not pin the table a metric needs).

## Rules

1. **One run counts.** Each arm has exactly one counted outcome, taken whole
   from one run: never a median, a best-of, or metrics mixed across runs
   (decision of 2026-12-16, "No, one run").
2. **Measured and assembler failures stand.** The first grant that ends
   measured or in an assembler failure is the counted outcome. It is not
   rerun to improve or remove it. An assembler failure resolves the arm's
   P5 execution obligation as `irreducible_assembler_failure`
   (2026-12-18 "Count caps, rerun rest").
3. **Harness faults are reissued.** A grant that ends in a harness fault
   counts for nothing. The arm is issued again on the same terms (same
   image, input, plan, limits and guard), and the next grant's outcome is
   classified the same way (2026-12-15 "Retry them", 2026-12-17 "Rerun
   them" for failed arms, 2026-12-18 "Count caps, rerun rest" and "Rerun
   them" for never-measured arms).
4. **Evidence lost is reissued once per loss.** An arm whose counted outcome
   lost its evidence runs once more on the same terms; that run's outcome,
   success or failure, replaces the old one whole (2026-12-17 "Rerun them",
   "Rerun the 12"). If that run ends in a harness fault, rule 3 applies to
   it. If that run's own outcome later loses its evidence too, that is a new
   loss and the arm runs once more again, still within rule 5's bound
   (2026-12-29 "Yes to both", for haploflow H181, whose rule-4 rerun's
   folder was purged after it counted).
5. **Bound.** An arm gets at most five grants in total. When the fifth ends
   in a harness fault, the arm has no counted outcome: P5 records it as
   `infrastructure_unavailable`, citing every grant, and the agent reports
   it once. No number is filled in. Only that assembler is left out on that
   sample: the other assemblers are still compared there, in P4 and every
   other check, and the arm's earlier numbers, even of a measured outcome
   whose evidence was lost, are not used. The same holds for Ivanka and every
   rival, and a harness fault is never counted as the assembler's failure
   (2026-12-29 "Only that assembler", for velvet H173: two successes whose
   folders were purged, then three grants stopped at start by the run
   guard). `UNAVAILABLE_ARMS` in `benchmarks/purged_reruns.py` pins each such
   arm and every grant; `benchmarks/work_infrastructure_unavailable.py`
   regenerates its P5 resolution.
6. **Exact budgets stay fixed.** A metric with an exact computation budget is
   computed at the primary budget and, if refused there, retried once at the
   existing larger limit, keeping the refusal in the proof. If both refuse,
   P5 resolves that metric as `not_applicable` through a reviewed roster;
   budgets are never raised to fit (2026-12-18 "Mark unavailable").
7. **Before every grant**, the launcher waits until every active peer lease
   heartbeats well inside its limit, and a lane that sees a fail-closed
   gate failure after a grant stops every lane until the cause is found, so
   an infrastructure fault costs at most one grant.
8. **Counting is pinned.** A later run counts in place of a published one
   only through the pinned counting tables (`COUNTED_ATTEMPTS`,
   `COUNTED_PURGED_RERUNS`); a run that is the arm's first published outcome
   counts directly. Any drift fails closed.

## Founder exceptions outside the procedure

These stay exactly as decided and do not generalize: R184's fresh arm and
R128's later success on image `66d6acfb…` (2026-12-12), and H404's single
rerun on image `5dd0d562…` (2026-12-18 "Rerun both"), a measured value that
rule 2 would otherwise keep. H017 in the same decision was a harness fault
and is consistent with rule 3.

Disk-caused wall-time stops (2026-12-31T21:35:37Z, Lemko: "keep the rule,
but make exception for this sample, or like make exceptions for samples where
we already know that the disk was the problem. Because I don't want to like
spend a lot of time figuring out where like for which cases the disk was the
problem versus not the disk."). The starved-run test of class 3 stays as
written. A run stopped at the wall-time limit runs once more, within rule 5's
bound of five grants, when it is already known that the disk caused the stop;
old stops are not searched for such cases. Each one is named here:

- **R038 of f6a9b22e** (image `820c6e7d…`, try 2, stopped 2026-12-31T21:07Z
  at the 2,398 s limit). The disk held the run up for 818 s (I/O pressure
  "full"), against 29 s for 1efc0e23's run, which passed in 794 s on the same
  Ivanka output (the contigs are byte-identical). The run used 1,701 s of
  processor time and 12.3 trillion instructions before the stop, against
  14.3 trillion for 1efc0e23's whole run. Its attempt folder was on the
  storage root's USB disk, which the campaign's other lanes kept 100% busy.
  Its fourth try (2026-12-31T22:25Z, on the fast disk, 529 s with 0.01 s of
  disk wait, the same contigs) counts: `COUNTED_ATTEMPTS` in
  `benchmarks/work_evidence.py` pins it in place of try 2.

## Tooling

`benchmarks/expanded/p1_sanctioned_retry.py` issues a further grant under
this intent only through `ivanka.p1.sanctioned-rerun-procedure-025.v1`, which
pins every matching grant and re-derives each prior grant's class from its
own records: a kept root must hold an unsealed fail-closed row, a root
stopped before its ledger, a controller error before the root was created
(the campaign's pinned summary row, and no outcome in the case's home), or a
sealed failure showing no assembler cause
(not the 4 GB limit, the wall-time limit, a kernel OOM kill or a non-zero
assembler exit; a SIGKILL or a wall-time stop that the seal's own complete
kernel accounting shows came from outside the assembler counts as no
assembler cause). A gone root is a harness fault when the arm's counted
outcome (after the pinned counting tables) is absent or a failure; a gone
root behind a counted success is evidence lost, reissued once for each loss
no earlier rerun answered (a rerun whose own kept root shows a harness fault
answers nothing). It refuses a
measured outcome, a proven assembler failure, and a sixth grant.
