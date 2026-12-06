# Distributed collinear split development champion — 2026-12-06

Development promotion only; formal P1 continues with its independently
pinned earlier candidate. No historical benchmark is rewritten.

Exact measured source `ec17e91bce919b7f7b70e377e7c5ff06022ea3e2`.
Native artifact SHA256
`dc6361636117a1864d80adf1937806d9f5716e302f5b69530ed2a9da404618e1`.
Portable overlay SHA256
`743d99daaf291ddc1847ad91b41c3c31c25b3d72b27c5d622077a6769d7434f1`.

A final fallback for long mosaics, using unique 15-mer anchor chains
distributed across both shorter paths in one orientation, retains at least
95% of baseline canonical 31-mers. Existing unique pair union and exclusive
support remain required. Bounded substitutions retain complete inward-facing
baseline witnesses; approximate or ambiguous placements cannot count as
exclusive support. The thresholds were selected using the development cohort
and are not independently validated. No truth, reference or expected length
is used in assembly.

All 758 fixed native inputs (464 original, 96 replacement, 198 physical)
completed: 756 byte-identical, two gains, zero regressions relative to PR962.
Equal strains s010 4993.771410775459 -> 9887.637434767885; minority s007
4997.925095964311 -> 9985.011872823816.

Frozen MiCall guarded overlays: equal_strains-s010 9885.574302933761
(100.749% of best frozen rival), sampled whole-container RSS 368852992 bytes
vs formal predecessor 370085888; minority_30pct-s007 9985.011872823816
(99.866% of best frozen rival), RSS 371404800 bytes. No matching formal
selected predecessor for the minority case; no RAM comparison claimed.

Full native screen SHA256 `5e9fb71abbeec861374be67284c88a8ad9ff13f39ddeaff852fdb37746a2e463`
at `/workspace/ivanka-development-20261206T0525Z/collinear-screen.jsonl`.
Publication request `b2fd20c0fda6924ef4743f681b367369f0b85d823ee667bf903daf637806f2f9`.
Independently verified signed snapshot `e8c3815c1a53ba1d9d6e788b167c829c50d8a46d` contains both
exact source/artifact rows H139 and H328. 196 Rust tests, canonical Clippy
and both CI jobs pass. Not a formal P1 pass or RAM dominance claim.
