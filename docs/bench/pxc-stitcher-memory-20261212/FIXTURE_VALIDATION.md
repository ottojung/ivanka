# Fixture validation of the bounded stitcher runner

Owner: `agent-vo2opqFM4fj06jO63sfM9X-satin`
Issue: `lOL3vqAAfepDN53KggHDNO-guest` (kept OPEN)
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Date: 2026-12-15
Policy base: origin/main `10db915c46983c8f9ef7d6b19c951e26adcd1c3f`
(`a477d43` plus the reviewed Stage-0/teardown fix integrated in this run)
`AGENTS.md` sha256 `4fdf5217...`; Intent 021 sha256 `9205af50...`
Frozen MiCall `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`;
`micall/utils/referenceless_contig_stitcher.py`
`4ad49cba96e83522c78c77ba87b5e433c519b4ce6a893e9d63e8b152eec5315b`
(verified in a local read-only clone)
Status: **test and evidence tooling only.** No benchmark resource profile,
registry row, admission path, receipt, lease, STOP, image, frozen MiCall source
or PX arm changed. SAVAGE attention stays deferred to P3. All ten PX arms
remain NONQUALIFYING.

## 1. What this validates

`bounded_stitcher.py` bounds the *execution environment* of the frozen
stitcher. Its unit tests use small Python children; this record adds
deterministic fixtures and one run of the real frozen stitcher through the
bounded runner, so the transport, the process-tree accounting and the honest
failure modes are exercised end to end.

Every fixture is random ACGT generated from `FIXTURE_SEED = 20261215` by
`fixture_validation.py`: no clinical sample, reference genome, truth sequence
or benchmark score is involved. The fixtures declare input shape only; the
stitcher's actual output is recorded, never prescribed.

## 2. Declared memory bound

`fixture_validation.DECLARED_*` is the profile every fixture run uses:

| bound | value |
|---|---|
| hard sampled-RSS limit | 2,000,000,000 B |
| soft sampled-RSS limit | 1,800,000,000 B |
| address space (`RLIMIT_AS`) | 4,294,967,296 B (4 GiB) |
| wall | 120 s |

These are far above what the fixtures need; exceeding them would be a failure
of the bound, not a property of a fixture.

## 3. Fixtures

| name | contigs | bases | structural fact |
|---|---:|---:|---|
| `perfect` | 3 | 1,900 | unique genome, three exact 200 bp overlaps |
| `ambiguous-repeat` | 3 | 2,100 | one 300 bp unit appears in all three contigs (30-mer multiplicity 3; exact overlaps alone give at most 2) |
| `low-depth` | 2 | 440 | two short contigs with only a 45 bp exact overlap |
| `empty` | 0 | 0 | legitimate zero-contig input |
| `malformed` | not FASTA | 0 | invalid artifact |
| `absent` | none | 0 | path deliberately not created |

The fixtures are regenerated deterministically; the harness seals the exact
bytes it ran.

## 4. Canonical fixture tests (no MiCall dependency)

`test_fixture_validation.py` runs a deterministic FASTA consumer
(`fixture_consumer.py`), not the stitcher, and asserts:

- perfect input is transported byte-identically (`input_sha256` equals the
  generated fixture digest) and summarized (3 contigs, 1,900 bases, 30-mer
  multiplicity 2);
- the ambiguous/repeat fixture keeps every record name and length and has a
  30-mer in all three contigs (multiplicity 3);
- the low-depth fixture (45 bp overlap) runs within the declared bound;
- the empty fixture is a legitimate zero-contig success;
- the absent artifact is refused by `verify_input_identity` and by the CLI
  before any `status.jsonl`, `measure.json` or summary is created;
- the malformed fixture ends `child_error` with no fabricated summary;
- a 64 MiB soft limit stops a 256 MiB fixture child (`soft_limit`), so the
  bound is enforced and not merely recorded;
- a 32 MiB resident allocation is actually observed
  (`sampled_tree_peak_rss_bytes >= 32 MiB`) and stays below the declared
  soft limit.

Result: **11 tests, OK**.

## 5. Real frozen stitcher through the bounded runner

Command, at `nice 19` with `--no-idle-gate` because the shared pool was active
(`px_idle()` returned `(False, 'a podman PX arm is running')`; no arm was
touched, no lock or STOP was taken):

```
nice -n 19 python3 fixture_harness.py \
  --out evidence/fixture-validation-20261215 \
  --python /home/lubko/.local/bin/python3.12 \
  --micall <read-only MiCall clone at 8458f9e5> \
  --site-packages /workspace/qai-repo/repos/MiCall/.venv/lib/python3.12/site-packages \
  --no-idle-gate
```

The child command is MiCall's own CLI:
`python -m micall.core.contig_stitcher without-references INPUT OUTPUT`.

