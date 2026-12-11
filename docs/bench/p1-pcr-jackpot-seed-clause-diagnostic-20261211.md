# PCR-jackpot seed-gate clause diagnostic — 2026-12-11

Native-only synthetic diagnostic of the v4 NO-GO's dense-jackpot seed-1082
regression. No production behavior changed; the experiment feature remains
default-off and is not proposed for integration. No MiCall change.

Question: v4 measured OFF 8247.986785 -> ON64 6449.514764 (delta -1798.472021)
on `pcr_jackpot-jackpot-m520-s1082` while 15/16 dense seeds were exactly 0.00.
The per-molecule pair-count upper bound was 57, below cap 64. Which seed-gate
clause removes solid k-mers: the copy cap, distinct molecule, or distinct
coordinate?

The exact v4 case was regenerated and all four digests match the v4 manifest.
A temporary in-crate test (not committed) called the real pair loader and
`seed_counts::strand::collect` under the strand feature and classified every
inadmissible k-mer that OFF would have kept. Sealed binaries were then run at
caps 32/96/128 on the same case; outputs were sealed before truth was opened
and scored with the canonical single-truth `score_panel`.

At cap 64, 705 solid k-mers were inadmissible for seed 1082: 685 had a single
(molecule, coordinate) entry (max 56 copies), 20 had two molecules collapsed
onto one coordinate (max 49), and **none** failed the copy cap. The seed-1072
control showed the same pattern (559 single-entry, 22 coordinate, 0 cap).
ON96 and ON128 are byte-identical to sealed ON64 (digest `cf8754ac...`), while
ON32 differs and scores 8454.470370, better than OFF.

Conclusion: the dense regression is not a copy-cap effect; cap tuning cannot
change it. It is the conservative identity requirement doing its stated job
(one amplified molecule, or one coordinate observed from two molecules, does
not vouch for independent fragment evidence). Further improvement must change
the evidence model or coordinate definition under a new predeclaration.

Predeclarations: `PREDECLARATION-v5.md` sha256
`d0aeca8cc091a96fb6495f9b41242b2eeb9dacc6117a12f4372e535395e2d6c0`;
`PREDECLARATION-v5b.md` sha256
`30d1aa0a746d3e7950c000defbcf2b074a6f51b5b8796de611d906b1c0cd058c`.
Board POSTs failed with HTTP 507 during the run; the full evidence bundle
lives at
`/workspace/vqXsDnU1ApfSfpa3bjH154-possesses-x0Ksvf-v5-20261211/evidence`
on marceline-dev.
