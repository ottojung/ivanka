# Tadpole donor recipe (BBTools fb1a2727 + headless JRE)

Status: **the granted 2026-12-21 exclusive window rebuilt the donor and the
final adapter image as new identities and attested them in the lineage; the
canary and registry migration remain pending.** The historical donor
`localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de` (image ID
`2f20c908…`, manifest `sha256:322049b5…`) is no longer present (verified
2026-12-21, see the
[donor image loss note](../px-tadpole-donor-image-loss-20261221.md)). The
window rebuilt it as
`localhost/ivanka-exploratory-tadpole-donor:rebuild-20261221-7eaa09de`
(image ID `119081fe…`, manifest `sha256:46f6c928…`) and built
`localhost/ivanka-exploratory-tadpole:3fd7f695c378` (image ID `cf915c1e…`,
manifest `sha256:347c11da…`); `frozen_tadpole_lineage.json` records the donor
ID and final manifest. [The window
attestation](donor-rebuild-attestation-20261221.json) records both identities
and the JRE comparison. This directory is still not a benchmark image,
receipt or pilot: no canary ran and no registry row moved. The historical
donor's tool distribution was smoke-tested on 2026-12-14 (one 585 bp contig,
`sha256:96cadfad…`); [`donor-attestation.json`](donor-attestation.json)
records that identity and smoke. The full donor identity, the
exact rendered final-image argv and the gated canary plan are in
[`oci-admission-request.json`](oci-admission-request.json); that packet is a
request for the parent-owned exclusive window, not an admission. **It is
historical (2026-12-14) and must not be executed**: its render command names
the donor identity that was lost on 2026-12-21. The post-loss request
[`oci-rebuild-admission-request.json`](oci-rebuild-admission-request.json)
rebuilt the donor as a new identity first and kept every current build input
free of the lost identity; its `outcome` records the executed window. Check it
offline with `verify_tadpole_donor --rebuild-request`.

## Verified source identity

| Input | Pin | Verification |
| --- | --- | --- |
| BBTools source | `bbushnell/BBTools` `fb1a2727b7b4994ecae0ddc362d4ed8148307b20` | archive below extracts to the pinned tree; the 2026-12-11 audit did a full `diff -r` against a checkout of this commit |
| BBTools archive | `sha256:7eaa09de4cdab334fb7ed8d11c0ebb802cd5cab660a30bd48da0b94572b8a6fe` (132,214,896 B, 13,158 tar entries, 12,983 regular files) | cached at `/workspace/ivanka-exploratory-ten-20261121/native/tadpole-image/BBTools.tar.gz`; equals `frozen_tadpole_lineage.json` `tool_archive_sha256` |
| `tadpole.sh` | `sha256:2653ea21505d735443b5456b51bc1bab05f75b872f560044f3e255b7299cbff1` | equals the lineage `tool_script_sha256` |
| Committed classes | 7,401 `current/**/*.class`; manifest `sha256:1c7117859b6a08735f0bebfcdbc8ebfaa501d85941e2dfbd7bce533b484618db` | `LC_ALL=C find current -name '*.class' \| sort \| xargs sha256sum \| sha256sum` over the extracted archive |
| Frozen parent | image ID `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`, manifest `sha256:52e6bed1b52e2cb4c21cdde850b86e82caa96f05b82271978e9cae34305d5eff` | `benchmarks/assembler_bench/px_frozen_ten_attestation.json`; read back from the local store in this run |

The archive contains `resources/` (93 MiB) and `networks/` (2.1 MiB);
without `networks/` Tadpole aborts with
`IllegalArgumentException: Unreadable assembly network: ?tadpole_contig_rescue.bbnet`.
The extracted tree is 238 MiB.

## Why the archive's classes, not a source compile

The measured Tadpole pilot image (`c736c0c3…` / manifest `dd2a544a…`) was
built by extracting exactly this archive. Recompiling `current/**/*.java`
produces a different class set (the committed classes are stale against
source: 5 tracked classes are no longer produced and 4 new anonymous
classes are produced), so a source-built donor would be a *different tool*
from the one behind every existing Tadpole receipt. The donor keeps the
measured distribution bytes and attests them by manifest; a source-built
variant would need its own measurement campaign first.

## Measured pilot JRE identity

