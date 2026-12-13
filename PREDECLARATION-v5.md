# Predeclaration v5: repeat-copy exchange behind the dense cap-64 regression

Written and hashed BEFORE any v5 case is generated or any v5 assembler arm is
run. Implementation edits, unit tests and builds may run after this hash; the
mechanism, seeds, arms, metric and GO/NO-GO rule below may not change. Any such
change requires a new predeclaration.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: k091G7t08bIbeRZOQEU0Tb-hinges
- Host: marceline-dev (verified by `hostname`)
- Repository: https://github.com/ottojung/ivanka.git
- Base: branch `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df4952137f083ee7e81e422a1f4582ceee` (verified equal to
  `git ls-remote origin`). New branch: `work/x0Ksvf-cap-repeat-20261213`.
- Isolated clone: `/workspace/k091G7t08bIbeRZOQEU0Tb-hinges-x0Ksvf-repeat-20261213/ivanka`.
  No shared checkout is edited.

## Relation to the sealed v1-v4 experiments

- v1 `9438052e...` seeds 1008-1023: NO-GO.
- v2 `d355a95a...` seeds 1024-1039: GO, independently reproduced.
- v3 `8ed0bb3f...` seeds 1040-1071: GO, separating set [32,128,256,512].
- v4 `a8b86889...` seeds 1072-1103: NO-GO. B2 failed on jackpot-dense
  (mean -112.40): 15 of 16 seeds exactly 0.00 and seed 1082 -1798.47.

No v4 case, output or arm is repeated or rescored here. All seeds 900-1103
are excluded. This experiment reuses the sealed v4 harness (runner helpers,
arm execution, sealing, canonical scoring) and the exact v4 binaries, not any
v4 case or run record.

## Post hoc reading of the sealed v4 artifacts (no new arm)

Computed from the sealed v4 FASTA outputs and summary only, before this hash:

- Seed 1082 (jackpot-dense, cap 64): OFF 8248.0, ON64 6449.5, delta -1798.47,
  one contig each, lengths 9572 and 9602.
- The canonical 31-mer SET of the ON64 contig equals the OFF set exactly
  (9140 = 9140, lost 0, gained 0). The ON64 contig is not a rotation of OFF:
  it traverses a 402-base repeat copy twice and omits the other copy
  (432-base duplicated region). Its wrap-around junction cannot be aligned in
  one piece to the linear truth, so the best single local alignment loses the
  joined piece. That is the scale of the observed delta.
- The other fifteen dense seeds are exactly 0.00: twelve ON64 outputs are
  byte-identical to OFF, and three are reverse-complement/reordered variants
  with an identical canonical contig set (score-neutral by construction).

## Question and mechanism hypothesis

Q: is the seed-1082 cap-64 dense regression a cap effect (copy-count
rejection) or a path effect of the strand-invariant coordinate/admissibility
rule, and is the score loss the repeat-copy exchange seen above?

H (specific): the regression is a cap-independent repeat-copy exchange. The
gate requires two molecules at distinct coordinates; at repeat loci the
strand-invariant coordinate merges the copies' placements, so the seed order
can change even when no placement exceeds the cap. The resulting ON contig
keeps the same canonical k-mer set (same de Bruijn graph content) but may
traverse the repeat copies in a different order. A pure orientation flip is
score-neutral; an exchange changes the aligned extent and lowers the score.
Because the dense pool's per-molecule pair count is at most 64 (v4 measured
median 38, max 64), cap 64 is not binding, so caps 64, 96 and 128 must produce
byte-identical outputs on the same case.

## Fresh seeds and panels

All seeds are fresh and disjoint from every earlier panel (900-1103).

| pool | generator pool | pairs | molecules | seeds |
|---|---|---:|---:|---|
| dense (primary) | jackpot | 20000 | 520 | 1104-1151 (48) |
| control block | same cases | | | 1104-1111 (first 8) |
| identity I1: jackpot | jackpot | 10000 | 13 | 1104-1106 |
| identity I1: independent | independent | 13 | 13 | 1104-1106 |
| identity I1: coordinate-collision | coordinate-collision | 2000 | 2 | 1104-1106 |
| identity I2: no-UMI | pcr_jackpot | 2000 | - | 1104-1105 |

Fixed 270-base inserts (no insert range), exactly the v4 dense pool shape so
the result is comparable.

## Arms and execution

- BASE: pristine `d3fb50a5` binary; OFF: branch-tip binary with no features;
  ON64/ON96/ON128: branch tip with `umi-multimolecule-strand-experiment`,
  `umi-copy-cap-96`, `umi-copy-cap-128`.
- OFF and ON64 on all 48 dense cases. ON96 and ON128 on every dense seed whose
  ON64 output digest differs from OFF, plus the fixed control block
  1104-1111 (the ladder set is decided from sealed digests, never scores).
- BASE and OFF on the 9 I1 cases; BASE, OFF and ON64 on the 2 I2 cases.
- Invocation (all arms, all cases): empty environment, argv exactly
  `--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
  --output <arm-output>.fasta`. No seeds, audit, mas, cap or insert arguments.
  Native-only: no MiCall, no container, no integrated panel.
- Truth stays sealed inside each case during generation and running. All
  outputs are sealed by digest before truth is opened and scored.

## Exact inputs, truth and manifest identity

