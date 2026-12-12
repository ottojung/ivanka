# Assembler Bench data branch

The source branch and GitHub Pages contain only frontend and benchmark
software. The current public data lives in the same repository's
`benchmark-data` branch, in a single `snapshot.gz` file. No Skrynia
credential or endpoint is involved.

## Publication contract

The data branch is a rolling, signed, parentless snapshot. It is not a
development branch and must never be merged into main. The publisher
updates only this dedicated ref, using an exact expected-tip force-with-lease.
An unchanged logical snapshot produces no commit. This avoids recreating a
large data-only ancestry on the new branch; old GitHub objects may still
be retained by GitHub or other refs. Current and historical benchmark
results remain in the seven assets inside the snapshot.

The gzip frame contains a one-line JSON schema/length/digest header followed
by the exact UTF-8 bytes of all seven assets in fixed order (the literal v1
transport). One public, credential-free GET from raw.githubusercontent.com
supplies a consistent generation to the browser. SHA-256 checks detect
corrupt assets. The browser never receives Git credentials, and Pages does
not include result data. GitHub raw caching can delay visibility by
approximately five minutes. The 90 MiB compressed-file limit fails closed
before GitHub's file limit.

## Size bounds

Every bound is per frame or per value, never the whole document retained in
memory, and each one fails closed: 90 MiB for the compressed frame, 512 MiB
for the decoded frame, 16 MiB for one transported sample row, and in the shared
JSON scanner 32 MiB for one string and 16 MiB for one decoded value. The
compressed bound is also well below GitHub's file limit; none of these is an
available-space admission check.

## Transport generations

The frame is versioned. The v2 transport (schema
`ivanka.assembler-bench.branch-snapshot.v2`, stage 1) keeps the same seven
logical assets but may store the combined run's duplicated sample rows as
references to the physical/synthetic source rows, which remain the only
stored copies. A reader expands a reference to exactly the source row with
the cohort-prefixed alias and the defaulted family, then verifies the logical
byte length and SHA-256. A document that cannot be expanded exactly stays
literal, and the publisher defaults to stage 0; only an explicit
`--transport-stage 1` selects v2. The neutral publisher service forwards the
explicit setting `IVANKA_SNAPSHOT_TRANSPORT_STAGE=1` to that option; unset
or `0` keeps v1, and any unsupported value is refused before a cycle begins.
Change the deployed service setting only at a normal cycle boundary after
all live consumers and the deployed browser can read both formats. Revert
to `0` to publish a literal frame on the next changed logical snapshot;
readers must keep accepting both generations during rollout and rollback.
A transport-only change does not force a new signed data commit.

Readers must distinguish version skew from corruption. An unknown schema,
stage or encoding raises `UnsupportedSnapshot` (a `ValueError`): a
long-running consumer logs it, keeps its last validated groups and retries at
the next refresh instead of terminating. A digest, length, identity or JSON
failure remains a hard error. Old readers reject a newer frame, so every
consumer of the live branch tip must run a v2 reader before stage 1 is
enabled; the browser reader ships with the site and is likewise versioned.

## Publisher operation (marceline-dev)

The existing publisher lock and source/receipt validation remain in use.
The branch service creates a fresh private staging directory for each cycle,
restores the last signed branch snapshot, and runs the existing measurement
generators there. It validates the complete public data and vocabulary before
committing and verifies Git readback before advancing any registry pointer.
Failed cycles leave the prior published snapshot in place.

The stable service entrypoint runs
`neutral_bench_publish_branch_service.py --script <stable-shell-script> --stage-parent <existing-directory>`.
The shell script is source-controlled, but deployed outside its resettable
checkout. The existing Git identity and authorized signing key are used.
The source-controlled launcher `scripts/neutral_bench_publish_entrypoint.sh`
runs that supervisor with the cycle-attribution options below. The deployment
supplies `IVANKA_PUBLISHER_STAGE`, `IVANKA_PUBLISHER_SCRIPT` and the three
observation paths; the launcher refuses to start when one is missing, and
forwards explicit supervisor arguments unchanged.
Bootstrap is an explicit validated publish with a prior file containing
`absent`; the ongoing publisher refuses to bootstrap from an absent data ref.

The branch service can record every cycle outcome in an optional bounded
status file (`--status` or `IVANKA_PUBLISHER_STATUS`). With a cgroup v2
directory supplied (`--memory-cgroup` or `IVANKA_PUBLISHER_MEMORY_CGROUP`),
it reads hierarchical `memory.events` before and after the cycle, so a
signal return code is reported with its signal name and the `oom_kill`
delta on that same cgroup. The delta describes the cgroup, not the killed
process: it is evidence to correlate, never proof of which workload the
kernel selected. When a publisher log is supplied (`--publisher-log` or
`IVANKA_PUBLISHER_LOG`), the last non-empty line names the stage that was
running. Status updates are atomic and keep the last 20 cycles; they never
change retry timing, admission or publication behavior. An unreadable
source is reported as unavailable, never as zero.

## History rewrite

`scripts/rewrite_benchmark_history.py` removes only historical
`site/bench/data` trees and prunes data-only non-merge commits. It preserves
original authors, committers, timestamps (including offsets), messages, and
remaining topology. Re-signatures use the original OpenPGP signature packet
creation timestamp, or the original committer timestamp when the original
commit was unsigned; the mapping records which rule was used. These are new
signatures carrying historical metadata, not original signatures.

The script performs an isolated rewrite and never pushes. Retain a verified
original-history backup and the old/new mapping. Validate a standalone
filtered repository before publishing it as `main-new` only. The founder
owns the final cutover. Do not rewrite other existing branches or tags.
