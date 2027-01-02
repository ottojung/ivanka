# Blind test (Intent 027, milestone 2)

The blind test measures Ivanka on samples nobody tuned it on. The hidden
samples stay on a host of their own; the benchmark runs there with exactly
the code that runs the open samples, and only numbers come back.

Founder decisions, 2027-01-02: "i want no difference between the code that
runs those blind samples and the current ones"; the results come back on
their own public branch ("Yes, public branch"); the images come from GitHub
Packages, and every benchmark takes them from there "uniformly, not
exceptionally".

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

## How a hidden run works

The hidden samples are one more physical cohort of the open campaign. Their
specification has the open `physical-spec.json` format (reads folder, file
names and SHA-256 of each R1 and R2) and lives only on the host; the runner
takes it by path and SHA-256 (`--physical-cohort`, `--physical-cohort-sha256`
of `benchmarks/expanded/p1_bounded_pilot_runner.py` and
`scripts/core_parallel_campaign.py`). Its cases are named
`physical-canary-B001`, `B002`, ... in a random order drawn on the host; the
list from B### to file names stays on the host. (H### are the synthetic
cases and R001 to R198 the open physical samples.)

Everything else is the open benchmark's own code and settings:

- `benchmarks/durable/campaign.py` runs one campaign per arm: the
  candidate (the newest build in `benchmarks/measured_builds.json`, taken as
  a retained image, checked against its signed measurement on the
  `benchmark-data` branch) and the six frozen rivals of
  `benchmarks/assembler_bench/frozen_contract.py` (`--calibration-rival`
  with the frozen attestation). Retries, the fail-closed guard, the
  independent watchdog, the 4 GB limit, the time limit and the instruction
  counters are the open ones (Intent 025).
- The images are pulled from `ghcr.io/ottojung/ivanka-benchmark-images`
  and checked by image ID (`benchmarks/durable/images.py`), as on
  marceline-dev.
- The collector (`version_publication collect`) scores each measurement
  with the open functions into a registry of its own
  (`ivanka-hidden-publication-registry`); a hidden row and an open row can
  never share a registry or a branch.
- The publisher (`branch_data publish-hidden`) signs a snapshot with the
  host's own key and pushes it to `benchmark-hidden`. It holds only B###
  names, numbers, image IDs and digests; the input and evidence digests are
  keyed with a secret that stays on the host, so they cannot be matched
  against known files.

## Setting up the host

From a clone of this repository, as an ordinary user with rootless podman:

    python3 -m benchmarks.durable.host setup /path/to/hidden-samples

with the samples folder holding each sample's `*_R1*.fastq.gz` beside its
`*_R2*` partner. The command checks the host (Linux x86_64, podman 4.4 or
newer on cgroup v2, `kernel.perf_event_paranoid` at 0, at least 10 CPUs) and
offers the one-time root fixes; lays out the storage root (default
`~/ivanka-bench`, shown at /workspace in a private namespace, as on
marceline-dev); installs the benchmark Python packages in a virtual
environment; pulls the images and the small pinned inputs; names the
samples; makes a signing key and a deploy key; writes the seven campaigns
and starts the services (the watchdog, the campaigns one after another, the
collector and the publisher). It ends by printing the deploy key, to be
added once, with write access, in the repository's Deploy keys settings;
until then the runs go on and the results wait.

`python3 -m benchmarks.durable.host status` shows where each arm stands.
Running `setup` again is safe: what is done is kept and the runs resume.

The realistic cohort's MiCall dispatch image (`benchmarks/blind/Containerfile`,
`run.py`) is a separate tool for open synthetic reads; it is not used for
hidden samples.
