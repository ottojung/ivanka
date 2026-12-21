# v17: independent multi-seed replication of the cap-64 dense-jackpot empty frequency

Agent `Pcy67QWGTJxEb9U8vANhak-standard`, host `marceline-dev`, issue
`x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1). Repository
<https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221/ivanka`, branch
`work/x0Ksvf-multiseed-empty-rep-v17-20261221`. Experiment base
`84611ffcd90fa224ad65136463558d8efefb45c3` (the same source base as the
sealed v8 panel); `origin/main` at the time of reading was
`be7adba73a3144d26e4f70184a7c191d5ba54a83`.

Binding predeclaration:
`benchmarks/expanded/PREDECLARATION-multiseed-empty-rep-v17-20261221.md`
sha256 `d4ba6398fe145e3226eaa7f09205b5719e3c449687b8509a383d6fb8a57b2be8`,
committed `ad21baad` and board-posted **2026-12-21T18:44:12Z**, before any
v17 case generation or v17 arm.

## Recovery-first

The v8 evidence root is absent on this host. Its pushed branch
`work/x0Ksvf-multiseed-empty-v8-20261220` at `e570c496` contains the sealed
records, verified read-only before the v17 predeclaration: `SEAL.sha256`
has 51 entries each matching the 51 `runs.jsonl` output digests, and
`summary.json` reports V PASS, binding 12/12, empty 1/12 (seed 24126),
catastrophic 2/12 (24122, 24126), verdict `V6-EMPTY-REPLICATED`. Zero v8
arms were rerun. The v7 panel was not repeated.

## Identity and binaries

The four release binaries built from `84611ff` reproduce the sealed v8
digests exactly, so this panel runs the same binaries as the sealed v8
panel: `off 6c84df3c`, `on64 ada12604`, `on128 cb335bc8`, `trace bf40605f`.
Full identity in `identity.txt`.

## Execution

36 fresh dense-jackpot seeds 25000-25035 (40000 pairs, 520 molecules) and
the no-UMI control 25036 (2000 pairs); exactly the 147 declared records
(36 x off/on64/on128/trace, one on64 determinism repeat on 25000, off/on64
no-UMI). Two host SIGKILLs interrupted the campaign after 34 and after 84
digest-verified records (the predeclared limit is three). Each time the
identical command was relaunched and digest-verified records were skipped,
so no arm ran twice and no case, seed, arm or threshold changed. All 147
unique records are rc 0.

## Sealing and independent verification

All 147 FASTA were sealed in `SEAL.sha256` and the seal was verified before
any hidden truth was opened. The independent verifier
`benchmarks/expanded/verify_multiseed_empty_v17.py` does not import the
runner; it re-checked every record and seal entry, re-scored all 144 dense
arms with the unchanged canonical `score_output`, re-parsed every trace log,
re-derived V1-V6 and the decision, and reported **zero problems**
(`verify-v17.json` sha256 `0e462244`, `scoring-v17.json` sha256 `11eaeab7`).

## Result

Validity **V PASS** (V1-V6). Cap 64 binds on **b = 36/36** seeds
(COPYDIST maxcopies 100-115).

- **Exact v6 empty event E: k = 3/36 = 8.33%**, Wilson
  95% [2.87%, 21.83%].
  Empty seeds: 25011, 25016, 25027.
- **Catastrophic event C (T < 0.5): c = 7/36 = 19.44%**,
  Wilson 95% [9.75%, 35.03%].
  Catastrophic seeds: 25008 (0.11363), 25010 (0.11907), 25011 (0), 25016 (0),
  25024 (0.04470), 25027 (0), 25030 (0.07279).
- **Relief**: `on128` is non-empty on all 3 empty seeds (3/3).
- **Descriptive pooled with the verified sealed v8 panel** (k=1, n=12):
  4/48 = 8.33%,
  Wilson 95% [3.29%, 19.55%].
  This is descriptive only; the binding estimate is 3/36.

**Binding verdict: `V6-EMPTY-REPLICATED`.**

## Per-seed table

