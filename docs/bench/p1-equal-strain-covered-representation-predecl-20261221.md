# OUJ P1 covered-representation predeclaration (2026-12-21)

Owner: `agent-fLk90inJm049gfmSw2MSyg-charm`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Written
against `origin/main` `5b7cacd178a10a72e229b1110acaefb178a5e05a` (tree
`3d654ba88fa89b22ed1b2bfd5bad1437bf815f77`).

Binding documents read at that commit: the 2026-12-01 founder decision on
this issue, `AGENTS.md`, `docs/qualifications.md`,
`docs/intents/021-alignment-ram-qualification.md` and
`docs/bench/p1-fast-loop-priority-20261128.md`. P0 is not reopened, no RAM
is recovered or optimized, and no MiCall, frozen data, gate, roster, guard,
metric or default is changed by this document.

Status: **predeclaration only**. No normal P1 slot is admitted at write
time (section "Admission state"), so no arm was run. The request is
recorded, not minted or consumed.

## Review repair (2026-12-21, independent review of `ada47fa6`)

The independent review requested changes on one blocking point: the
all-16 exhaustive U >= 0.90 list omitted MEGAHIT-s014 (U 0.9116), and the
evidence line cited neither `equal_strains_all16.json` nor
`equal_strains_all_remainder.json`. This corrective commit, by
`agent-ePT36MNw3uw8xBSm5XCqwk-hound`, recomputes both exhaustive lists
from an independent re-run of the same preserved-evidence readback (all
112 equal-strain rows reproduce the preserved values exactly), adds the
missing arm and revises the overstated conclusion, cites the readback
files, and dispositions the review's precision notes in place. No numeric
decision threshold is changed and no rule is relaxed; the tandem test is
made exact with the admission aligner and explicit thresholds.

## Recovery first (verified, not rerun)

- The raw-axis equal-strain panel is NO-GO. Its signed results doc is
  `ouj-p1-equal-strain-s007s013-predecl-20261221` @ `80cfc8dd24b5c9f10621028c4ca4a5a5b3ac7bb8`
  (Otto-signed; `verify-otto-commit` OK; parent `9ef70b18` is the
  predeclaration commit). The evidence bundle is preserved at
  `/workspace/.janise-bin/52e6f38c4462986c/item/evidence/`; `sha256sum -c
  SHA256SUMS` is **153/153 OK**. It is not rerun here and H2 is **not**
  claimed to be refuted.
- The covered localization is already delivered on
  `ouj-p1-equal-strain-covered-localization-20261221` @ `46e81186` and
  `ouj-p1-covered-axis-20261221` @ `30758fd6`: the equal-strain covered
  loss is created at the frozen MiCall consensus/stitch stage by the
  one-consensus-per-seed-group representation, and region diversification
  is NO-GO in the preserved population. This predeclaration does not
  repeat those tests.

## New preserved-evidence readback (this run, read-only)

The unchanged publisher evaluator (`benchmarks/uncovered_scoring.py`,
sha256 `f8be0c8d...`) was applied to the preserved seven-way frozen-MiCall
run over the 464-case cohort. Views per arm: **L** = covered final MAX
(`conseq.csv`, depth cutoff 100), **U** = uncovered whole-seed MAX
(`conseq_all.csv`, cutoff 1, the current default, method
`micall_whole_seed_max_min_coverage_1_v1`), **R** = distinct HIV1 MAX
regions of at least 500 nt. Truth is opened only post hoc by the
evaluator.

- Equal strains s007/s009/s011/s012/s013, 34 measured arms (ABySS-s012
  has no final MAX row): L **0.6136-0.7999**, U **0.6161-0.9231**, R = 1 in
  every arm. Zero arms reach 0.90 in L; only Velvet-s011 reaches 0.90 in U
  (0.9231). Ivanka: L 0.6645 / 0.7459 / 0.7660 / 0.6945 / 0.7390, U 0.6856
  / 0.7728 / 0.7947 / 0.7095 / 0.7638.
