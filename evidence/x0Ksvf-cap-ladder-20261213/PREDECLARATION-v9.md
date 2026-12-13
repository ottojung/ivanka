# Predeclaration v9: full cap ladder on the literal dense panel and a non-saturated width panel

Written and hashed BEFORE any v9 case is generated and BEFORE any v9 assembler
arm is run. Implementation scripts, unit checks, formatting and case generation
may proceed after this hash; if they reveal a script bug, the bug may be fixed
before the first arm, but the mechanism, pools, seeds, caps, arms, metric,
diagnostics and G1-G5 rules below may not change. Any such change requires a new
predeclaration.

## Relation to the sealed experiments

- v1: `9438052e...`, seeds 1008-1023, NO-GO (jackpot not suppressed).
- v2: `d355a95a...`, seeds 1024-1039, GO for the per-placement copy rule.
- v3: `8ed0bb3f...`, seeds 1040-1071, GO; core separated at
  {32,128,256,512}, not 1024.
- v4: `a8b86889...`, seeds 1072-1103, NO-GO. The three findings this
  experiment re-tests on a fresh holdout:
  (B2) jackpot-dense cap-64 mean delta -112.40, 15/16 seeds exactly 0.00 and
  seed 1082 -1798.47 (OFF 8248.0 -> ON64 6449.5);
  (B5) width panel independent-not-improved, +5.95, with OFF already
  recovering 0.9906 of truth 31-mers (saturated, so uninformative);
  (B3) core separated at [32,64,96,128] and NOT at 16 (cap-16 jackpot-dense
  mean -9972.60).

No earlier arm is rerun or rescored. The sealed v4 harness is reused
unchanged: `benchmarks/expanded/synthetic.py` `4e1b380b`,
`benchmarks/expanded/pcr_jackpot_umi_cap.py` `c259319e`,
`benchmarks/expanded/pcr_jackpot_umi_molecule.py` `c557560a`.

## Newest durable state reconciled (not repeated)

The board's newest entry is still the v4 NO-GO handoff (2026-12-12T01:13Z);
several later predeclarations and handoffs exist durably in /workspace because
the Skrynia board write endpoint has returned HTTP 507. I read and did not
repeat them:

- v5 cap boundary (KrX3I9ev): dense lower boundary is in (24,28]; seed 1082 is
  cap-independent (ON64=ON96=ON128 byte-identical, ON32 +206.48).
- v5 dense-1082 mechanism (pyDwhPVG): OFF and ON64 recover the same 9140/9643
  truth 31-mers; the delta is contig ordering/duplication extent.
- v5 amp-vs-independent (PVj2krLD): rotation-normalized delta -30.97 vs
  canonical -1798.47; hard width panel still not improved.
- v5 mechanism readback (ZKG3XGP): repeat-copy path exchange, extension
  attribution; a FIX regresses fresh dense.
- v5 repeat (k091G7t0): 48 fresh dense seeds, 0/48 exchange, all deltas 0.00;
  copy upper bound median 38, max 64.
- v6 (6QcJYyiD): width headroom boundary between 520 and 780 molecules;
  depth-dependent cap binding (at 80000 pairs ON64 empty, ON96 inert).
- v8 extension index (jcDc7kAV): indexing defect confirmed; the FIX improves
  independent but the hard veto fragments fresh dense, NO-GO.
- v4 reconcile review (wnj2AjWb): recommends a non-saturated dense positive
  panel at caps {16,32,64,96,128} with placement-level copy counts, and rules
  that a 0.00 delta on a saturated panel must not count as headroom.

Seeds claimed by durable predeclarations include 900-1103, 1104-1211,
1400-1407, 2048-2055, 3000-3017 and 8192-8216. Seeds 12000-12015 are not
claimed by any durable predeclaration found on this host at hash time; the
board outage prevents live coordination, so a concurrent claim remains
possible and is disclosed rather than assumed away.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: m1fiHg6pA8faHsfgKUOshF-garments
- Host: marceline-dev (verified by `hostname`; the issue places this work
  there)