| seed | cap64 binds | T(off) | T(on64) | T(on128) | maxcopies | event |
|---|---|---|---|---|---|---|
| 25000 | yes | 0.99927 | 0.99927 | 0.99761 | 105 |  |
| 25001 | yes | 0.99782 | 0.99782 | 0.99242 | 102 |  |
| 25002 | yes | 0.99896 | 0.94295 | 0.99616 | 103 |  |
| 25003 | yes | 0.99886 | 0.99886 | 0.99244 | 101 |  |
| 25004 | yes | 0.99938 | 0.99938 | 0.68867 | 103 |  |
| 25005 | yes | 0.99844 | 0.99844 | 0.99259 | 102 |  |
| 25006 | yes | 0.99472 | 0.99472 | 0.99089 | 103 |  |
| 25007 | yes | 0.99865 | 0.99865 | 0.99368 | 104 |  |
| 25008 | yes | 0.99823 | 0.11363 | 0.99531 | 104 | C |
| 25009 | yes | 0.99865 | 0.99865 | 0.99720 | 107 |  |
| 25010 | yes | 0.99139 | 0.11907 | 0.99004 | 104 | C |
| 25011 | yes | 0.99635 | 0.00000 | 0.99238 | 100 | EC |
| 25012 | yes | 1.00000 | 1.00000 | 0.99073 | 104 |  |
| 25013 | yes | 0.99783 | 0.99783 | 0.99720 | 100 |  |
| 25014 | yes | 0.99979 | 0.99979 | 0.99124 | 104 |  |
| 25015 | yes | 0.99762 | 0.99762 | 0.98975 | 103 |  |
| 25016 | yes | 0.99492 | 0.00000 | 0.98984 | 102 | EC |
| 25017 | yes | 0.99625 | 0.99625 | 0.99355 | 112 |  |
| 25018 | yes | 1.00000 | 1.00000 | 0.99906 | 102 |  |
| 25019 | yes | 0.99428 | 0.99428 | 0.99075 | 102 |  |
| 25020 | yes | 0.99802 | 0.99802 | 0.99573 | 105 |  |
| 25021 | yes | 0.99253 | 0.99253 | 0.99004 | 115 |  |
| 25022 | yes | 0.99917 | 0.99917 | 0.99596 | 110 |  |
| 25023 | yes | 0.99969 | 0.99969 | 0.99366 | 103 |  |
| 25024 | yes | 0.99227 | 0.04470 | 0.99133 | 100 | C |
| 25025 | yes | 0.99792 | 0.99792 | 0.99677 | 100 |  |
| 25026 | yes | 0.98974 | 0.98974 | 0.98653 | 107 |  |
| 25027 | yes | 0.99917 | 0.00000 | 0.99004 | 107 | EC |
| 25028 | yes | 0.99751 | 0.99751 | 0.99491 | 105 |  |
| 25029 | yes | 0.99886 | 0.99886 | 0.99493 | 101 |  |
| 25030 | yes | 0.99481 | 0.07279 | 0.99335 | 112 | C |
| 25031 | yes | 0.99616 | 0.99616 | 0.99106 | 101 |  |
| 25032 | yes | 0.99979 | 0.99979 | 0.99885 | 105 |  |
| 25033 | yes | 0.99389 | 0.99389 | 0.99265 | 102 |  |
| 25034 | yes | 0.99938 | 0.99938 | 0.99772 | 107 |  |
| 25035 | yes | 0.99637 | 0.99637 | 0.99305 | 104 |  |

## Predictions recorded before the run

- P1 V holds: **confirmed**.
- P2 b = 36: **confirmed** (36/36).
- P3 k >= 1: **confirmed** (k = 3).
- P4 no-UMI identity: **confirmed** (V4).
- P5 every empty seed has a non-empty on128: **confirmed** (3/3).

## Relation to the v8 estimate

v8 measured 1/12 = 8.333% (Wilson 1.49-35.39%). v17 measures independently
3/36 = 8.333% (Wilson 2.87-21.83%); the point estimates are identical and
the interval is about 40% narrower in width. The catastrophic frequency is
7/36 = 19.44% versus v8's 2/12 = 16.67%. This is a frequency replication
only: no reject-versus-clamp attribution, no claim that any cap semantics is
correct, and no integration or enablement.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth,
N=36 still resolves a rare event coarsely. Exact UMI equality is the
declared molecule identity, bounded by existing collision/error pools. The
pooled estimate assumes exchangeability with v8 and is not binding. No
MiCall, container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim is made.

## Validation record

- independent verifier: PASS, problems [] (`verify-v17.json`);
- focused Python tests: 11/11 OK;
- `cargo fmt --check`: rc 0;
- `cargo test --locked --bin ivanka`: 221 passed, 0 failed;
- `benchmarks/reference_isolation.py`: PASS;
- `SEAL.sha256`: 147/147 verified before truth;
- bundle `SHA256SUMS`: generated over the evidence and verified (`sha256sum -c`).

## Next

Issue stays OPEN. The cap feature stays default-off; no integration or
enablement is proposed. This line has now independently replicated the
frequency with a larger panel; another repetition of the same question
would add little. Any further attribution or fix work needs a NEW
predeclaration. Nothing was merged, pushed to main or enabled.
