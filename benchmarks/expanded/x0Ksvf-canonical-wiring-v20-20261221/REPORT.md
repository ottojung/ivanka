# v20: orientation-canonical wiring gate and separate H0/burden acceptability

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `DvxkOUgvHig1MDwRsun7v8-shoes`.
Host: `marceline-dev` (`hostname` verified; the issue and the delegated task
place this Ivanka P1 work there, no exclusive-host restriction).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/DvxkOU-x0Ksvf-canonical-wiring-v20-20261221/ivanka`; no
shared checkout edited.
Branch: `work/x0Ksvf-canonical-wiring-v20-20261221`
(`086286c3` predeclaration, `0b2dc172` runner/verifier/tests, evidence
commit after this report).
Predeclaration: `PREDECLARATION-canonical-wiring-v20-20261221.md` sha256
`55233391496e97dc5c46453da65bed71a601296a76e1c104563778f998f84d28`,
pushed at `086286c3` and board-posted 2026-12-21T22:51:26Z BEFORE any v20
case generation or v20 arm. This comment is a summary; the hashed file
governs.

## Recovery-first

v19 is sealed and was verified read-only before the predeclaration: bundle
`SHA256SUMS` `8f20fe82` over 128 files (`sha256sum -c` rc 0),
`out/SEAL.sha256` `e47b415f` 56/56, `out/runs.jsonl` `a06f557c` (56 unique
rc 0 records), `out/summary.json` `70c64638`, `verify-v19.json` `9691d77b`
INVALID with exactly one problem (`diagnostic 25131: retain2 not
prefix-extension`). v18's `out/SEAL.sha256` `36a697c4` verifies 249/249.
Zero v1-v19 cases, lines or arms were rerun. The three new diagnostics
(25125, 25139, 25145) run only a `retain2` arm that never ran there; the
sealed v19 outputs on 25131/25146/25112 are re-read read-only.

## Question

v19's INVALID cause was a gate defect, not a feature leak: on 25131 the
first `retain2` contig is the exact reverse complement of the sealed clamp
contig, so a raw sequence digest comparison failed. v20 asks, with the
comparison corrected to orientation-canonical:

1. does the corrected gate pass the exact v19 failure, including on the
   sealed bytes?
2. is H0 on 25146 (path exchange, no supplementary eligible component)
   the accepted mechanism under a predeclared equality test?
3. does `retain2` preserve clamp on the three clamp-restored exact empties,
   and does a fresh dense block show acceptable burden?

## Execution

56 declared records, exactly once (no retry): 12 fresh dense-jackpot seeds
25300-25311 x {off,on64,clamp,retain2}; a `retain2` repeat on 25300;
no-UMI 25312 x the four arms; `retain2` on 25125/25139/25145. Every
invocation was `--reads1 --reads2 --output` only, with an empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s
wall.

The host SIGKILLed the campaign once (kill 1 of the declared maximum 3)
after 9 completed records. The identical command was relaunched: the nine
digest-verified records were skipped, the interrupted arm was restarted
and every one of the 56 arms has exactly one record (`56` unique labels,
all rc 0). No arm has two results.

The venv at `../venv` was removed by the host between launches (the v19
agent's venv was removed the same way). The identical pinned dependency set
(biopython 1.88, numpy 2.5.4, scipy 1.18.1) was installed to
`/home/lubko/.local/agent-v20-packages` and used via `PYTHONPATH`; the
post-seal scoring then completed rc 0. No arm was rerun for this.

Binaries (release, locked): off `565e80d2`, on64 `27d0c488`, clamp
`1054dc3d`, retain2 `678176c9`, copied from the sealed v19 bundle after its
`SHA256SUMS` verification and re-checked against the pinned digests.

## Validity

V0-V7 all PASS; `validity_failures` is empty in both the runner summary and
the independent verifier.

- V0 56/56 records, all rc 0, binaries pinned; `SEAL.sha256` `54d06bfb`
  verified 56/56 before any truth was opened.
- V1 no undeclared arm, case, cap or retry.
- V2 `retain2-r-s25300` == `retain2-s25300`.
- V3 the four no-UMI arms are pairwise byte-identical.
- V4 `T(off) >= 0.5` on 12/12 fresh seeds.
- V5 copied diagnostic cases match the sealed v18 manifests; sealed clamp
  anchors 25125 0.99627, 25139 0.98373, 25145 0.99106; sealed v19 clamp
  anchors 25131 0.67912, 25146 0.86785, 25112 0.99646; sealed v19 retain2
  anchors 25131 0.98184, 25146 0.86785, 25112 0.99646; every sealed FASTA
  matches its v18/v19 SEAL entry and the v19 bundle entry.
- V6 (orientation-canonical) passes with zero wiring failures on the 12
  fresh seeds, the 3 new diagnostics and the 3 sealed re-evaluations. The
  exact v19 failure is the case this gate re-tests: on sealed 25131 the
  baseline is one 6576-nt contig and `retain2` emits its reverse complement
  plus one 2948-nt contig.
- V7 burden: no case has more than one extra contig and every added contig
  is truth-supported. The only added contig in the whole experiment is the
  sealed 25131 2948-nt contig, truth support 1.0.

## Binding verdict

**H0-CONFIRMED-46.** With V0-V7 valid, all four separately predeclared
conditions hold:

- **S (fresh safety)**: true. `retain2` is byte-identical to `clamp` on
  12/12 fresh seeds (same digest, same single contig), so no seed regresses
  and no seed below the 0.9 floor is left there.
- **B (fresh burden acceptable)**: true. V7 holds, 0/12 seeds show an added
  contig, and the mean delta `T(retain2) - T(clamp)` is exactly 0.0.
- **D (new diagnostics preserved)**: true. On 25125/25139/25145 `retain2`
  equals clamp exactly (0.99627, 0.98373, 0.99106).
- **H0-46 (acceptable)**: true. The sealed v19 `retain2` contig list on
  25146 is canonically identical to the sealed v18 clamp list and
  `T = 0.867854183927092` in both, `|delta| = 0 <= 1e-9`.

H0 on 25146 is therefore accepted as the mechanism: the loss there is a
path exchange with no supplementary eligible component, not a truncation
the assigned-denominator rule can repair. No repair claim is made for
25146.

## Descriptive observations (not a claim)

- Sealed 25131 re-evaluated canonically: clamp 0.67912, `retain2` 0.98184
  (the 2948-nt appended contig has truth support 1.0). This is consistent
  with H1 but is NOT a claim: v19 is INVALID and its rule says it is not
  rescued.
- Fresh dense block, means: off 0.996832, on64 0.913637, clamp = retain2
  0.993463. `on64` is exactly empty on 25308 (1/12 = 8.33%, matching v18's
  point estimate); clamp/retain2 restore it to 0.98849. Clamp is slightly
  below off on this block, and retain2 inherits clamp exactly.
- Sealed 25112 is unchanged at 0.99646.

## Freshness clarification

The predeclared freshness search found zero hits for the thirteen seed
numbers in the board issue text, in `*.md` files under `/workspace` and
`/tmp/opencode`, in case directory names, in JSON `seed` fields and in
`origin/main`. A later, broader `[-_]s?SEED[-_.]` token search (recorded
honestly because it is broader than the predeclared one) matched only
Velvet contig node names such as `NODE_25308_length_37_cov_...` in frozen
MiCall artifacts. Those are contig identifiers, not Ivanka seed usages;
no case, arm or line uses seeds 25300-25312.

## Validation

- Rust: `cargo test --locked --bin ivanka` 223 passed, 0 failed; `cargo fmt
  --all -- --check` rc 0.
- Focused Python: `benchmarks.expanded.test_canonical_wiring_v20` 25/25 OK.
- Reference isolation: PASS.
- Seal: `out/SEAL.sha256` `54d06bfb`, 56/56 verified before truth.
- Summary `c0cbd57b`; runs `eab85aa3`; case manifests `e18027cf`; verifier
  report `f7972b97`.
- Independent verifier (does not import the runner; re-reads every record,
  log, output and seal entry, re-checks every case digest, re-scores every
  FASTA with the unchanged canonical `score_output`, re-derives V0-V7 and
  the verdict): `PASS`, zero problems, decision agrees
  (`H0-CONFIRMED-46`).

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, a
small diagnostic set and a single fresh panel. Exact UMI equality is the
declared molecule identity; matching is a structural count, not proof of
fragment truth. The v18 clamp baselines were built from the `84611ff`
tree while this experiment's binaries come from `98035bd8`; that disclosed
source drift is default-off feature code and is not claimed away. The
H0-46 and 25131 re-evaluations are read-only re-reads of sealed v19 bytes
(an INVALID bundle whose invalidity was the gate defect v20 corrects) and
cannot establish fresh performance. No MiCall, physical, RAM, timing,
qualification, Psi, admission, promotion or enablement claim is made. The
feature stays default-off; nothing is enabled, merged or integrated.