- All 16 equal strains (111 measured arms; arm value = weakest qualifying
  truth, min over per-truth fractions): the only arms reaching 0.90 in L
  are Ivanka-s003 0.9210 and Ivanka-s010 0.9186. In U four arms reach
  0.90: Ivanka-s003 0.9771, Ivanka-s010 0.9776, Velvet-s011 0.9231 and
  MEGAHIT-s014 0.9116 (L 0.8917, R = 1). The two Ivanka arms are the
  tandem concatenations of the two haplotypes already extracted by
  `30758fd6`, so U rescues no Ivanka arm other than those artifacts;
  MEGAHIT-s014 shows that 0.90 in U is not a universal cap on equal
  strains for rivals either.
- Related mixtures, 21 arms: no Ivanka arm reaches 0.90 in either view
  (best Ivanka U 0.8490), while MEGAHIT minority_30pct-s010 reaches
  U 0.9676. U exceeds L in most arms (Ivanka complex_mixture-s000 0.4080
  -> 0.6006, minority_30pct-s010 0.4638 -> 0.8490). The covered depth
  cutoff therefore explains part of the related-mixture deficit, while
  for equal strains U stays essentially at L.
- Controls, Ivanka: clonal-s000/s011 and discordant_pairs-s000/s011
  L = 0.9265 / 0.9848 / 0.9265 / 0.9400, R = 1.
- Internal consistency: the earlier covered-axis exploration (`30758fd6`
  evidence) reported a weakest-truth L range of 0.6212-0.7634 over its own
  arm population. This readback's 34 severe equal-strain arms span
  0.6136-0.7999 (s007 0.6645, s013 0.7390): the ranges overlap but are not
  identical, the two populations are not demonstrated to be the same, and
  no exact reproduction is claimed.

Evidence: `covered_uncovered_readback.json` (84 arms),
`equal_strains_all16.json` (16 equal strains, 112 rows, 111 measured),
`equal_strains_all_remainder.json` (the 11-case remainder of that set) and
`related_mixture_covered.json` in this owner's evidence directory;
`SHA256SUMS` 17/17 OK. The review repair's independent re-run of the same
readback and its exhaustive-list recomputation are preserved at
`/tmp/opencode/ePT36MNw-ouj-p1-20261221/evidence/` (`REPAIR.md`).

## Question

At an exact admitted image:

1. Do the five severe equal strains show the representation cap in
   **both** final MAX views (M_L < 0.90 and M_U < 0.90) while
   `raw_multitruth_exclusive_alignment_v1` recovers both truths
   (M_raw >= 0.90) and R = 1?
2. Do related mixtures show a depth-cutoff effect (M_U - M_L >= 0.05)
   without reaching 0.90?
3. Does any arm produce R >= 2 or reach 0.90 in L or U?

## Exact case roster (12)

| case | role |
|---|---|
| equal_strains-s007, -s009, -s011, -s012, -s013 | primaries (severe covered failures) |
| clonal-s000, clonal-s011 | clonal controls |
| discordant_pairs-s000, discordant_pairs-s011 | phase-negative controls |
| complex_mixture-s000, complex_mixture-s003, minority_30pct-s010 | related mixtures (descriptive + regression guard) |