- Repository: https://github.com/ottojung/ivanka.git
- Isolated clone:
  /workspace/m1fiHg6pA8faHsfgKUOshF-garments-x0Ksvf-cap-ladder-20261213/
  ivanka at base `b78b17df4952137f083ee7e81e422a1f4582ceee` (v4 tip,
  `work/x0Ksvf-cap-boundary-20261211`). No shared checkout is edited.
- Proposed branch: `work/x0Ksvf-cap-ladder-20261213`.
- Base file sha256:
  - AGENTS.md `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
  - docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  - Cargo.toml `ab6f8251601e1c5dee6fa8c1e7e2321caf640de24b8db7b9b47ebde0ffb2d717`
  - benchmarks/expanded/synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
  - benchmarks/expanded/pcr_jackpot_umi_cap.py `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`
  - benchmarks/expanded/pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
  - src/assembler/reads/load/seed_counts/strand/support.rs `5e4afc2843b7d6d64e4f6c75e1cea19b69583519f54b9ca58e037c301350a6b4`
  - src/assembler/extension_helpers/choose/molecule/admissible.rs `4c138eb2409652a8947977e66abd0905c98c30eb08adde646ee565d24c3aedaa`
- Current origin/main was fetched (`fa6db03c`); its Intent 021 is still
  `9205af50`. The experiment runs at `b78b17df` because that is the only
  source with the sealed cap-variant binaries; no merge or integration is
  claimed.

## Pinned arms

The sealed v4 binaries are reused after hashing them out of the v6 bundle
(whose SHA256SUMS verified before use):

| arm | feature | sha256 |
|---|---|---|
| OFF | none | `3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd` |
| ON16 | `umi-copy-cap-16` | `18b7da7c12cbe70b73308a9abea26873568f0fa8e65020e30bbd7d93dff661e7` |
| ON32 | `umi-copy-cap-32` | `a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7` |
| ON64 | `umi-multimolecule-strand-experiment` | `bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83` |
| ON96 | `umi-copy-cap-96` | `5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664` |
| ON128 | `umi-copy-cap-128` | `f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694` |

Every invocation is exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm-output>.fasta`, empty environment, no cap, seed, audit, insert
or other argument.

## Question

Do the three v4 findings reproduce on a fresh holdout when the width panel is
made non-saturated, and is the [32,64,96,128]-versus-16 separation a dense-pool
cap-binding effect rather than a general admissibility effect?

- Dense panel: the literal v4 construction (jackpot, 520 molecules, 40000
  pairs) so B2 and B3 are re-tested under their original conditions.
- Width panel: independent, 520 molecules and 520 pairs, where each molecule
  contributes exactly one pair. This is the v6 non-saturated width setting
  (OFF truth31 recovery about 0.12, ON64 mean delta about +6220). Because each
  molecule has one placement, no cap in {16,...,128} can bind, so this panel
  tests the admissibility rule at cap 64 and predicts a flat cap ladder. The
  literal v4 width panel (1040 molecules, 40000 pairs) is deliberately not
  repeated: OFF already recovered 0.9906 there, so a positive delta cannot be
  informative.

## Pools and cases

All seeds are fresh: 12000-12007 (dense), 12008-12015 (width). Fixed 270-base
inserts, HXB2-derived truth from the active generator.

| panel | generator pool | molecules | pairs | seeds |
|---|---|---:|---:|---|
| dense40000 | jackpot | 520 | 40000 | 12000-12007 |
| width520 | independent | 520 | 520 | 12008-12015 |

No-UMI identity inputs: ordinary `generate_case("pcr_jackpot", seed, 2000)`
for seeds 12008 and 12009.

## Arms and execution

- dense40000: OFF, ON16, ON32, ON64, ON96, ON128 x 8 seeds = 48 arms.
- width520: OFF, ON16, ON32, ON64, ON96, ON128 x 8 seeds = 48 arms.
- identity I1: OFF, ON64 on the 2 no-UMI inputs = 4 arms.
- Total 100 arms.

