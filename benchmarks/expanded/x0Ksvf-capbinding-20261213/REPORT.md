# Cap-binding versus coordinate path selection on dense jackpot panels

Agent: `hin9x1n8cfHyRPyhBiwxx6-pavlovich` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there). Repository: <https://github.com/ottojung/ivanka.git>, isolated
working root `/tmp/opencode/hin9x1n8cfHyRPyhBiwxx6-x0Ksvf-capbinding-20261213`;
no shared checkout was edited.

Base: `e26bb679` (v17 tip). Work branch:
`work/hin9x1n8-x0Ksvf-capbinding-20261213`, predeclaration commit `54939565`.
`origin/main` `ffdbf7b5` was fetched and AGENTS.md, Intent 021 and
`docs/qualifications.md` were read before the work.

Predeclaration: `PREDECLARATION-capbinding-20261213.md` sha256
`e34922d13fb0f4e98105c60d2d083a0f865235fd90d9236c2dc74e3fbe1f1d7c`,
hashed before any declared case or arm. The board post returned Skrynia HTTP
507 (`board-post-prereg.out`); board reads work. The hash was committed and
pushed at `54939565` before the first case, as the durable pre-arm record.

## Recovery (read and verified, not repeated)

- v4 evidence: the sealed reconciliation bundle verifies by `SHA256SUMS`
  (17/17 rc 0) and records 162 regenerated cases with 0 digest failures, 576
  sealed outputs rescored with 0 mismatches, and the same B1-B5 outcome. The
  v4 branch tip is still `b78b17df` on the remote.
- Seed 1082 (consumed): the sealed v17 trace has copy maximum 56, zero
  placements over 64, zero cap-class rejections, and ON128 byte-identical to
  ON64. The v4 -1798.47 was a coordinate/index artifact; at the corrected
  index ON64 is +1688.00 with truth recovery 0.9478 -> 0.9949. Cap truncation
  is falsified there; details in `v4-recovery-and-1082.txt`.
- v17 found the complementary binding regime at seed 17000 (copy max 66, 125
  seed cap rejections, ON64 truth loss) but ran ON128 only on seed 1082.
  That exact gap is what this experiment closes.
- The live W9 continuation predeclares a fresh M=520/20000-pair paired panel
  and a four-seed ladder where copy depth sits near 64; this experiment uses a
  deeper panel where cap 64 binds broadly and does not repeat it.

## Question and hypotheses

When per-placement copies exceed cap 64 on a dense jackpot panel, is the
ON64-vs-OFF change explained by cap truncation, or does raising the cap leave
the output unchanged (coordinate path selection)?

- **H-CAP**: ON128 differs from ON64 and recovers truth 31-mers and score.
- **H-PATH**: ON128 is byte-identical to ON64, or ON64 equals OFF, so the cap
  level does not drive the exchange even when the cap numerically binds.
- **H-MIXED**: some cap-binding cases recover under ON128 and some do not.

## Cases, arms and binaries

Ten cases from the pinned sealed harness (`synthetic.py` `4e1b380b...`,
`PCR_JACKPOT_UMI_MODE`, fixed 270-base inserts, `umi_molecules=520`):
consumed target control dense seed 17000 (20000 pairs; read and truth digests
pinned and matched), fresh deep dense seeds 17130-17135 (40000 pairs), fresh
dense seeds 17136-17137 (20000 pairs), and no-UMI identity seed 17138 (2000
pairs). Seeds 17130-17138 match no durable predeclaration and no origin ref.

Thirty-eight arms: `off`, `on64`, `trace`, `on128` on each dense case, and
`off`, `on64` on the no-UMI case. The four v17 release binaries were reused
after hash verification: `off` `19de0dd4`, `on64` `f95e23b4`, `trace`
`e2075c7d`, `on128` `81fc90ef`. Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries.

The first run attempt was SIGKILLed by host memory pressure after 25 arms;
all 25 records were digest-verified and the resumed run (`--jobs 1`, a host
resource setting, not a scientific parameter) repeated zero arms. Final:
38 unique records.

## Results

Per case, from the sealed records (copy stats from the cap-64 trace; `over` is
placements above 64; deltas are against OFF on the same case):

| seed | pairs | copy max | over | seed/ext cap rejections | OFF score | d(on64) | d(on128) | truth31 OFF/ON64/ON128 | ON128==ON64 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 17000 (target) | 20000 | 66 | 40 | 125 / 0 | 9997.93 | -56.02 | -56.02 | 0.99979/0.99541/0.99541 | yes |
| 17130 | 40000 | 107 | 18800 | 77739 / 64 | 9967.89 | **-9967.89** | -21.75 | 0.99813/**0.00000**/0.99594 | no |
| 17131 | 40000 | 110 | 18720 | 78257 / 47 | 9977.16 | 0.00 | -80.97 | 0.99771/0.99771/0.98959 | no |
| 17132 | 40000 | 101 | 18920 | 77848 / 34 | 9961.75 | 0.00 | -49.62 | 0.99616/0.99616/0.99119 | no |
| 17133 | 40000 | 102 | 18880 | 80263 / 59 | 7098.25 | +2896.57 | +2867.52 | 0.94738/0.99948/0.99771 | no |
| 17134 | 40000 | 100 | 19200 | 80411 / 62 | 9953.54 | 0.00 | -19.62 | 0.99534/0.99534/0.99337 | no |
| 17135 | 40000 | 109 | 18640 | 77337 / 45 | 9961.80 | 0.00 | -11.36 | 0.99617/0.99617/0.99503 | no |
| 17136 | 20000 | 58 | 0 | 0 / 0 | 9938.79 | -13.49 | -13.49 | 0.99386/0.99251/0.99251 | yes |
| 17137 | 20000 | 57 | 0 | 0 / 0 | 5594.04 | +4246.72 | +4246.72 | 0.94795/0.98234/0.98234 | yes |

