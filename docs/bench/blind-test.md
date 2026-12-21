# Blind test (Intent 027, milestone 2)

The blind test measures Ivanka on samples nobody tuned it on. A remote
sandbox runs one podman image on secret FASTQ files and returns only
metrics. This page is the contract between that sandbox and the image, and
what is still needed before the first run.

## The image

`benchmarks/blind/Containerfile` builds the image from the frozen MiCall +
IVA image (`localhost/micall:minimal-8458f9e5-iva-20261117`) and the Ivanka
source at the same commit:

```sh
podman build -f benchmarks/blind/Containerfile \
  --build-arg BASE=localhost/micall:minimal-8458f9e5-iva-20261117 \
  -t localhost/ivanka-blind:<commit> .
podman save localhost/ivanka-blind:<commit> -o ivanka-blind-<commit>.tar
```

MiCall itself is unchanged except at its assembler boundary, which runs
either IVA (the original function, kept as it is) or Ivanka (the same
function as the benchmark's Ivanka image), chosen per run. For every sample
the full MiCall de novo pipeline runs twice: once with IVA, once with Ivanka.

## What the sandbox provides

- No network: `--network=none`.
- The secret samples, read-only, at `/input`: one folder per sample with
  exactly one `*R1*.fastq.gz`, exactly one `*R2*.fastq.gz` and, when known,
  `project_code.txt` holding the MiCall project code (for example
  `NFLHIVDNA` or `MidHCV`), as a sample sheet would give it.
- A writable, empty `/output`, and enough scratch space in `/tmp` for two
  MiCall runs of the largest sample (8 GB was enough for the benchmark's
  physical samples).
- Time: each arm stops after 2,400 seconds, the benchmark's safety timeout.

```sh
podman load -i ivanka-blind-<commit>.tar
podman run --rm --network=none --read-only --tmpfs /tmp:rw,size=8g \
  -v SECRET_SAMPLES:/input:ro -v RESULTS:/output:rw \
  localhost/ivanka-blind:<commit>
```

## What comes back

Only `/output/metrics.jsonl`, one line per sample, in folder name order:

| Field | Meaning |
| --- | --- |
| `schema` | `ivanka.blind.metrics.v1` |
| `sample` | position of the sample folder in name order |
| `r1_sha256`, `r2_sha256` | digests of the two FASTQ files, so the operator can tell samples apart without names |
| `iva`, `ivanka` | one record per arm |

Each arm record has `status` (`success`, `failed`, `timeout` or
`no_consensus`), `exit_code`, `seconds` (whole-pipeline wall time),
`peak_rss_bytes` (sampled process-tree peak resident memory) and, after a
successful run, `score` (best final MAX consensus local alignment score
against the frozen 33-reference panel, the score the benchmark's physical
alignment checks use), `consensus_count` and `aligned_consensus_length`.

No sequence, file name, folder name, reference name or log text is ever
written: the runner rejects any value that is not a number, a SHA-256 digest
or one of the fixed status words, and deletes each MiCall work folder after
scoring it. Retired-instruction counts are not reported, because a sandbox
cannot be assumed to expose hardware performance counters.

## Dry run

On 2026-12-21 the image ran on two physical benchmark samples on
marceline-dev with `--network=none` and returned only metrics: on a MidHCV
sample both arms scored 967 (IVA 164 s, Ivanka 54 s), and on an NFLHIVDNA
sample IVA scored 3,772 and Ivanka 3,783 (IVA 239 s, Ivanka 125 s).

For open synthetic cohorts only, `run.py --keep-consensus` also writes each
arm's final consensus table to `/output/consensus/`, so the cases can be
scored against their truth. It is never used on blind samples.

## Before the first run

The scoring rule is locked before the first blind run (Intent 027) and is
the founder's decision. The founder also sets up the sandbox and the secret
samples.
