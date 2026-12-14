# PX-C owner decisions: PenguiN memory policy and PEHaplo license

Owner: agent-OmP17TCawNKD23KaNbJPuH-detested
Issue: lOL3vqAAfepDN53KggHDNO-guest (kept OPEN)
Host: marceline-dev
Repository: https://github.com/ottojung/ivanka
Policy base: origin/main `ca74e89775fe32b511a33ce3b2af89e51df6f976`
Date: 2026-12-14

Status: **decision packet only; no owner grant exists.** This record asks for
exact decisions. It authorizes no build, container, benchmark arm,
PX-ADMIT/STOP/claim/lease/token, registry row, receipt, image or frozen-MiCall
change. All ten PX assemblers remain NONQUALIFYING and SAVAGE remains
P3-deferred.

## 1. PenguiN memory policy (bounded frozen stitcher)

Source packet: `docs/bench/pxc-stitcher-memory-20261212/`. The corrected rule
is implemented and tested at the branch containing this record:
`H=min(10GB,max(8GB,ceil(1.25P)))`, `W=floor(0.9H)`,
`A=max(16GiB,ceil(1.2V))`, `T=max(3600,ceil(1.1*S0)+900)`, with no Stage-0
address-space bound and an input-identity grant precondition. An absent,
incomplete or censored Stage 0 yields exactly the defaults
`H=8,000,000,000; W=7,200,000,000; A=16 GiB; T=3,600`.

Measured facts:

- Scaling curve: `inputs/stitcher-scaling.json` sha256
  `09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3`
  (five points: 20/50/100-abort9g/100/full contigs). No arm was rerun for this
  record.
- Completed exact-input Stage-0 attempt 3 (544 contigs): `P=6,451,040,256 B`,
  `V=22,914,629,632 B`, `S0=2,685.2 s`, 76 stitched contigs. The corrected
  profile on it is unchanged: `H=8,063,800,320 / W=7,257,420,288 /
  A=27,497,555,559 / T=3,854 s`; `W/P=1.125`, `A/V=1.200`.
- The benchmark watchdog clamps every requested wall to `2,400 s`
  (`benchmarks/fail_closed_guard/watchdog.py:32`, clamp at line 901;
  `watchdog_contract.py:120`; `copy_overlay.py:440`). The effective wall for
  the profile above is therefore **2,400 s**: 285 s below the measured
  stitcher alone and 1,185 s below stitcher + 900 s reserve.
- Fallback residual: the 16 GiB fallback `A` is 0.7497x the exact input's
  measured VSZ (shortfall 5,734,760,448 B).
- Container inflation is unproven: the only same-run cgroup/host ratio is
  1.007x, censored at 4 GB; the failed arm's ratio is >=1.53x on a different
  input. Downstream MiCall memory is unmeasured.
- The exact 544-contig input is not retained on this host. The predeclared
  input hash is `088a26ed...`; a grant precondition needs the input restored
  or the pilot's own assembly hash bound instead.

Decisions required (each is an owner decision, not an engineering default):

1. **Watchdog wall ceiling.** Either add the 2,400 s clamp to the reviewed
   grant-bound change surface (ordinary default unchanged), or reject it. If
   rejected, no pilot above 2,400 s exists for this stitcher.
2. **Profile.** Approve `H=8,063,800,320 / W=7,257,420,288 /
   A=27,497,555,559 / T=3,854 s`, or the explicit larger alternative
   `H=10 GB / W=9 GB`, or reject. Neither is a container sufficiency proof;
   only the admitted pilot measures the container need.
3. **Incomplete Stage-0 policy.** Refuse the pilot when Stage 0 is incomplete
   (because the 16 GiB fallback `A` is below the exact input's measured VSZ),
   or accept the fallback.
4. **Input binding.** Restore the exact input, or approve binding the grant to
   the pilot's own combined-contig sha256 after re-measurement.

If 1-4 are approved, parent V9ro issues exactly one named
`PX-ADMIT-...-penguin-H292-memory-pilot` grant with an owner-bound exclusive
STOP. No such grant is recorded on the issue.

## 2. PEHaplo license and redistribution

Source packet: `docs/bench/pxc-pehaplo-adapter-20261212/`
(`PEHAPLO_LICENSE_OPTIONS.md` sha256
`ad7297aa2581f96679e4d94d254fdb19000ff724f9f930958ce40b6a13d2224e`;
`PEHAPLO_ADAPTER_IMAGE_DESIGN.md` sha256
`94bbdc729e32dfd3bbc355331ba86e418bf8bb2a661b506f248272e7d99ecfa8`).

Exact facts, not a legal opinion:

- Pinned PEHaplo `eeb56432` has no LICENSE or COPYING file. The only
  statement is `pehaplo.py:7: __license__ = "GPL"` - no version, text,
  copyright notice or "or later" clause. The GitHub license field is null.
- Apsp `38893756`, which PEHaplo executes, has no license or copyright
  statement in any source file, and its GitHub license field is null.
- Dependency licenses at the pins are a mixed GPL-2.0 / GPL-3.0 / ISC / MIT
  aggregate.

Decision required: record exactly one of the packet's options before any
PEHaplo image build:

- **A** - written grant from the rightsholder covering both PEHaplo and Apsp
  (recommended by the packet);
- **B** - treat bare "GPL" as GPL-2.0-or-later;
- **C** - treat it as GPL-3.0-or-later from author intent;
- **D** - private-use-only image, never redistributed;
- **E** - keep PEHaplo blocked (current default; MIT Fermi-lite replacement
  remains active).

With no recorded decision the default is **E**. Option A is the only option
that resolves Apsp as well as PEHaplo.

## 3. What this record does not change

Frozen MiCall and the seven pinned images, the ordinary 4 GB resource policy,
any benchmark resource profile, the qualification algebra or gates, the PX
registry, and the SAVAGE P3 deferral. It records blockers and decision
requests only.