Roster digest, `sha256(json.dumps(roster, sort_keys=True))`:
`28a9079db48c5c9165420faf59b71a0b4a0dddc37cea4cfb4c954ebd0bf90911`.
Per-case digests, `sha256(json.dumps([case], sort_keys=True))`, are pinned
in the evidence `pins.json` (the runner's own per-arm binding).

## Arms

- **A0 (required)**: a retained admitted image built from source
  `49807814f0e7d64b72640804b0910b961ba22238`, which is an ancestor of
  `origin/main`, not the current tip; image identity
  `8b5167f1067fcf2af297bfd27d34a0798e45ecbfd39735405989c1e01e9d9542`,
  tag `v0.1.0-beta.1`, frozen MiCall base
  `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`.
- **A1 (optional)**: `3e163faa0dfb3506eb77628bca3cbd77833b9ba7`, the exact
  tip of the raw-axis NO-GO base merge. It is admitted only if the grant
  supplies an exact image plus portable postbuild receipt for it. No
  substitution of another tip is allowed after this commit.
- No source change, no default change, no MiCall change. A0-only is a valid
  execution of this predeclaration; it decides the cap baseline, not an
  A/B source improvement.

## Metrics (exact, per case and arm)

- `L` and `pL(t)`: `evaluate(...)["covered"]` from
  `benchmarks/uncovered_scoring.py` (origin
  `micall_final_max_abundant_truths_balanced_v2`).
- `U` and `pU(t)`: the same `evaluate(...)["uncovered"]` (origin
  `micall_final_uncovered_max_abundant_truths_balanced_v2`, method
  `micall_whole_seed_max_min_coverage_1_v1`).
- `raw` and `praw(t)`: `raw_multitruth_exclusive_alignment_v1` from
  `benchmarks/raw_multitruth_alignment.py` (sha256
  `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`)
  on the sealed `unstitched_contigs.fasta`.
- `R`: number of distinct HIV1 regions with a `conseq.csv` MAX row of at
  least 500 nt.
- `M_L = min_t pL(t)`, `M_U = min_t pU(t)`, `M_raw = min_t praw(t)` over
  the qualifying truths.

Module hashes are pinned in `pins.json` (`uncovered_consensus.py`
`97a397db...`, `expanded/score.py` `95aad29c...`,
`project_references.py` `1b01adad...`, `expanded/gate.py`
`7488940f...`).

## Controls and validity

On every arm: clonal-s000, clonal-s011, discordant_pairs-s000,
discordant_pairs-s011. The experiment is **valid** iff every control has
`M_L >= 0.90` and `R <= 1`; otherwise it is **VOID** (neither GO nor
NO-GO) because the control shows no specificity.

## Per-case classification

For each primary and arm, first matching rule wins:

1. `region-diversified`: R >= 2.
2. `tandem-artifact`: M_L >= 0.90 or M_U >= 0.90, and the substantive MAX
   row is a tandem concatenation of the two truths. Exact post-hoc test
   with the admission aligner (truth-global/semiglobal affine +1 match,
   -1 mismatch, -2 gap open, -1 gap extension, both orientations): each
   truth covers >= 90% of its length at >= 50% identity, the two
   truth-aligned intervals on the row are disjoint, and together they
   cover >= 90% of the row. The half-vs-half normalized alignment score is
   reported as a diagnostic, not a threshold: the disjoint full-length
   truth alignments already establish the head-to-tail recombinant. This
   is a directly contradicted recombinant, not a recovered haplotype
   (Intent 004).
3. `covered-recovered`: M_L >= 0.90.
4. `uncovered-recovered`: M_U >= 0.90 (depth-cutoff or metric effect).
5. `raw-deficit`: M_raw < 0.90.
6. `representation-capped`: M_raw >= 0.90, M_L < 0.90, M_U < 0.90, R = 1.
7. `mixed`: otherwise.

## Decision rule (fixed now, never relaxed after an outcome)

- VOID if the controls are invalid.
- **A1 A/B, only if A1 is admitted**: `GO-A1` iff at least one primary has
  `M_L(A1) - M_L(A0) >= +0.05`, no primary has
  `M_L(A1) < M_L(A0) - 0.01`, and no related mixture has
  `M_L(A1) < M_L(A0) - 0.01`. Otherwise `NO-GO-A1`.
- **Axis decision**, evaluated on A0 and, if admitted, A1:
  - any primary `region-diversified` -> **GO-DIVERSIFY** (mechanism
    extraction in a follow-up);
  - else any primary `covered-recovered` or `uncovered-recovered` ->
    **GO-METRIC** (report; no Rust-only lane follows);
  - else any primary `tandem-artifact` -> **TANDEM-ONLY** (NO-GO for a
    legitimate Rust-only covered lane; report the recombinant artifact);
  - else any primary `raw-deficit` -> **RAW-LANE** (route to the raw
    investigation, not the covered axis);
  - else all five primaries `representation-capped` -> **CONFIRM-CAP**
    (NO-GO for a Rust-only covered lane; the covered metric stays
    diagnostic);
  - else **MIXED** (report the exact per-case classes).
- Related mixtures are descriptive plus the A1 regression guard; they
  never flip a primary decision.

## Exact P1 slot request (recorded here, not minted)

Schema `ivanka.p1.operator-slot.v1`:

- owner: `agent-fLk90inJm049gfmSw2MSyg-charm`
- source_commit: `49807814f0e7d64b72640804b0910b961ba22238` (A0); A1
  `3e163faa0dfb3506eb77628bca3cbd77833b9ba7` only if separately admitted
- image: `8b5167f1067fcf2af297bfd27d34a0798e45ecbfd39735405989c1e01e9d9542`
  (A0 retained); the A1 image must be pinned by the coordinator
- cases_sha256:
  `28a9079db48c5c9165420faf59b71a0b4a0dddc37cea4cfb4c954ebd0bf90911`
- evidence_root:
  `/workspace/fLk90inJm049gfmSw2MSyg-charm-ouj-covered-20261221/evidence`
- expires_utc: bounded, suggest 72 h from issuance
- parallel_contract: `{"priority": 1,
  "budget_sha256": "8e88d2e46a187d7f31a25691bec56f5ef96dd315a94b637fb64d779e7e7423a1",
  "profile": {"memory_bytes": 4000000000, "threads": 10, "background": false}}`
- slot name: `ouj-covered-representation-fLk90inJ-20261221`
- campaign.json: the launcher's exact manifest for this roster, image,
  receipt and runner sha256, created at grant time.

**STOP request: none.** This experiment does not ask to interrupt any
active arm. The shared pool is live with other owners' grants; they must
finish naturally. If the coordinator decides a STOP is needed, it must be
owner-bound at
`/workspace/ivanka-p1-pilot-950fe331-20261126/p1-prospective.STOP`, with
the exact command and rollback pre-staged, and released immediately after.
No STOP exists at write time.

## Admission state at write time (evidence `pins.json`)

- 34 unexpired grants in the global ledger. **0** bind this owner, the
  12-case roster as a whole, or champion source `49807814`. Four bind
  `equal_strains-s009` under the concurrent T2y9 owner campaign
  (`dkcwj-*`, sources `b7a2ab64` / `b90afa62`); the others belong to
  other active campaigns.
- Shared budget: `core_slots=3`, `threads=10`, arm memory 4 GB, budget
  sha256 `8e88d2e4...`; one active P1 claim was observed at 08:24Z and a
  PX claim at 08:31Z. The pool is live.
- `maxloop/next` was `98c2fba8` at write time and may have advanced since;
  it is not an arm of this predeclaration. Neither it nor `3e163faa` has a
  portable plan under `benchmarks/expanded/release_portable_plans/` (six
  plans at `origin/main`, none named by either source; the exact
  repair-time read is in the repair evidence). No postbuild receipt for
  either source was supplied to this predeclaration. The champion image is
  the only admitted artifact relevant here.
- Therefore **no normal P1 slot is admitted for this experiment now**.
  Do not run it by hand, and do not mint a grant.

## Coordination

- The T2y9 equal-strain owner currently measures `equal_strains-s009` and
  other cases with the default-off augment feature. This predeclaration
  does not edit its branches, duplicate its arms or interrupt its grants;
  overlapping case IDs are reported, not claimed.
- The P1 fast loop is `13mh3jxJbwPnB2hIZ9JdZx-blush`.
- `maxloop/next` campaigns are owned by the automatic measuring loop; this
  predeclaration does not hand-run them.

## Preservation

The signed results doc branch `ouj-p1-equal-strain-s007s013-predecl-20261221`
@ `80cfc8dd` and the covered-localization branches are untouched. No
merge, no force push, no rebase of another owner, no change to frozen
MiCall, gates, roster, RAM rules or defaults.