Frozen source at `b78b17df` (sha256):
- AGENTS.md `552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d`
- docs/intents/021-alignment-ram-qualification.md `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
- Cargo.toml `ab6f8251601e1c5dee6fa8c1e7e2321caf640de24b8db7b9b47ebde0ffb2d717`
- benchmarks/expanded/synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
- benchmarks/expanded/hxb2_truth.py `12bda7dc3d43bce9b0218d19135f18da967aaf8d381e1c44e20663cff13c5b6b`
- benchmarks/expanded/score.py `95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`
- benchmarks/raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`
- benchmarks/reference_panel.py `b8307caf141eb92eabcee92da22bac994904a8220194a91839387a555aef5c5e`
- benchmarks/expanded/pcr_jackpot_umi_cap.py `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`
- benchmarks/expanded/pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
- src/assembler/reads/load/seed_counts/strand/support.rs `5e4afc2843b7d6d64e4f6c75e1cea19b69583519f54b9ca58e037c301350a6b4`
- src/assembler/extension_helpers/choose/molecule/admissible.rs `4c138eb2409652a8947977e66abd0905c98c30eb08adde646ee565d24c3aedaa`

Reused binaries (sha256, verified in the sealed v4 SHA256SUMS):
- ivanka-base `7211e21ae4d0185420283f8ffa963178e0afc5ce0af327abd1ed8ff02eec3258`
- ivanka-off `3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd`
- ivanka-on64 `bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83`
- ivanka-on96 `5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664`
- ivanka-on128 `f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694`

Truth and manifest identity: synthetic_mode `pcr_jackpot_umi_v1`, truth model
`hxb2_truth.haplotypes(family, seed, revision=2)` (`truth_model_revision` 2,
`read_model_revision` 2, `score_model_revision` 2, schema
`ivanka.expanded.synthetic.hxb2.v2`). Every generated case manifest carries the
sha256 of `hidden-truth/haplotypes.fasta`, `hidden-truth/molecule-labels.json`,
`reads/R1.fastq.gz` and `reads/R2.fastq.gz`. Each manifest is checked against
the declared pool parameters (seed, pool, pairs, molecules, no insert range) and
each read digest is re-verified before any arm. The complete
`case-manifests.json` snapshot is written to the evidence root and its sha256
recorded on the board before the first arm; any mismatch aborts.

## Primary metric (truth opened only after sealing)

Per dense case: the canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` on the case's single haplotype and the
arm's contigs; S = 10000 * (best distinct contig local-alignment points) /
(truth length), symmetric in orientation, no stitching. `delta_c(s) =
S_ONc(s) - S_OFF(s)` on the same case. Runtime, contig counts, copy upper
bounds and truth 31-mer recovery are diagnostics only.

## Fixed structural classification (computed from sealed FASTA only)

For one OFF/ON pair, with canonical(seq) = min(seq, reverse_complement(seq)) and
canonical 31-mer sets:
- differing: the sorted raw contig sequences differ;
- orientation-equal: the sorted canonical contig sequences are equal (a pure
  reverse-complement or ordering variant, score-neutral);
- k-mer-equal: the canonical 31-mer sets are equal;
- exchange: differing AND k-mer-equal AND NOT orientation-equal.
- copy upper bound: per-molecule pair counts from the post hoc molecule labels,
  an upper bound on any (molecule, placement) copy count.

## GO / NO-GO rule (binding, fixed above)

G1. Integrity: I1 and I2 byte identity holds on every identity case; every arm
    exits rc 0; the SEAL covers exactly the produced outputs.
G2. Cap-independence: for every seed in the ladder set, the ON64, ON96 and
    ON128 FASTA outputs are byte-identical and `delta_96 = delta_128 = delta_64`.
G3. Path variation reproduces: at least 6 of the 48 dense seeds are differing.
G4. Graph content preserved: every differing seed is k-mer-equal.
G5. Orientation neutrality: every differing seed that is orientation-equal has
    `delta_64` exactly 0.
G6. Exchange regression: at least one exchange seed exists and has
    `delta_64 <= -100`.
G7. No unexplained regression: every seed with `delta_64 <= -100` is an
    exchange seed.

GO iff G1 AND G2 AND G3 AND G4 AND G5 AND G6 AND G7. Otherwise NO-GO with each
failing condition named. The rule is applied literally; no threshold is tuned
on this panel and the panel is not rerun under this predeclaration.

## Falsifiable predictions recorded before the run

- P1: G2 holds: caps 64/96/128 are byte-identical on every ladder seed, since
  the dense per-molecule maximum is at most 64.
- P2: G3 holds: path variation appears at roughly the v4 rate (4 of 16), so
  about 12 of 48, and every differing seed is k-mer-equal (G4).
- P3: G5 holds: orientation-only variants have delta exactly 0.
- P4: G6 holds: at least one exchange reproduces with a large negative delta.
- P5: G7 holds: no large negative delta occurs without an exchange.
- P6: the mean dense delta stays >= -50 (the v4 dense-survives margin).

## Explicit limits

- Native-only: no integrated frozen-MiCall panel, no qualification, promotion
  or default-enablement claim. The feature stays default-off and is not
  integrated here.
- Exact UMI equality is assumed to be original-molecule identity; this panel
  does not re-bound that assumption.
- The insert is a read-overlap estimate, not truth; only the fixed 270-base
  insert is used.
- The exchange classification is structural (same k-mer content, different
  path); it does not prove which traversal the truth prefers. Truth repeat
  content on exchange seeds is reported post hoc as a diagnostic only.
- Caps share the same OFF outputs, so ladder deltas are correlated; no
  cross-cap independence is claimed.
- A NO-GO is a bounded negative or inconclusive finding, not a failure of the
  assembler.

## Disclosed implementation activity before this hash

Source reading, hash verification, clone/branch setup, post hoc analysis of
already sealed v4 artifacts, and writing the v5 runner and its unit tests. No
v5 case has been generated and no assembler arm has run on a v5 case.