Every deep case has a copy maximum of 100-110, below 128, so ON128 is
genuinely non-binding there; cap 64 is binding on 18640-19200 of 20800
placements. The target 17000 has max 66 and 125 cap-class seed rejections yet
ON128 is byte-identical to ON64.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS**: 38/38 unique rc-0 records with output, SEAL 38/38, trace == on64 9/9, no-UMI off == on64 |
| G2 target reproduced | **PASS**: seed-17000 on64 delta = -56.02240896358671 exactly |
| G3 power | **PASS**: 6/6 deep seeds cap-binding and 6/6 with cap-class rejections |

Per-case classification: 17130 `CAP-TRUNCATION`; 17131, 17132, 17133, 17134,
17135 `CAP-DIFFERS-NO-RECOVERY`; target 17000 `CAP-NOT-CAUSAL`.

**Verdict: NO-GO, mechanism `M-mixed`.** Counts: 1 CAP-TRUNCATION, 5
CAP-DIFFERS-NO-RECOVERY. Neither M-cap (needs >=4 truncation) nor M-path
(needs zero truncation) holds.

## Interpretation (descriptive, does not reopen the verdict)

- Cap truncation is real but not general. At seed 17130 cap 64 erased the
  entire assembly (empty FASTA, truth recovery 0.000) while cap 128 recovered
  0.9959. That is the strongest direct demonstration in this line so far that
  a fixed cap can destroy independent fragment evidence at high copy depth.
- In the other five deep cases, ON64 was either identical to OFF (4 seeds) or
  a large improvement (17133), and ON128 was slightly *worse* than ON64
  (-11 to -81 score, lower truth recovery in every one). Raising the cap is
  not monotonically better: the extra admitted placements can redirect the
  path away from a better contig.
- At the target 17000 the cap binds at 66 copies yet ON128 changes nothing
  byte-for-byte. So a cap-class rejection is not by itself proof of harmful
  truncation; the binding must also change the surviving evidence.
- The dense-jackpot response therefore has at least two mechanisms and is
  seed-dependent. A single dense cap boundary is not supported, and the v4
  "dense headroom" framing remains unsupported. Cap 64 is not safe as a
  universal value, and cap 128 is not a safe replacement either.

## Predictions

P1 (G1), P2 (G2) and P3 (G3) confirmed. P4 (`M-path`) **falsified**: the
mechanism is mixed. P5: ON128 differs from ON64 on all six fresh deep cases
(not just at least one) and `ABOVE-128` occurred zero times.

## Limits

- Native-only synthetic evidence on one truth and one fixed insert length;
  no MiCall, container, physical data, integrated frozen panel, RAM, timing,
  qualification, Psi, admission, promotion or default-enablement claim. The
  feature stays default-off and is not proposed for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- `COPYDIST` is measured at the cap-64 trace and bounds what the cap sees; it
  does not prove that a rejection is the only cause of a contig-level change.
- ON128 is a diagnostic cap, not a proposed production value.
- The read-support fraction of kept truth 31-mers (O5) is recorded `n/a`: it
  would materialize tens of millions of Python byte strings beyond the host
  memory budget, and the binding rule does not use it. The stop rule permits
  an undefined observable and it never triggers a rerun.

## Validation

- `pins`: 9/9 source and binary pins match (synthetic.py `4e1b380b`, score.py
  `95aad29c`, raw_multitruth_alignment.py `59d4ed55`,
  pcr_jackpot_umi_molecule.py `c557560a`, Cargo.toml `b8c714d5`, and the four
  v17 binary digests).
- Case generation: 10/10 cases verified against manifests; seed-17000 R1,
  R2, truth and labels match the v17 pins.
- 38/38 arms rc 0 with output, 38 unique records, SEAL 38/38 verified.
- `trace` FASTA equals `on64` on 9/9 dense cases; no-UMI `off` equals `on64`.
- G2 reproduces the sealed v17 target delta exactly.
- Scoring used the unchanged canonical single-truth `score_panel`
  (`59d4ed55...`) under the bench-ci Python with Biopython 1.88; no source
  changed.

## Artifacts

Evidence root
`/tmp/opencode/hin9x1n8cfHyRPyhBiwxx6-x0Ksvf-capbinding-20261213/evidence`:
`PREDECLARATION-capbinding-20261213.md` + `.sha256`; `board-prereg.txt` and
`board-post-prereg.out` (HTTP 507); `bin/` four sealed binaries;
`scripts/` harness, runner and analyzer; `out/` 38 sealed FASTA +
`SEAL.sha256` + `runs.jsonl` + `summary.json` + `trace.json` +
`case-manifests.json` + `pins.json` + `verdict.json` + per-run logs and
per-case manifests; `analysis-capbinding.txt`;
`v4-recovery-and-1082.txt`; `REPORT.md`; `COMMANDS.txt`; `SHA256SUMS`.
