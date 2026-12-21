# v19: assigned-denominator repair of blanket-clamp truncations

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `ZeDoXkMmIkS9LedYexAbLq-granted`.
Host: `marceline-dev` (`hostname` verified; the issue and the delegated task
place this Ivanka P1 work there).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/ZeDoX-x0Ksvf-pcr-jackpot-20261221/ivanka`; no shared checkout
edited.
Branch: `work/x0Ksvf-assigned-repair-v19-20261221`
(`ab048cbf` predeclaration, `e41a416b` runner/verifier/tests, evidence
commit after this report).
Predeclaration: `PREDECLARATION-assigned-repair-v19-20261221.md` sha256
`428fadbb34f8711082b13ffc7265f175ad0a122039c2c483649ea356192952bc`,
pushed at `ab048cbf` and board-posted 2026-12-21T22:02:45Z BEFORE any v19
case generation or v19 arm. This comment is a summary; the hashed file
governs.

## Recovery-first

v18 is sealed and its verdict is quoted, not reinterpreted:
`REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR`. Its artifact
`/tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221/evidence`
(SEAL.sha256 `36a697c4`, REPORT.md `30cd5c63`, case-manifests.json
`1bc95609`) was verified read-only before the predeclaration: the
clamp-s25112/25131/25146 SEAL entries all pass `sha256sum -c`. Zero v1-v18
cases, lines or arms were rerun; the three reused cases run only the NEW
`retain2` arm. v10-v17, the earlier x0Ksvf coordinate-gate line and the
integrated campaign are context, not reinterpreted.

## Question and predeclared hypothesis

v18's blanket clamp restored every exact empty but was not non-inferior: on
25131 the clamp output was a 6576-nt contig (T 0.67912) contained in the
10148-nt reject contig, and on 25146 an 8410-nt contig (T 0.86785) that is a
prefix of the 9681-nt reject contig. This is the shape v12/v15 documented on
24415: relief splits the path, the denser primary wins and the supplementary
component is dropped. The assigned-denominator rule (`support.rs`, feature
`umi-independent-assigned-denominator-experiment`, implies placed-boundary)
makes the supplementary boundary reachable by using assigned (non-zero mask)
pair identities as its denominator. It never ran on 25131/25146/25112.

- H1: those losses are the same supplementary-component truncation, so
  `retain2` appends the missing truth-supported component and reaches
  T >= 0.9 on both.
- H0: they are a different exchange with no supplementary eligible
  component, so `retain2` equals the sealed clamp.

## Execution

56 declared records, no retry: 12 fresh dense-jackpot seeds 25200-25211 x
{off,on64,clamp,retain2}; retain2 repeat on 25200; no-UMI 25212 x the four
arms; retain2 on the three reused diagnostics. Every invocation was
`--reads1 --reads2 --output` only, with an empty child environment,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall.

The host SIGKILLed the run twice (allowed maximum three). The identical
command was relaunched each time; digest-verified records were skipped and
zero arms repeated. The third launch completed the remaining post-seal
scoring with rc 0. All 56 records are unique rc 0, and the seal verified
56/56 before truth.

Binaries (release, locked, per-agent target outside the repo):
off `565e80d2`, on64 `27d0c488`, clamp `1054dc3d`, retain2 `678176c9`.
off/clamp/retain2 exactly reproduce v16's recorded digests.

## Validity

V0, V1, V2, V3, V4, V5 and V7 PASS. **V6 FAILS** on the reused diagnostic
25131: `retain2` emits [6576 nt, 2948 nt], and its first contig is the exact
reverse complement of the sealed v18 clamp contig (same 6576-nt sequence,
opposite orientation), so the raw per-contig sha256
`90ab5049...` differs from the sealed `227f31f4...`. On 25146 and 25112 the
first retain2 contig digest equals the sealed clamp exactly; on all twelve
fresh dense seeds retain2 is a prefix-extension of my clamp.

This is a pinning defect of this predeclaration (it compared raw sequence
digests, not canonical orientation), not a feature leak: the sequences are
identical up to orientation. The predeclared rule says a V failure is
INVALID with no repair claim, and it is not rescued here.

## Binding verdict

**INVALID (V6-retain-wiring).** No repair claim is issued.

The independent verifier (`verify_assigned_repair_v19.py`, does not import
the runner; re-reads every record, log, output and seal entry, re-checks the
case digests, re-scores every FASTA with the unchanged canonical
`score_output`) reports `PASS` on the decision re-derivation with exactly one
problem, the same 25131 prefix failure: verdict INVALID, decision agrees.

## Descriptive observations (not a claim)

- R1 would hold: T(retain2,25131) 0.98184 >= 0.9 and >= clamp 0.67912 +
  0.05, by appending one 2948-nt contig with truth-31-mer support 1.0.
- R2 would not hold: T(retain2,25146) = T(clamp,25146) = 0.86785, no added
  contig (H0 for that case).
- 25112 unchanged at 0.99646.
- Fresh dense 25200-25211: retain2 is byte-identical to clamp on 12/12;
  on64 is exactly empty on 25200 (1/12 = 8.33%, the v18 point estimate) and
  retain2 restores it to 0.99130; means off 0.992608, on64 0.913666,
  clamp = retain2 0.993634. Two fresh seeds sit slightly below on64 under
  clamp (-0.00531 on 25202, -0.00541 on 25209), both above the predeclared
  versus-clamp margin because retain2 equals clamp there.

## Interpretation and remaining work

The one diagnostic with a compatible contig orientation (25131) shows the
mechanism H1 predicted, while 25146 shows no change. The experiment cannot
upgrade either to a claim: V6 failed literally, and a diagnostic recovery
cannot by itself exclude the disclosed source drift between the `84611ff`
v18 clamp binary and this branch's `98035bd8` binaries (although retain2 is
byte-identical to same-source clamp on all fresh seeds, and 25146/25112
first contigs match the sealed clamp exactly).

The concrete next step is a NEW predeclaration, not a widening of this one:
compare contigs canonically (orientation-normalized) for the wiring gate, and
predeclare separately whether H0 on 25146 and the burden on fresh seeds are
acceptable. No feature is enabled, merged or integrated; the issue stays
OPEN.

## Validation

- Rust: `cargo test --locked --bin ivanka` 223 passed, 0 failed; `cargo fmt
  --all -- --check` rc 0.
- Focused Python: `benchmarks.expanded.test_assigned_repair_v19` 11/11 OK.
- Reference isolation: PASS.
- Seal: `out/SEAL.sha256` `e47b415f`, 56/56 entries verified before truth.
- Summary: `out/summary.json` `70c64638`; runs `a06f557c`; case manifests
  `69905a3b`; verifier report `9691d77b`.
- Bundle: `SHA256SUMS` over the evidence root verifies rc 0.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, a
small diagnostic set and a single fresh panel. Exact UMI equality is the
declared molecule identity; matching is a structural count, not proof of
fragment truth. No MiCall, physical, RAM, timing, qualification, Psi,
admission, promotion or enablement claim is made.
