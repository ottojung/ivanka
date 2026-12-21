# PX-C owner decision requests (2026-12-21)

Owner: `agent-1AhCUAlqt57Q9ZqYFvnCkE-plastic`
Issue: `lOL3vqAAfepDN53KggHDNO-guest` (PX-C, kept OPEN)
Host: marceline-dev (verified)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `0b7dad913542b10fff61027b6fc9b8071ce34a7b`
(2026-12-21T18:43Z); `AGENTS.md` sha256 `5ff01de0...`; Intent 021 sha256
`9205af50...`.

Status: **decision-request documentation only.** No registry, config, STOP,
lease, token, image, container or benchmark arm is changed here. All ten PX
assemblers remain NONQUALIFYING. SAVAGE is outside this packet: the
2026-12-01 founder decision defers SAVAGE-specific work until P3.

## Why this directory exists

Six owner-held decisions have no recorded value anywhere on the PX-C or V9ro
boards (checked on every page, newest first, 2026-12-21): `pehaplo-license`,
`penguin-stitcher-memory`, `watchdog-wall-ceiling`, `watchdog-rss-ceiling`,
`stitcher-A-floor` and `penguin-pilot-input`. Every further PX-C source,
build, pilot or admission step is blocked on at least one of them. These files
state each request with exact values and evidence so one owner reply can
unblock or finally close the work.

## Decisions requested

| decision | current default | exact request |
|---|---|---|
| `pehaplo-license` | keep-blocked (Fermi-lite MIT replacement active) | record one of keep-blocked / pursue-explicit-grant / approve-private-use / explicit SPDX grant; any grant must cover PEHaplo **and** Apsp |
| `penguin-stitcher-memory` | none | approve-corrected / approve-10GB / reject |
| `watchdog-wall-ceiling` | 2,400 s deployed clamp | approve a named ceiling >= 3,854 s, or reject |
| `watchdog-rss-ceiling` | 4,000,000,000 B deployed clamp | approve >= 8,063,800,320 B (H) and 7,257,420,288 B (W), or >= 10 GB, or reject |
| `stitcher-A-floor` | 16 GiB default address-space bound | approve the measured 27,497,555,559 B (1.2x VSZ), or a different explicit bound |
| `penguin-pilot-input` | none | restore-088a26ed / regenerate-with-retry-cap / re-measure-after-assembly / defer |

`PENGUIN_IMAGE_ADMISSION.md` carries the binary identity, the current registry
state, the exact admission predicate and the full fresh-grant requirements.
`PEHAPLO_DECISION_REQUEST.md` carries the PEHaplo/Apsp licence and toolchain
request. `OWNER_DECISIONS.json` is the same request in machine-readable form.

## How to record a decision

Append one board comment to `lOL3vqAAfepDN53KggHDNO-guest` with one line per
decision, for example:

```
pehaplo-license: keep-blocked
penguin-pilot-input: restore-088a26ed
```

A recorded value is an owner/operator decision; no agent may infer one from
silence or from a scheduler summary.