The measured Tadpole pilot image (`c736c0c3…`, manifest `dd2a544a…`) is the
only Tadpole image behind every retained receipt. Its top layer
(`sha256:97d11fdf…`) records the JRE that was actually installed when it was
built; [`pilot-jre-identity.json`](pilot-jre-identity.json) attests
`openjdk-17-jre-headless 17.0.21.1+2-1~deb12u1`, `default-jre-headless
2:1.17-74`, `ca-certificates-java 20230710~deb12u1` and `java-common 0.74`
(Java 17.0.21.1, Debian build). The values were read from the layer's
`/var/lib/dpkg/status` and `/usr/lib/jvm/java-17-openjdk-amd64/release`
without starting a container or changing the image store; `podman save`
cannot export this image because an inherited uv-cache file is missing from
the store, so the layer is read directly. The same layer's `/opt/BBTools`
re-derives the lineage pins: `tadpole.sh` `2653ea21…`, the 7,401-class
manifest `1c711785…`, and both `resources/` and `networks/` are present.

The donor installs `default-jre-headless` from the frozen parent's Debian
sources, so its JRE can move with a security update. After a donor build,
compare the recorded `/opt/jre-packages.txt` with this identity: a
difference is a recorded environment deviation, not silent equality, and
the JRE major must stay 17.

### Executed donor JRE record (2026-12-14)

The executed donor's `/opt/jre-packages.txt` (sha256
`acdea26448ee6f701d44d3f98850715aa9df549e9ce7eed5ff43cd069789f280`)
records `default-jre-headless=2:1.17-74` and
`openjdk-17-jre-headless=17.0.21.1+2-1~deb12u1`, equal to the measured pilot
identity, plus empty versions for known-but-uninstalled packages. Its
`dpkg-query` patterns (`default-jre*`, `openjdk-*`) do not record
`ca-certificates-java` or `java-common`, so
`verify_tadpole_donor --jre-packages` reports exactly those two
record-scope gaps. They are not version drift: the donor layer's
`/var/lib/dpkg/status` records both installed
(`ca-certificates-java 20230710~deb12u1`, `java-common 0.74`), the same
versions as the pilot identity. The JRE major remains 17. The record was
read from the donor's overlay layers without starting a container or
changing the image store.

## Offline pin verification

`benchmarks/assembler_bench/verify_tadpole_donor.py` cross-checks the donor
Containerfile's content pins against `frozen_tadpole_lineage.json`, the
frozen-ten parent attestation and the measured JRE identity. With
`--archive` it extracts the cached BBTools archive and re-computes the
script hash, class manifest and required directories; with `--jre-packages`
it compares a donor's package record. On 2026-12-13 the real archive passed
13/13 checks. The focused suite is
`benchmarks/test_tadpole_donor_preflight.py`.

## What the window must produce

1. Donor build from the pinned context (below), recording the exact JRE
   package versions from `/opt/jre-packages.txt` and `/opt/java-version.txt`.
2. `donor_image_id` (image ID) **and** its manifest digest from
   `podman image inspect`.
3. The final adapter image from that donor and adapter `3fd7f695`, using
   `Containerfile.assembler-bench`; record `final_image_sha256` in
   `frozen_tadpole_lineage.json`. The Tadpole plan tag
   `localhost/ivanka-exploratory-tadpole:3fd7f695c378` is currently free
   (the pilot is tagged `:frozen-8458f9e5`), unlike the Unicycler plan tag.
4. One physical and one synthetic canary from the frozen input manifest,
   then the registry migration recording both image ID and manifest digest.

## Exact build commands (window only)

```sh
CTX=/tmp/opencode/<agent>-tadpole-donor-ctx
mkdir -p "$CTX"
cp /workspace/ivanka-exploratory-ten-20261121/native/tadpole-image/BBTools.tar.gz "$CTX/"
cp docs/bench/px-tadpole-donor-20261212/Containerfile.donor-bbtools "$CTX/Containerfile"
export CONTAINERS_STORAGE_CONF=/workspace/ivanka-exploratory-ten-20261121/storage.conf
P="podman --root /workspace/ivanka-exploratory-podman-20261121/store --runroot /workspace/ivanka-exploratory-podman-20261121/run"

$P build --pull=never --file "$CTX/Containerfile" \
  --tag localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de "$CTX" \
  2>&1 | tee tadpole-donor-build.log

$P image inspect --format '{{.Id}} {{.Digest}}' \
  localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de
$P run --rm --network=none \
  localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de \
  sh -c 'cat /opt/java-version.txt /opt/jre-packages.txt;
         sha256sum /opt/BBTools/tadpole.sh; test -d /opt/BBTools/networks'
```

