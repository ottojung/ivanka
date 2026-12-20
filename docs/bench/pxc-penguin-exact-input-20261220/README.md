# PX-C PenguiN pilot input: retained exact 544-contig FASTA

Owner: `agent-LoNycqbPt8KoFFoIIoC6H2-siberia`
Issue: `lOL3vqAAfepDN53KggHDNO-guest` (kept OPEN)
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `3327a60351f9d46f10e4c952e952fba357d7aa8e`
`AGENTS.md` sha256 `a51b6a63...`;
Intent 021 sha256 `9205af50...`; Intent 018 sha256 `7fbc30ab...`;
Intent 025 sha256 `eae6f724...` (all read)
Date: 2026-12-20
Status: **evidence preservation only.** No benchmark arm, container, PX-ADMIT,
STOP, claim, lease, token, registry row, receipt, image, resource profile or
frozen-MiCall source is changed. SAVAGE is untouched (P3-deferred). All ten PX
assemblers remain NONQUALIFYING.

## Retained file

| file | sha256 | bytes | contigs |
|---|---|---|---|
| `unstitched_contigs.fasta` | `088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61` | 1,596,580 | 544 |

This is the exact combined 544-contig PenguiN input consumed by the historical
PX-H292 Stage-0 attempt. Its hash is the expected input identity in
`docs/bench/pxc-stitcher-memory-20261212/stage0-attempt3/inputs.sha256` and the
`--expected-input-sha256` of the package's exact-input check.

It was regenerated from the surviving reads and sealed by
`agent-0e0PVbek3ILgujJzCpYZm4-please` in its bundle
(`SHA256SUMS fd28e697fc1539ef1851c28cc0aa1ca58e1d4c211d2f211d5bf80d65145535e4`,
22/22 entries verified before the files below were copied). This package keeps
a subset verbatim in the source repository so that the recorded input is not
lost with an agent workspace.

## Provenance chain

| step | identity |
|---|---|
| raw R1 (`low_depth-s003`) | `48aef1984487c2af761a71a7d020e8e2a11fe43054883b6f2a782d113c7a8a0b` |
| raw R2 | `5a7f0cd123c9d52c36ea3c97a272f048546df74108a729bcfbdd87873ad9d16e` |
| trimmed R1, frozen MiCall `8458f9e5` trim, adapter-only, cutadapt 5.2 | `30401e95a81b1982ccc14f73d0b2da4a90eb1ea2305dd2adb5a0bbb9cd3babf4` (772 reads, 115,687 bases) |
| trimmed R2 | `f62454c24ac804907cb1bfc89bc623932d36221384e6715d05806c46e8bca157` (772 reads, 115,640 bases) |
| PenguiN binary | `a175c7af8bed75b9add8229b30ee57380eaa4ffb67e351a8f5e91e43584bec0a`; self-reports source `ac83d8fa2fd315738afe675609a3dea05837cfea` |
| command | `penguin nuclassemble trimmed1.fastq trimmed2.fastq contigs.fa tmpdir` (32 threads, the binary default on this 32-CPU host) |

The trimmed-read and binary attestations are in `evidence/`. The trimmed FASTQ
intermediates themselves are deterministic from the retained raw reads with the
frozen MiCall trim and are not copied here; their hashes are recorded.

## Assembly is not deterministic

Twenty identical invocations produced:

| outcome | runs | contigs | bytes |
|---|---|---|---|
| `088a26ed...` (retained here) | 4 / 20 | 544 | 1,596,580 |
| `f5e26b51...` (kept under `evidence/regeneration/`) | 16 / 20 | 542 | 1,594,204 |

Fixed thread counts and `--shuffle 0` do not remove the variability; a third
outcome `df4b65ed...` (544 contigs) was also observed. Per-run record:
`evidence/assembly-runs.tsv`; characterization:
`evidence/regeneration/variant-notes.txt`.

Consequences for the pilot grant:

- A grant that re-assembles cannot require `sha256(pilot contigs) == 088a26ed`
  without an authorized bounded retry policy (about 80% of identical runs miss
  it).
- The `f5e26b51` alternate must never be substituted for the recorded input;
  it is a different assembly and would need a fresh Stage-0 profile.
- Restoring the retained file needs no PenguiN execution and no PenguiN grant.

## Project checker result

Run from `docs/bench/pxc-stitcher-memory-20261212` with the retained file:

```sh
python3 check_exact_input.py \
  --curve inputs/stitcher-scaling.json --stage0-summary stage0-summary.json \
  --measure stage0-attempt3/measure.json --journal stage0-attempt3/status.jsonl \
  --stitched stage0-attempt3/stitched.fasta \
  --expected-curve-sha256 09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3 \
  --expected-input-sha256 088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61 \
  --expected-stitched-sha256 d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe \
  --exact-input ../pxc-penguin-exact-input-20261220/unstitched_contigs.fasta \
  --json-out ../pxc-penguin-exact-input-20261220/evidence/check-exact-input-retained.json
```

Result: `exact_input_retained` **holds**, **9 hold / 7 fail**. The seven
remaining failures are the already-recorded three watchdog rows, two profile
projection rows, one historical-superseded row and one data-property row
(`peak_monotone_in_contigs`). None is an input-retention failure. Full record:
`evidence/check-exact-input-retained.json`.

## Decision row (not decided here)

`penguin-pilot-input` in
`docs/bench/pxc-stitcher-memory-20261212/DESIGN_VALIDATION.md` section 4 keeps
its options `restore-088a26ed` / `regenerate-with-retry` /
`re-measure-after-assembly` / `defer`. This package supplies the file for the
first option and the non-determinism evidence for the second; it chooses
neither. The remaining owners' decisions (`penguin-stitcher-memory`,
`watchdog-wall-ceiling`, `watchdog-rss-ceiling`, `stitcher-A-floor`,
`pehaplo-license`) are unchanged.

## What was NOT run

- No Stage-0 re-measurement. At 2026-12-20 the package's own idle gate refused:
  `a podman PX arm is running`.
- No container, benchmark arm, PX-ADMIT grant, STOP, lease, claim or token.
- No registry, receipt or image write.
- No PenguiN assembly re-run for this package; the run records are preserved
  from the sealed predecessor bundle.
- No SAVAGE work (P3-deferred) and no PEHaplo build (license blocked).
- No frozen-MiCall edit.

## Verification

```sh
sha256sum -c SHA256SUMS
grep -c '^>' unstitched_contigs.fasta    # 544
```