Every arm has a 900 s absolute wall timeout, RLIMIT_AS 4,000,000,000 bytes,
RLIMIT_CPU 2400 s, at most 2 concurrent arms, no retries. A failed, timed-out
or missing output scores 0. Truth stays sealed inside each case during
generation and running; the run phase never opens it.

## Sealing and primary metric

After every run, all FASTA outputs are hashed into SEAL.sha256. Only then is
hidden truth opened, post hoc. Per case: canonical single-truth `score_panel`
from `benchmarks/raw_multitruth_alignment.py`:
S = 10000 * (best distinct contig local-alignment points) / truth length,
symmetric in orientation, no stitching. Delta at cap c = S_ONc - S_OFF on the
same case. Runtime, contig counts, lengths, 31-mer recovery and Pmax
(per-molecule pair counts from evaluation labels) are diagnostics only. Pmax
is an upper bound on any per-(molecule, placement) copy count.

## Helper definitions (fixed above)

For deltas d over n=8 cases:
- independent-improved: mean(d) >= +50 AND no d < 0 AND
  #{d > 0} >= ceil(0.875 n) = 7.
- regression: d <= -100.
- non-regressing: mean(d) >= -50 AND no d <= -100.

These use the v4 margins verbatim; no threshold is retuned.

## Binding decision rule (fixed above)

G1. Identity: on both no-UMI inputs, OFF and ON64 outputs exist and have equal
    sha256; every sealed arm exited rc 0.

G2. Dense cap-64 non-regression (literal v4 B2 re-test): the dense40000 ON64
    deltas are non-regressing.

G3. Dense cap separation (literal v4 B3 re-test): cap 16 is separated, i.e.
    (a) every ON16 dense output is empty or the dense mean delta16 <= -1000,
    or (b) at least 7/8 dense delta16 <= -100; AND each cap in
    {32,64,96,128} is non-regressing on dense40000.

G4. Width cap-64 improvement (literal v4 B5 re-test on a non-saturated panel):
    width520 ON64 is independent-improved.

G5. Width cap flatness (mechanism): for each width seed, ON16, ON32, ON64,
    ON96 and ON128 outputs are pairwise sha256-identical; at least 7/8 seeds
    must satisfy this.

GO iff G1-G5 all pass. Otherwise NO-GO with every failing condition named
(`identity-failed`, `dense-cap64-regression`, `dense-cap16-not-separated`,
`dense-cap32/96/128-regression`, `width-cap64-not-improved`,
`width-cap-not-flat`). All per-seed deltas and cap rows are reported whether
or not binding.

## Diagnostics (reported, not binding)

- Dense cap-bound check: for each row with Pmax <= c, whether ONc differs from
  ON64. A difference there would contradict the cap mechanism.
- Dense ON64 versus OFF canonical 31-mer Jaccard and truth31 union recovery
  per seed, to classify any regression as representation (same 31-mer set) or
  evidence loss.
- Width OFF/ON64 truth31 union recovery per seed.
- Pmax median and max per panel.

## Falsifiable predictions recorded before the run

- P1: G1 passes.
- P2: dense Pmax max <= 64 on all 8 seeds (cap 64 non-binding) and >= 16 on at
  least 6 seeds (cap 16 binds).
- P3: G3 passes with dense cap-16 negative and caps 32/64/96/128 at or near
  0.00.
- P4: G4 passes; width520 ON64 mean delta >= +1000.
- P5: G5 passes (width cap ladder flat).

## Explicit limits

- Native-only synthetic evidence: no integrated frozen-MiCall panel, no
  physical data, no qualification, promotion or default-enablement claim. The
  feature stays default-off and is not proposed for integration.
- The dense panel is one construction (270-base inserts, 520 molecules,
  40000 pairs); the width panel is the v6 non-saturated construction with one
  pair per molecule, so it cannot test cap binding on independent fragments.
- Caps share OFF outputs, so cap deltas are correlated.
- Pmax is an upper bound from evaluation labels, not the assembler's actual
  placement counts.
- Concurrent unposted work may claim the same seed range during the board
  outage; this predeclaration records the checked state at its hash time.
