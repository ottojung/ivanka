# v11: corrected replication of seed-weighting versus extension-clamp attribution

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Predeclaration agent: `J0ovz9XrSWQjbEocNBmBzU-iliac`.
Completion and validation owner: `w8HY1m0HWSTTXiLrJsdL6a-collar`.
Host: `marceline-dev` (`hostname` verified).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/ivanka`; no shared
checkout edited. Evidence root:
`/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/evidence`.

## Verdict

**Binding verdict: CANDIDATE-FAILS-NO-ATTRIBUTION.** This is the first applicable
outcome of the predeclared rule (necessity rule N, then
catastrophe rule C); it is not selected after seeing the data.

Candidate failure(s) on fresh dense seeds: `24415` T(indep)=0.81740.
The candidate itself is below the predeclared 0.9 recovery floor
there, so no attribution between the two changes is issued; the
experiment stops under its stop rule.

The v10 predeclaration was INVALID on V3 because it pinned the
sealed digest of a different no-UMI case. v11 declares mutual no-UMI
identity on the fresh case and adds rule N, which sees single-change
regressions on every candidate-safe dense seed, catastrophic or not.

## Recovery-first

- v9 bundle `sha256sum -c SHA256SUMS`: 68/68 OK, rc 0; zero v9 arms
  rerun.
- v10 bundle `sha256sum -c SHA256SUMS`: 306/306 OK, rc 0; zero v10
  arms rerun.
- The declared v11 runner was found still executing the predeclared
  arms (started 2026-12-20T16:27Z). No second runner was started; it
  finished all 140 declared records, sealed, and scored.
- v9 tip `c010b63009bfd8f89c6202e84c998f5e9f035181`; v10 tip
  `d78c66054c388de32b2bcc5df90b2c61771463f6` (predeclaration
  `55d86a2f`, implementation `08d6e6cf`, report `d78c6605`).

## Base, predeclaration and placement

- `origin/main` fetched: `e2ec75953e5a95808bffde2489cd957e32deca5b`.
  AGENTS.md `a51b6a63...`; Intent 021 `9205af50...`.
- Base: `d78c66054c388de32b2bcc5df90b2c61771463f6` (v10 tip); its
  AGENTS.md is `552756a8...` and Intent 021 is the same `9205af50...`.
- Predeclaration
  `PREDECLARATION-copy-attribution-v11-20261220.md` sha256
  `34d0515b8d23f31b38a15debd4fdcd27e4bf31c8000852a647cc1897ae93c9fd`,
  committed `163d995b` and board-posted **2026-12-20T16:21:27Z before
  any v11 case generation or v11 arm**.
- Work branch: `work/x0Ksvf-copy-attribution-v11-20261220` (local; no
  feature code pushed).

## Implementation and binaries

No v11 feature code: the semantics are v10 implementation
`08d6e6cf`. The nine release binaries were reused byte-for-byte from
the verified v10 sealed bundle after its SHA256SUMS passed, and all
nine digests are pinned in the predeclaration.

| arm | sha256 |
|---|---|
| off | `6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854` |
| on64 | `ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9` |
| on128 | `cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f` |
| clamp | `f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086` |
| indep | `2140d7de43334168fb6f4365e5c2710fb90961238b18e09acd71aa75f3e5ec73` |
| seed | `9ece07c4c52d107b6baedd80fff5f7a0d62788cf9cf5e6b4874dd22cc3a736ef` |
| ext | `9691da9f0c7edfc83d1d4fc3b5fb56c34d5e92b10a949ecea8fc41e708eccccb` |
| trace_seed | `25954deb348e2934bbf4afe9c6ba2ac2a644ce1bf1f7dab3572985a190e396ed` |
| trace_ext | `65c552bf403b3c6351f04a70f6de0d552f74aa09f2d3bd489f219b93c9a2effa` |

## Cases and arms

- Dense: 18 fresh seeds `24400`-`24417`, 40000 pairs,
  520 molecules, `jackpot` pool.
- Mixture ladder: fresh seed `24450`, 520
  molecules, 12441 pairs (481 independent +
  13x800 + 13x80 + 13x40), top copies 800.
- No-UMI: fresh seed `24451`, 2000 pairs.
- 140 declared records, no retry: 18 seeds x 7 arms, one `ext`
  repeat, two trace-wiring arms, three no-UMI arms, eight mixture
  arms. Every invocation used reads only, an empty child
  environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0,
  900 s wall.
- The first launch was SIGKILLed by the host cgroup OOM during case
  generation with zero arm records. The identical command was
  relaunched and resumed from verified case manifests and sealed
  records, so no arm ran twice.

## Validity

| gate | result |
|---|---|
| V0-sealed-binary-digest | PASS |
| V1-arm-exit | PASS |
| V2-determinism | PASS |
| V3-no-umi-identity | PASS |
| V4-trace-seed-wiring | PASS |
| V5-trace-ext-wiring | PASS |
| V6-dense-baseline-degenerate | PASS |
| V7-record-completeness | PASS |

V3 is mutual identity only: the three no-UMI arms share
`09d18f233677183c169c91b37f3cc61f8240a9af2e6448915d3c9a3a526c93b9`, the fresh case's own digest. No
cross-case constant is compared.

V4 trace-seed: one COPYDIST, 15531 SEEDWEIGHT, zero
SEEDDEC-cap. V5 trace-ext: one COPYDIST, 77685 SEEDDEC-cap.

## Dense results (T = truth31 union recovery)

| seed | off | on64 | on128 | clamp | indep | seed | ext |
|---|---:|---:|---:|---:|---:|---:|---:|
| 24400 | 0.99938 | 0.99938 | 0.99698 | 0.99698 | 0.99698 | 0.99938 | 0.99698 |
| 24401 | 0.99948 | 0.99948 | 0.99615 | 0.99615 | 0.99615 | 0.00000 | 0.99615 |
| 24402 | 0.99730 | 0.99730 | 0.99189 | 0.99189 | 0.99189 | 0.99730 | 0.99189 |
| 24403 | 0.99844 | 0.06840 | 0.99293 | 0.99293 | 0.99293 | 0.07110 | 0.99293 |
| 24404 | 0.99792 | 0.99792 | 0.99709 | 0.99709 | 0.99709 | 0.99792 | 0.99709 |
| 24405 | 0.99709 | 0.99709 | 0.99657 | 0.99657 | 0.99657 | 0.00000 | 0.99657 |
| 24406 | 0.99969 | 0.99969 | 0.99833 | 0.99833 | 0.99833 | 0.00000 | 0.99833 |
| 24407 | 0.99709 | 0.99709 | 0.99148 | 0.99148 | 0.99148 | 0.99709 | 0.99148 |
| 24408 | 0.99938 | 0.99938 | 0.99772 | 0.99772 | 0.99772 | 0.99938 | 0.99772 |
| 24409 | 0.99511 | 0.99511 | 0.98949 | 0.98949 | 0.98949 | 0.99511 | 0.98949 |
| 24410 | 0.99865 | 0.00000 | 0.99689 | 0.99689 | 0.99689 | 0.99865 | 0.99689 |
| 24411 | 0.99667 | 0.99667 | 0.99553 | 0.99553 | 0.99553 | 0.00000 | 0.99553 |
| 24412 | 0.99875 | 0.99875 | 0.99803 | 0.99803 | 0.99803 | 0.99875 | 0.99803 |
| 24413 | 0.99813 | 0.99813 | 0.99594 | 0.99594 | 0.99594 | 0.00000 | 0.99594 |
| 24414 | 0.99708 | 0.99708 | 0.99385 | 0.99385 | 0.99385 | 0.99708 | 0.99385 |
| 24415 | 0.99626 | 0.99626 | 0.81740 | 0.81740 | 0.81740 | 0.99626 | 0.81740 |
| 24416 | 0.99500 | 0.99500 | 0.99219 | 0.99219 | 0.99219 | 0.99500 | 0.99219 |
| 24417 | 0.99554 | 0.99554 | 0.99212 | 0.99212 | 0.99212 | 0.99554 | 0.99212 |

Means: off `0.997608`, on64 `0.890459`, on128 `0.985031`, clamp `0.985031`, indep `0.985031`, seed `0.668809`, ext `0.985031`.

## Necessity rule N

The binding rule stopped at step 2 (candidate failure on `[24415]`); the counts below are DESCRIPTIVE only.

- Candidate-safe seeds (`T(indep) >= 0.9`): 17/18.
- `seed`-arm regressions (extension clamp removed): `[24401, 24403, 24405, 24406, 24411, 24413]`.
- `ext`-arm regressions (seed weighting removed): `[]`.
- Descriptive necessity outcome: **EXTENSION-CLAMP**; binding necessity verdict: **None** (not issued).

## Catastrophe rule C (secondary)

DESCRIPTIVE only; the binding rule did not reach rule C.

Catastrophic seeds (`T(on64) < 0.5`): `[24403, 24410]`.

| seed | class |
|---|---|
| 24403 | EXT |
| 24410 | BOTH |

## Mixture ladder

| arm | T | contigs | longest | output sha256 |
|---|---:|---:|---:|---|
| off | 0.98695 | 1 | 9558 | `edc41d3755ea2c89...` |
| on64 | 0.99285 | 1 | 9615 | `a4e360b606a5979b...` |
| on128 | 0.99285 | 1 | 9615 | `a4e360b606a5979b...` |
| clamp | 0.99285 | 1 | 9615 | `a4e360b606a5979b...` |
| indep | 0.99285 | 1 | 9615 | `a4e360b606a5979b...` |
| seed | 0.99285 | 1 | 9615 | `9144741af4f20a87...` |
| ext | 0.99285 | 1 | 9615 | `a4e360b606a5979b...` |

Gates: M0-baseline-informative PASS, M1-cap128-binds PASS, M2-cap64-harms FAIL, M3-not-a-cap-raise FAIL.
Mixture verdict (secondary, descriptive): **MIXTURE-CAP64-NEUTRAL**.

## Interpretation (descriptive; does not change the rule)

- Per-seed T equality of `ext` with `indep`: 18/18; of `seed` with `indep`: 0/18; of `clamp` with `on128`: 18/18.
- Among candidate-safe seeds, `ext` is below the 0.9 floor on 0 seed(s) and `seed` on 6 seed(s).
- On the candidate-failure seed 24415: off 0.99626, on64 0.99626, seed 0.99626, on128/clamp/indep/ext 0.81740/0.81740/0.81740/0.81740. The loss is confined to the extension-clamp/relief family; the seed-only arm keeps the baseline.
- On the catastrophic seeds the classes are 24403:EXT, 24410:BOTH.
- Mixture M2/M3 fail at the 800-copy top stratum: cap 64 improves the off baseline, and cap 128, clamp, indep and ext are byte-equal because an 800-copy group is over both caps and therefore eligible under either clamp. The mixture verdict remains secondary.
- These are descriptive observations. The binding statement is only the verdict above; the v10 INVALID result still issues no attribution and is not reinterpreted.

## Limits

Native-only synthetic evidence on HXB2-derived truth, one insert
length, two pair depths and 20 cases. Exact UMI equality is the
declared molecule identity, bounded by existing collision/error
pools. Matching is a structural independence count, not a
statistical proof that a placement is a true fragment. The mixture
has one genome truth and its ladder is a generator constant. No
MiCall, container, physical data, integrated frozen panel, RAM,
timing, qualification, Psi, admission, promotion, integration or
default-enablement claim is made. The feature stays default-off.

## Validation

- 140/140 arms rc 0, unique labels, no retry; `SEAL.sha256`
  verified before truth was opened.
- Focused Python tests 22/22; `reference_isolation.py` PASS.
- Independent verifier re-derives V0-V7, rule N, rule C and the
  binding verdict from the sealed records and agrees.
- Bundle `SHA256SUMS`: verified rc 0 after writing.

## Artifacts

`PREDECLARATION-copy-attribution-v11-20261220.md`, `scripts/` runner,
focused tests and independent verifier, nine binaries, `context/`,
`out/` 140 sealed FASTA with `SEAL.sha256`, `runs.jsonl`,
`summary.json`, `case-manifests.json`, per-arm logs, `run.out`,
this report and `SHA256SUMS`.