| fixture | in contigs | in bases | classification | exit | out contigs | out bases | output sha256 | peak tree RSS | peak tree VSZ | wall |
|---|---:|---:|---|---:|---:|---:|---|---:|---:|---:|
| `perfect` | 3 | 1,900 | success | 0 | 1 | 1,500 | `1a2d52354b426179…` | 68,796,416 | 1,530,966,016 | 2.776 s |
| `ambiguous-repeat` | 3 | 2,100 | success | 0 | 1 | 1,600 | `03f56d171b821673…` | 72,433,664 | 1,530,032,128 | 0.493 s |
| `low-depth` | 2 | 440 | success | 0 | 1 | 395 | `f9707a41dc868c6b…` | 66,506,752 | 1,487,118,336 | 0.478 s |
| `empty` | 0 | 0 | success | 0 | 0 | 0 | `e3b0c44298fc1c14…` | 64,155,648 | 1,467,957,248 | 0.452 s |
| `malformed` | not FASTA | 0 | child_error | 1 | 0 | 0 | `e3b0c44298fc1c14…` | 64,737,280 | 1,468,059,648 | 0.496 s |
| `absent` | none | 0 | child_error | 2 | no file | - | - | 64,307,200 | 1,467,957,248 | 0.415 s |

Full hashes, journals and logs are in
`evidence/fixture-validation-20261215/` (`summary.json` sealed by its own
`SHA256SUMS`).

### Honest observations

- **Bounded memory holds with wide margin.** The largest peak tree RSS is
  72,433,664 B, 3.6% of the declared hard limit; the largest VSZ is
  1,530,966,016 B, 35.6% of the 4 GiB address-space bound; the longest wall is
  2.776 s. No fixture run approached the declared bound.
- **Perfect input** merged three contigs into one 1,500 bp contig.
- **Ambiguous/repeat input** merged into one 1,600 bp contig, the length of the
  generated genome. One run is not a correctness proof for repeat resolution;
  the fixture exercises the path and seals the exact output.
- **Low-depth input** merged with only 45 bp of exact overlap, so the stitcher
  is not conservative at this scale.
- **Empty input** is a legitimate zero-contig success with an empty output.
- **Malformed input** makes the MiCall CLI exit 1 after a Biopython warning,
  but the CLI has already created an empty output file. Exit status is the only
  honest discriminator: an empty FASTA must never be read as success without
  it.
- **Absent artifact** is refused by `verify_input_identity` before anything is
  launched; MiCall's argparse independently exits 2 and creates no output.

## 6. Integration into the ordinary PX path

Not done, and not attempted: no PX-ADMIT grant exists and no benchmark
resource profile may change without a reviewed design and owner approval
(binding Founder decision: parallelization deployment does not itself
authorize changing benchmark resource profiles). The exact smallest
admission blockers, in order:

1. **Owner decision on the stitcher memory profile** (`approve-corrected` /
   `approve-10GB` / `reject`). No grant can be named without an approved
   profile, so this is the smallest blocker.
2. **Watchdog wall ceiling**: the deployed clamp is 2,400 s while the measured
   exact-input Stage-0 stitcher alone took 2,685.2 s; a longer grant is torn
   down unless the ceiling joins the reviewed grant-bound change surface.
3. **Exact pilot input**: the 544-contig input `088a26ed…` is not retained on
   this host; a grant must bind `sha256(pilot combined contigs)` and the input
   must be restored or re-measured after assembly.
4. **Named `PX-ADMIT-...` grant plus owner-bound exclusive STOP**: none
   exists. The 4 GB OOM canary must not be retried.

## 7. Proven and not proven

Proven: the bounded runner transports the fixtures unchanged, aggregates the
process tree, enforces the declared profile in a negative case, and records
honest outcomes for success, zero contigs, malformed and absent artifacts;
the real frozen stitcher runs inside the declared bound with wide margin.

Not proven: that the stitcher's container need fits any pilot profile (needs a
granted pilot), that repeat handling is correct in general (one fixture run),
or that any pilot above 2,400 s can run under the current watchdog.

## 8. Reproduction

```
cd docs/bench/pxc-stitcher-memory-20261212
python3 -m unittest -v test_fixture_validation        # 11 tests
# real stitcher evidence (needs a MiCall pin and its dependency environment)
nice -n 19 python3 fixture_harness.py --out /tmp/fixture-evidence \
  --python /home/lubko/.local/bin/python3.12 \
  --micall <MiCall clone at 8458f9e5> \
  --site-packages /workspace/qai-repo/repos/MiCall/.venv/lib/python3.12/site-packages \
  --no-idle-gate
```

## 9. Terminal handoff

```
[terminal-handoff]
state: needs-integration
owner: agent-vo2opqFM4fj06jO63sfM9X-satin
repository: https://github.com/ottojung/ivanka
branch: work/vo2opqFM-pxc-fixture-validation-20261215
artifact: fixture_validation.py, fixture_consumer.py, test_fixture_validation.py, fixture_harness.py, FIXTURE_VALIDATION.md, evidence/fixture-validation-20261215/ (30 files, own SHA256SUMS verified)
attempts: integrated the reviewed 10db915 Stage-0/teardown fix into main; generated deterministic nonclinical fixtures; added 11 fixture tests; ran the real frozen stitcher (8458f9e5, stitcher 4ad49cba) through the bounded runner on all fixtures
validation: test_fixture_validation 11/11 OK; full stitcher suite re-run; harness 6 cases, max peak tree RSS 72,433,664 B of the 2 GB declared bound, max VSZ 1,530,966,016 B of 4 GiB, max wall 2.776 s; evidence SHA256SUMS verified
next: review and integrate this branch; owner decisions in section 6 remain; issue stays OPEN
```
