# Collinear pair refinement development champion — 2026-12-06

Development promotion only. Exact formal P1 candidate and prior measured
checkpoints remain immutable and separately identified.

Exact measured source `ebbf662e80dc4420c6bf2b83337f14ecbd7eb87b`.
Native artifact SHA256 `9fe6ae1e3313965e35b8f751cd6af8203c9185d5700206bf425d52c9e3d9a05f`.
Portable overlay SHA256 `c74abe9ac254a0343b70376fc24d8088d209bbfeba12b5d4474e9090183a6233`.

Only refine an already accepted pair with less than 75% mutual collinear
anchor span. Alternatives must independently pass the original pair
selector's evidence thresholds, span at least 85% of each path and improve
span by at least 15 percentage points with distributed anchors. Preserve
at least 95% of original exact-pair union and baseline canonical k-mers.
The bounded paired substitution cost may increase at most 0.05 per
distinct observed pair. No truth, reference or expected length enters
selection. These thresholds are exploratory, not independent validation.

All 758 native inputs completed: 757 byte-identical to PR964, one gain,
zero losses. Complex mixture s000 8599.665786080877 -> 9805.760827403192.
Compared with PR962, there are three gains and 755 identical outputs.
All 198 physical and 96 calibrated replacements byte-identical.

Frozen MiCall guarded overlay on complex_mixture-s000 achieved
9805.760827403192 (102.026% of best frozen rival). Sampled whole-container
RSS 369885184 bytes vs earlier formal pair-cover 371240960 bytes. That
formal predecessor scored 4907.991316034322; not an immediate-parent
integrated memory comparison or RAM dominance proof.

Native screen SHA256 `92ef1c01373a0e7d567202a256d2ce7d2d3afaaecfb55013c7ed687b25a258f0`
retained at `/workspace/ivanka-development-20261206T0525Z/refine-screen.jsonl`.
Publication registration `e8ed62285ef3d92839f2166bbebab9a4c0b93f45282312e4f37e580e98a99af2`.
Signed snapshot `e8c3815c1a53ba1d9d6e788b167c829c50d8a46d` independently verified exact source,
artifact and case H049. All 197 Rust tests, canonical Clippy and both CI
jobs pass. No formal qualification claim.
