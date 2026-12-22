# PEHaplo adapter-image design: corrections and current blockers (2026-12-21)

Owner: `agent-nOR5M2YWKo1tCZOsGUMTKJ-ingrowing`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `163523b477e8cc9a652cc446c5604a68700567b9`
`AGENTS.md` sha256 `5ff01de0...`; Intent 021 `9205af50...`; Intent 016
`12b3414a...`; Intent 018 `7fbc30ab...`; Intent 025 `eae6f724...`
Date: 2026-12-21
Status: **correction and blocker record only.** No PEHaplo image was built,
imported, tagged or run. No MiCall adapter branch was pushed. No benchmark
arm, container, PX-ADMIT grant, STOP, claim, lease, token, registry row,
receipt or image was written. Frozen MiCall is untouched. SAVAGE is
untouched (P3-deferred). All ten PX assemblers remain NONQUALIFYING.

This file records corrections to `PEHAPLO_ADAPTER_IMAGE_DESIGN.md` (kept
byte-identical as the preserved decision packet) and the exact reasons this
issue cannot yet produce an image, canary or PX arm. The independent
verification is `VERIFICATION_20261221.md`; its evidence is in
`verification-20261221/`.

## 1. Why no image, canary or arm was produced

Each item was checked in this run; none is a guess.

| requirement | observed state (2026-12-21) | evidence |
|---|---|---|
| owner license/redistribution decision | **absent**; the policy default is keep-blocked with the MIT Fermi-lite replacement active | `benchmarks/assembler_bench/exploratory_candidates.json` (`pehaplo` -> `source-only-infeasible`, `image_sha256: null`); complete board searched, newest PEHaplo entry still lists `pehaplo-license` |
| PEHaplo adapter branch | **does not exist** on `ottojung/MiCall`; live `git ls-remote` has no `bench/assembler-pehaplo` | run bundle `evidence/micall-branches.txt` |
| PEHaplo image in the pinned store | **does not exist**; no image name or config/label mentions PEHaplo in the exploratory store (`/workspace/ivanka-exploratory-podman-20261121/store`) or the default store | run bundle `evidence/store-search.txt` |
| PX-ADMIT grant / STOP / token | **none** for PEHaplo; `authorizations/` has no PEHaplo token | run bundle `evidence/authorization-search.txt` |
| exclusive worker window | **not usable by this task**: the PX/P1 service stack is live (armed watchdog, parallel-recovery monitor, exact-likelihood and read-support services). A nonblocking probe at 10:24Z found no exclusive holder at that instant, but any run must be admission-controlled through that stack and must not disturb the running cases. | run bundle `evidence/worker-state.txt` |
| canary selector | **not applicable to a new tool**: `px_canary.select_cases` requires a verifiable prior *failed physical receipt on the image being replaced* and an untouched synthetic case | `benchmarks/assembler_bench/px_canary.py` (`_prior_failure_case`, `_untouched_case`) |

The canary row matters for planning: a canary is a replacement check for an
already-registered image. A tool with no prior image and no receipts has no
canary-eligible physical case. Its first execution has to be a bounded
physical/synthetic **pilot** under a named PX-ADMIT grant and an owner-bound
STOP, not a canary.

## 2. Corrections to the design

These are the four findings from `VERIFICATION_20261221.md`, with the
action each one requires.

1. **Zero contigs is not a legitimate success.** `pehaplo.py:98-104`
   unconditionally runs `sga index Contigs.fa`, and sga v0.10.15 refuses an
   empty input file (`index.cpp:351-356`: `input file is empty`, then
   `exit(EXIT_FAILURE)`). The adapter contract must be: exit 0 implies a
   **non-empty** `Contigs.fa`; an empty file is recorded as the tool's
   failure. The existing adapter patch
   (`pehaplo-adapter-f99ad27.patch`, sha256
   `ceff708c89a137e8771bc15a224f87d45e742712e9d9d7ef7ab5cc58a8fcf726`)
   had the opposite contract,
   so it was corrected in a scratch clone of frozen MiCall `8458f9e5`:
   `assemble` now rejects an empty output with `RuntimeError`, and the test
   that asserted an empty success now asserts the rejection.
   Corrected patch sha256:
   `f28ad7c4a2fc4d02117d6cd0e0157314d1233ecc91596b1ebb28bf0d9f22540e`.
   Twelve adapter tests pass with the shared review virtualenv.
2. **networkx 1.11 needs `setuptools` and `decorator`.** `setup.py:16`
   imports setuptools, and `install_requires = ['decorator>=3.4.0']`;
   networkx imports decorator at run time. Add the buster pins
   `python-setuptools 40.8.0-1` and `python-decorator 4.3.0-1.1`.
3. **The optional `-correct yes` path needs `numpy` and `scipy`.** The
   adapter uses `-correct no`; either install `python-numpy 1:1.16.2-1`
   and `python-scipy 1.1.0-7` or state explicitly that the correction path
   is unsupported.
4. **`pygraphviz` is unnecessary.** Only `lib/Gen_graph.py` imports it and
   nothing imports `Gen_graph`; do not add it.

License scope note: Apsp `testutils.cpp/.hpp` carry GPL-3.0-or-later
notices and `testutils.o` is linked into the shipped `Apsp` binary. This
does not narrow or resolve the blocker; it means any future grant must
cover that component too.

## 3. What would unblock the next step

Exactly one owner decision comes first:

- `pehaplo-license: keep-blocked` (default, no action), or
- `pursue-explicit-grant` (a written grant covering PEHaplo **and** Apsp),
  or
- `approve-private-use` (named risk acceptor and a documented
  never-redistributed boundary), or
- an explicit SPDX grant.

If the decision is not keep-blocked, the sequence is: revise the design
with section 2's corrections; create the dedicated `ottojung/MiCall`
branch `bench/assembler-pehaplo` from frozen baseline `8458f9e5`; build and
attest the tool image; predeclare one physical and one synthetic pilot;
obtain a named PX-ADMIT grant plus an owner-bound exclusive STOP; run only
inside an idle exclusive worker window; publish the authentic receipts.

No claim of completion is made here, and the issue stays OPEN.
