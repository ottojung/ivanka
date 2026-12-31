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
scoring it. This first version reports neither retired instructions nor the
other rivals; the locked scoring rule below needs both.

## Dry run

On 2026-12-21 the image ran on two physical benchmark samples on
marceline-dev with `--network=none` and returned only metrics: on a MidHCV
sample both arms scored 967 (IVA 164 s, Ivanka 54 s), and on an NFLHIVDNA
sample IVA scored 3,772 and Ivanka 3,783 (IVA 239 s, Ivanka 125 s).

For open synthetic cohorts only, `run.py --keep-consensus` also writes each
arm's final consensus table to `/output/consensus/`, so the cases can be
scored against their truth. It is never used on blind samples.

## Scoring rule (locked)

Founder decision, 2026-12-21 21:47 UTC: "for the hidden inputs, the
requirements should be the same as with open inputs." So every hidden
sample is scored as one more physical sample of the open benchmark, with
the same qualification catalogue ([qualifications.md](../qualifications.md))
and the same attempt, rerun and counting procedure (Intent 025):

- QA+ on physical samples: weighted dominance of covered final MiCall
  alignment over each rival, with the open benchmark's W(S) and M(S).
- QR0 and QR+: peak RAM per share of best output.
- QT0 and QT+: retired instructions per share of best output.
- QMET+: the six weighted diagnostics (exact read coverage, likelihood,
  continuity, k-mer recall, soft clips, and maybe-normalized alignment,
  which is 0 on every physical row).
- Each share and diagnostic is computed exactly as for an open physical
  sample (covered alignment over max(100, best), best NLL / NLL, unclipped
  share).

The rivals are the open benchmark's six: IVA, MEGAHIT, SPAdes, Haploflow,
Velvet and ABySS, each with its open-benchmark settings and limits. The
checks that need a known truth (QA0, synthetic hybrid alignment and the
synthetic share) have no hidden counterpart, because the hidden FASTQs are
real samples. Hidden and open samples are not pooled: the blind test passes
when every check above passes on the hidden samples alone.

### How a hidden run works

Founder decision, 2026-12-21 22:21 UTC: "so of course the rivals will run
on hidden inputs, too. but i don't see why wouldn't we just use exactly the
same podman images as for the open inputs." So the hidden run uses the open
benchmark's own images and runner, not a merged image:

- The seven frozen MiCall images of `benchmarks/assembler_bench/frozen_contract.py`
  (IVA, ABySS, Haploflow, MEGAHIT, SPAdes, Velvet and the frozen Ivanka
  image), plus the candidate's own Ivanka image, a COPY-only overlay on the
  frozen Ivanka image exactly as in an open campaign.
- Each sample runs once per arm through `benchmarks/expanded/p1_bounded_pilot_runner.py`,
  the open campaign runner: the same `micall analyze sample ... --denovo
  --all_projects` command, no network, 2 CPUs, a 4 GB memory limit and the
  same timeout; peak RAM from the same container-tree sampler; retired
  instructions from the same host-side cgroup counters
  (`benchmarks/kernel_accounting`), so the counters are read outside the
  container.
- Scoring, W(S), the six diagnostics and the qualification catalogue run on
  the sandbox host with the open benchmark's own code; only the panel of
  numbers (one row per hidden sample, one record per arm) and the
  qualification verdicts leave the sandbox.

One difference from the open physical rows: their rival rows are the
November 17 frozen checkpoints, which have no instruction counts, so QT0 and
QT+ compare no open physical row today. Hidden rival rows are measured fresh
and do have counts, so on hidden samples QT0 and QT+ do compare them.

What the sandbox host needs:

1. Podman with the eight images loaded, cgroup v2 delegated to the
   benchmark user, and hardware performance counters readable
   (`perf_event_open` on every CPU, as on marceline-dev).
2. A checkout of this repository at the candidate's commit with the
   benchmark Python environment, and no network for the containers.
3. Time and scratch space for seven MiCall runs per sample (six rivals and the candidate).

Running it. `benchmarks/blind/hidden_run.py` runs each hidden sample once
per arm with the open runner's exact command under the open fail-closed
guard (`p1_harness.run_prospective` with its own watchdog: the 4 GB
whole-tree limit, the wall limit, peak RAM only from a completed whole-tree
sample) and the open instruction counters, one arm at a time. Grants follow
Intent 025, classified as `p1_sanctioned_retry` does: a measured outcome or
an assembler failure stands; a harness fault counts for nothing and stops
the whole run (rule 7), and running the same command again resumes with
that arm's next grant; after five harness faults the arm is
`infrastructure_unavailable`:

    python -m benchmarks.blind.hidden_run SAMPLES RUN \
        --arm ivanka=IMAGE --arm iva=IMAGE ... --timer inside_container_timing.py \
        [--storage-conf storage.conf]

The timer must be the open benchmark's pinned in-container timer.

