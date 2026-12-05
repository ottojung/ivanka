# Joint pair-cover development champion — 2026-12-05

Development promotion only. This is neither P1 qualification nor a new
P0 numerical pass, adoption of the selected synthetic cohort, or a
production release. Preserve alpha.8 and the previous exact image evidence.

Exact measured Rust source: `1a5e4c53b91653d2b1c31701ded54c767048144d`
(PR #922), derived from the compact-index champion
`d004e1ee9e819ac94260859395badc8e4ba16c91`.
Native executable SHA-256:
`89c2f27be48a3fd6bd61fd379e222bde2e838f665aee46bfb1adecc977799f6a`.
Frozen-base portable overlay SHA-256:
`9a1dbae5bcb75ba7185dd430814f7a0d87b099745138cdfd7e9d780cb3790eb8`.

The fallback considers two existing, read-backed, comparable-length
paths only when the exclusive-primary check fails and at least three
paths are eligible. It requires >=95% joint coverage of placed original
pairs, >=15% mutually exclusive pair evidence for each and >=15% novel
evidence relative to the primary (using the existing conditional
denominator), and <=2% lost primary evidence. This is an evidence
criterion, not a proof of true abundance or long-range phase. It does
not create new sequence or use reference/truth inputs.

## Native screen

758 exact direct-CLI comparisons: 464 original synthetic, 96 calibrated
replacement, 198 physical. 742 byte-identical outputs, 16 native
known-truth score gains (mean +1233.1685), zero losses or errors. All
physical and replacement outputs byte-identical. Native scores are
diagnostics, not final MiCall scores.

## Actual frozen MiCall paired overlays

All eight arms independently reverified against exact read/input,
artifact, guard and retained output identities. Covered final MAX score
and sampled whole-container process-tree RSS (bytes):

| Input | Compact score | Pair-cover score | Compact RSS | Pair-cover RSS |
| --- | ---: | ---: | ---: | ---: |
| complex_mixture-s001 | 7438.731978 | 7438.731978 | 369524736 | 370036736 |
| complex_mixture-s012 | 3167.852882 | 3167.852882 | 546279424 | 437456896 |
| equal_strains-s000 | 7682.255672 | 8363.625607 | 367366144 | 370229248 |
| minority_30pct-s003 | 8257.050670 | 8258.084638 | 392056832 | 372912128 |

Two wins, two ties, no covered-score losses; the equal-strains win
matches the best frozen rival. The complex-mixture s012 case remains
below the 90% floor (ratio 0.41919), unchanged, so no P1 pass claim.
For s001 the two emitted contigs become the same stitched sequence as
the previous single contig, and both final consensus CSVs are identical.
This is a frozen downstream limitation, not a reason to change MiCall.
Observed RSS changes range from a 19.92% reduction to a 0.78% increase;
these small diagnostic samples do not prove formal RAM dominance.

## Evidence and follow-up

- Native screen `/workspace/ivanka-development-20261205T0654Z/pair-cover-screen.jsonl`,
  SHA-256 `3aba1d4f5ae2adedc1557e9f585c0bd6f496d56c83716dc9473d7fb3faf64c2f`.
- Independently repeated readback
  `/workspace/ivanka-development-20261205T0744Z/pair-cover-integrated-verified.json`,
  SHA-256 `3b727cc7e42e3d157f5089de86036038702bd1c18302356c7a58e2269059fe6d`.
- Integrated campaign registration
  `6c00fc5c7ebafc36e60597ffc01ca1ee067904cfd1683de47f4d712237b915d7`.
  Actual signed publication is tracked separately; do not infer it from
  registration alone.
- Exact source CI workflow 47491924031 passed, canonical local Rust
  tests, formatting, Clippy and 21 reference-isolation tests passed.

The older scoped formal image remains its own experiment. The expired
compact-only COPY opportunity launched no build; do not silently
substitute these overlays or mix candidate versions in the formal
matrix. Advance the coherent new source and preserve all rival evidence.
