# PX-A Ray zlib donor window records (PX-A-ADMIT-20261222-02)

Nonqualifying PX development record. This is not a benchmark, pilot, canary
or qualification claim.

## Grant and window

- Grant: `PX-A-ADMIT-20261222-02`, full text sha256
  `dd76fa37539f6500be3e92585f5715122c0660da918605ef5be9dfc4c2edd963`,
  posted on `ufDFoYy9z1HfmToVwZNCyg-quickly` 2026-12-22T21:00:14Z.
- Window: `px-a-ray-zlib-donor-20261222T2100Z`; epoch
  `ray-zlib-donor-20261222T2100Z`; owner-bound STOP `ray-zlib-donor`
  (content `ray-zlib-donor\n`, sha256
  `980101b96bc51d5d46d9e5b4b6b6613c866923639034ddb6a0d9a1ce8d97a776`).
- Packets: `SHA256SUMS` sha256
  `d103efdf49282244b0b0be8a460e9472c85568071b4bacf657d529304c8c1e3a`.
- Boundary: `ivanka.px.exclusive-window.v1` at
  `/workspace/ivanka-exploratory-ten-20261121/state/boundary-evidence-px-a-ray-zlib-donor-20261222T2100Z.json`,
  sha256 `86e31d03e6a288ad402abcbd7444ff93689c644e2587159f95250dabb34519a8`,
  first `LOCK_EX` 2026-12-22T23:48:50Z (4-hour epoch). The boundary was
  recorded before any build. A Janise re-bin of the window directory at
  23:50Z interrupted the first driver; the directory was restored through
  the documented Janise restore path and the epoch resumed under a new
  `LOCK_EX` at 23:52:30Z. No arm was killed, stopped or edited.

## Check-only

- Pre-arm (`check-only-report.json` sha256
  `6634bc2b6a8111a2d9ef20fb5332362a02e142321e2a583f46ca00b8a54b3d49`):
  55/58. Every static pin passed, including `watchdog alive` with the
  restored independent watchdog pid 2506474. The three FAILs were
  transient pool activity only: 3 active worker leases, 3 pool claims and
  the PX supervisor's shared hold on `.global-worker.lock`.
- Post-arm (sha256
  `5f05cf771f1d24f01835a22f2d2d800d86aa3d2e77ca0c2c5e88e9e51b2044fe`):
  56/58. The two FAILs are the window's own `root STOP` and the resulting
  `pool admission_ready` false; zero active leases and the worker lock was
  free. The grant itself provides for arming STOP and draining arms (2 h
  bound) before the exclusive boundary.

## Native Ray build

- Ray `621dfe8454dc96d49f405e413cb759d3f48790b2`, RayPlatform
  `c8d9fe2e1347be299f2e74dd8a0fc278b5a02e16` (both HEADs verified).
- `make -j2 MPICXX=<recorded wrapper> HAVE_LIBZ=y`.
- ELF sha256 `482fe1bb900fe1f0c8cd6a544c29a299221b9e4514352cbe4f9eeb139f8df482`,
  size 47,331,824 B, mode 755. `ldd` resolves `libz.so.1`, OpenMPI 4, libstdc++,
  libc and the rest. The historical no-zlib ELF `3e93abc5` is untouched and
  remains inadmissible.
- Gzip read probe on the first 2000 R001 pair sets (R1 `69cf30fc`, R2
  `970b3263`, interleaved `99c95ea1`): rank counts 0/0/2000/2000 sequence
  reads, and `Contigs.fasta` completed (18,699 B, sha256
  `939a553b347146799d96808c3e41dedd40c38ba8d43ac5f326a48802dfe0e5ad`).
  The plain-input probe is not part of this record.

## Donor image (recorded at build time, never predeclared)

- `FROM` frozen parent `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`
  / `sha256:52e6bed1b52e2cb4c21cdde850b86e82caa96f05b82271978e9cae34305d5eff`
  (verified with podman inspect before the build).
- Donor image ID `16282165b7cf145e33009d207addeb8c4bb82472442c8fd6afeaf9b67b4d5d37`,
  manifest digest `sha256:e8dc0f6d125d625c979e334e0a1c33d87c2fcc6c385b3dcffbc2a41a1fda2c92`.
- In-image `DONOR-VERIFY: PASS`: Ray sha256/size/mode, sealed rootfs manifest,
  310 runtime files, and clean `ldd` for Ray and `mpiexec`.
- Receipt: `image-ray-donor-zlib-20261222.json` sha256
  `f4cec7a751d40088973260534c86b5d3fc4eb8ea41bf83d8638590cd5cbfda4c`
  at `/workspace/ivanka-exploratory-ten-20261121/receipts/`.

## Adapter

The frozen adapter recipe `9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88`
(parent `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`) is NOT built in this
record unless a later commit on this branch records a completed independent
review verdict on ufDF and its receipt. Grant stage 5 requires that review
before the adapter build.