SAMPLES holds one folder per sample with one R1 and one R2 FASTQ; samples are
numbered in name order, so no name reaches the results. RUN keeps the MiCall
folders on the sandbox host. Then `benchmarks/blind/hidden_export.py` computes
the open diagnostics with the open functions, builds the panel (samples named
H0001, H0002, ...) and evaluates the catalogue:

    PX_EXACT_COVERAGE_MODULE=.../micall/utils/exact_coverage.py \
    python -m benchmarks.blind.hidden_export RUN OUT \
        --aligner minimap2 --aligner-sha256 SHA --aligner-version 2.28-r1209

The exporter retries the exact likelihood once at the larger budget, as the
open diagnostics do, and records a metric it cannot compute as missing
evidence. `verdicts.json` holds the work graph's own physical gates (P0, P2,
P3, P4 and P5: candidate runs, candidate metrics wherever rivals have them,
the diagnostic panel, evidence completeness, with the resolutions the open
procedure grants: an assembler failure as irreducible, a likelihood refused
at both budgets as not applicable) beside the catalogue's
qualifications. OUT also gets `panel.json`, `missing.json` and
`provenance.json` (commit, images, aligner and exact-coverage pins), numbers
and digests only; these are what leave the sandbox.

Dry run, 2026-12-22, on two open physical samples (R036 and R074) with the
frozen IVA image and the beta.1 Ivanka image: both covered-alignment scores
and every diagnostic (exact coverage, continuity, k-mer precision and recall,
likelihood, soft clips) equal the open benchmark's values, and retired
instruction counts agree within 0.04%.

The founder sets up the sandbox and the secret samples.

## One command on the sandbox host

Everything above runs from one file. On the benchmark host, at a clean
checkout of the candidate's commit:

    python -m benchmarks.blind.bundle ivanka-blind.pyz [--candidate IMAGE_ID]

writes `ivanka-blind.pyz` (about 1.5 GB): this source tree, a relocatable CPython 3.13 with
the benchmark requirements, the minimap2 2.28-r1209 release binary (the
open benchmark's aligner version; on sample R074 it gives the same
alignments as the Guix build), and the seven images of a hidden run in one
podman archive whose shared layers are stored once. Every member's SHA-256
is in the bundle's manifest; the builder checks each image's config and
layers by digest before it finishes. The candidate defaults to the last
measured build.

On marceline-dev `podman save` cannot export the frozen images: 63 test
FASTQ files (2.9 MB, test data that nothing runs) are gone from the folders
of four layers, so those layers no longer match their records. `--store`
reads the images straight from the overlay store instead and rebuilds each
layer's exact tar from its tar-split record; `--missing-files` supplies the
recovered files (from the uv git databases inside the same layers, MiCall
8458f9e5 and the Debian spades 3.15.5+dfsg-2 package), each checked against
the record's size and CRC64, and every layer against its diff_id:

    python -m benchmarks.blind.bundle ivanka-blind.pyz \
        --storage-conf CONF --store GRAPHROOT --missing-files RECOVERED

A new bundle for the same seven images, for example after a fix to the
scripts, can take the image archive from an earlier bundle instead of
reading the store again (`--images-from EARLIER.pyz`). The earlier bundle
must name exactly the same seven image IDs; the archive's digest is checked
while it is copied, and every image is verified again as usual.

Copy that one file to the sandbox host and run, as an ordinary user:

    python3 ivanka-blind.pyz SECRET_SAMPLES

with SECRET_SAMPLES holding one folder per sample (one `*R1*.fastq.gz`, one
`*R2*.fastq.gz`). Any Python 3.8 or newer starts it; `benchmarks/blind/launcher.py`
checks the digests and unpacks the bundled Python, source and aligner into
`./ivanka-blind-<commit>/`, and `benchmarks/blind/sandbox.py` does the rest:

1. It checks the host and lists everything missing at once, with the fix
   (Linux x86_64, rootless podman 4.4 or newer on cgroup v2,
   `kernel.perf_event_paranoid` at 0, disk space, the sample folders). It
   offers to apply the root fixes with sudo.
2. The open counters (`kernel_accounting`, a pinned guard source) need the
   benchmark host's cgroup layout: /sys/fs/cgroup is the run's own
   namespace root, owned by the user, with the user's processes in its
   `ordinary` leaf. A container set up like marceline-dev already has it.
   Elsewhere the run asks once to re-start itself with sudo in a delegated
   systemd scope, unshare its cgroup and mount namespaces there, mount
   cgroup2, and drop back to the user; nothing else on the host changes.
3. It loads the seven images into a private store under the work folder,
   checks every image ID (the rivals also against `frozen_contract.IMAGES`),
   takes the frozen exact-coverage source out of the candidate image and
   checks its digest, and runs one short container under the counters.
4. It runs `hidden_run` with every arm and `hidden_export` with the bundled
   aligner, and prints the gates and qualifications.

The scorer's frozen MiCall `projects.json` and exact-coverage source come
from the candidate image, checked against their digests
(`IVANKA_MICALL_PROJECTS` and `PX_EXACT_COVERAGE_MODULE`). A harness fault
stops the run as Intent 025 rule 7 says; it prints the cause, and the same
command resumes with that arm's next grant.

Only `./ivanka-blind-results-<commit>/` (verdicts.json, panel.json,
missing.json, provenance.json) is meant to leave the host. Running the same
command again skips what is done and resumes the hidden run. `--check`
checks the host and the images without running anything.