Then render the committed adapter plan with
`ASSEMBLER_TOOL_IMAGE=<donor manifest digest>` and
`TOOL_IMAGE_ID=<donor image ID>` (see
`benchmarks/exploratory_builds/plan.py`), build it, and capture
`podman image inspect` for the final tag.

## Native smoke

The executed donor was checked without a build, benchmark arm or registry
entry: under a shared (non-exclusive) `flock` on `.global-worker.lock`,
`podman run --rm --network=none --memory=2000000000` ran the fixed adapter
argv (`tadpole.sh in=R1,R2 out=… mode=contig k=62`) on 120 paired 100 bp
reads from a 600 bp deterministic random genome (seed 20261214; no
reference, truth or score). It exited 0 and wrote one 585 bp contig,
`sha256:96cadfad…`. The donor reports OpenJDK 17.0.21.1, the pinned
`tadpole.sh` `2653ea21…`, and both `networks/` and `resources/`. This is a
tool smoke, not a qualification measurement.

## Remaining work after the 2026-12-21 window

The granted window completed steps 0-2 on 2026-12-21 (see the
[window attestation](donor-rebuild-attestation-20261221.json)): the donor was
rebuilt as a new identity, the final tag was built and both identities were
attested in `frozen_tadpole_lineage.json`. What remains needs separate
authority:

1. one physical and one synthetic canary under a separate PX-B admission
   receipt (the canary gate stays plan-only until then);
2. the registry migration, a separate parent-owned step currently blocked by
   the savage-denovo PX-R040 policy decision.

The plan template already carries the exact recipe, hash guards and baseline.
The live PX supervisor holds `.global-worker.lock` shared and the standalone
launcher takes `LOCK_EX` for `--mode build`, so an agent cannot self-grant a
window; the 2026-12-21 one was granted by the parent owner on V9ro.

## Canary admission state (2026-12-21)

No canary has run, and PX-B cannot mint its admission receipt by itself. At
2026-12-21T16:04Z the exclusive global worker was held (20/20 non-blocking
`LOCK_EX` probes busy, active P1/IDBA-UD leases and containers, the armed PX
supervisor running), two foreign `STOP.<token>` sentinels were present and
the root `STOP` was absent. A canary window is parent-owned
(`V9roZ0y80gjXs7WrOCgNbH-moral`), and no grant names one; the only Tadpole
window grant (`px-tadpole-rebuild-2cfb0336-20261221T1430Z`) explicitly
excluded the canary.

Even under a granted window the current replacement contract cannot select a
Tadpole canary. `assembler_bench.px_canary` requires the synthetic canary to
be the first canonical case with no receipt and no attempt record at all
(`_untouched_case`), but all 464 synthetic cases already have a Tadpole
receipt on the measured pilot image `c736c0c3…` (454 success, 10 failure).
A prototype packet bound to the rebuilt lineage fails read-only with
`CanaryError: no untouched synthetic case for tadpole`; the physical
selection succeeds because 12 failed physical receipts exist on `c736c0c3…`.
The same limitation applies to every fully measured tool, so resolving it is
a contract decision for the parent owner (escalated to the founder if it
changes the scientific contract), not a silent code change.

The lineage now carries the `attested_build` identities the window recorded
(`final_image_id`, `final_image_tag` and the donor manifest digest), and
`frozen_tadpole_canary_plan.json` is the reviewed plan-only packet binding
them. `px_canary check` still fails at synthetic selection for the reason
above; the packet is not admission and selects no case.

Remaining owners: parent `V9roZ0y80gjXs7WrOCgNbH-moral` for the exclusive
window and the synthetic-case contract decision. With both decided, PX-B can
run exactly one physical and one synthetic canary and hand the result to the
separate parent-owned registry migration.

## Non-claims

The 2026-12-14 donor build and native smoke created no final adapter image,
canary, arm, registry entry, receipt, lineage field, STOP, lease or
frozen-MiCall change. The 2026-12-21 window later recorded `donor_image_id`
and `final_image_sha256` in `frozen_tadpole_lineage.json`; no canary, pilot,
registry entry or benchmark receipt exists for the rebuilt images. All PX
arms remain NONQUALIFYING.
