# PREDECLARATION v15: which coordinate gate rejects label-independent sparse evidence?

Agent: `QrnulHjUYLf7yvieLlMRYa-giving` (SubQ Savant 1.4 Free).
Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Host: `marceline-dev` (`hostname` verified; this Ivanka P1 front is authorized
there). Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/QrnulHjUYLf7yvieLlMRYa-giving-x0Ksvf-split-gate-20261213/ivanka`;
no shared checkout is edited.

Base: `work/x0Ksvf-sparse-gate-20261213` tip `8e0a91ba` (the v14 study,
itself on the v12 gate-attribution tip `e4868e7e`, on the v8
extension-index branch `460afca9`, on the v4 tip `b78b17df`).
Work branch: `work/x0Ksvf-split-gate-20261213`.
`origin/main` `73f7e1d3` was fetched and `AGENTS.md`, Intent 021,
`docs/qualifications.md` and `docs/benchmark-specification.md` were read at
that tip.

This is a native-only, reference-blind, default-off experiment. It is not an
integration, enablement, qualification or MiCall-panel proposal.

## Recovery (read, not repeated)

The immediate predecessor v14 (`GXxluSRKjnF3xeE6A1Z4cR-harvard`) delivered a
hash-verified NO-GO with sole named reason `G3-ambiguous`: on sparse jackpot
with exact UMIs, molecule arithmetic plus cap alone (`u`) does not suppress
the amplified assembly, while either coordinate gate alone (`us` empty 8/8,
`ue` empty 7/8) does. Its one named smallest discriminating next experiment is
this one. No v14 case, arm or output is rerun or rescored.

Earlier context read from hash-verified bundles, not repeated: v10
molecule-identity specificity found that the cap responds to copies per
molecule, but the coordinate half can reject label-independent evidence;
sparse `SPLIT` seed 13020 assembled empty because every multi-molecule k-mer
had one coordinate. v10's own limits note that its base had the known
extension-gate overhang-index defect (overhang ids were read indices, labels
are per pair), which v8 later fixed (`532702ca`). v12 found the extension gate
dominates the dense 20000-pair path exchange; v13 found molecule majority
inert on balanced panels.

## Question

Hold the reads byte-identical and relabel only the `UB:Z` UMI header token so
that every pair becomes its own molecule (`SPLIT`, v10's construction). Then
the per-placement copy cap cannot bind: every `(molecule, coordinate)` has
exactly one copy, far below cap 64. Any suppression that remains is caused by
a coordinate gate, not by amplification arithmetic. Which coordinate gate,
the seed gate (`us`) or the extension gate (`ue`), rejects this
label-independent sparse evidence?

## Hypothesis (falsifiable)

The coordinate-difference requirement, not the cap, is what rejects
label-independent sparse evidence, and it is attributable to one gate. If
exactly one of `us`/`ue` still suppresses under `SPLIT`, that gate is the
label-independent rejector; if both do, the requirement is redundant and the
question stays ambiguous; if neither does, v10's `SPLIT` failure does not
reproduce at this base (after the v8 index fix).

## Truth-blind case set

All cases are generated deterministically from the pinned pool parameters;
the transform reads only FASTQ headers, never truth.

- Sparse PCR jackpot, `EXACT`: pool `jackpot`, 13 molecules, 10000 pairs,
  seeds `9100-9107`, via
  `benchmarks.expanded.synthetic.generate_case(..., umi_mode=PCR_JACKPOT_UMI_MODE,
  umi_pool="jackpot", umi_molecules=13)`.
- Sparse PCR jackpot, `SPLIT`: derived from the same-seed `EXACT` case by
  relabeling only the `UB:Z` token of both mates of every pair. Pair index
  `i` gets the canonical 12-nt base-4 encoding of `i`, skipping every value
  already present among the 13 original UMIs or already assigned (fallback
  `encode_umi(i + 1000000)`, hard error if that also collides). Read names,
  sequences and qualities are unchanged; the hidden truth directory is copied
  byte-identically; the derived manifest records `transform=SPLIT`, the
  source case and manifest digest, `pairs=10000`,
  `umi_molecule_count=10000` and the two new read digests. This is exactly
  v10's `split_labels`/`relabel_case` construction.
- No-UMI identity: ordinary `pcr_jackpot`, 2000 pairs, seed `9108`.

Freshness: all 148 durable `PREDECLARATION*` files under `/workspace`, every
`PREDECLARATION*` file on every `origin/*` branch, and the live issue text
were searched for the literals `9100-9108`; none contains any of them. Known
claimed ranges include 900-1103, 1104-1211, 1400-1407, 2048-2055, 3000-3017,
8192-8216, 9000-9012, 12000-12015 and 13016-13021.

Every `manifest.json` digest is verified before any arm. The SPLIT transform
is independently checked to differ from EXACT in the `UB:Z` tokens only.

## Arms, cap and binaries

Compile-time features only; there is no runtime cap, gate, seed or truth
argument. The primary cap is 64 in every arm.

| arm | cargo features |
|---|---|
| `off` | none |
| `u` | `umi-molecule-experiment` |
| `us` | `umi-molecule-experiment,umi-seed-coordinate-gate` |
| `ue` | `umi-molecule-experiment,umi-extension-coordinate-gate` |
| `use` | `umi-multimolecule-strand-experiment` (implies both gates) |

The five sealed v12 binaries are reused by sha256 from the hash-verified v14
evidence (same host, no rebuild; `git diff e4868e7e 8e0a91ba -- src/
benchmarks/expanded/synthetic.py benchmarks/raw_multitruth_alignment.py` is
empty):

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| u | `29217796e3cd1957bea31b38f264ba114cd90924f2d294638d2f760247be6626` |
| us | `954c11fcea653914678ba7a05ca81a0b1e68813930f03981e50a5e37e4619099` |
| ue | `0a7f3694a1d2fe0a5881bc70fa6b3aa8dd3b0b168abd4fc1f3c57b974cdabe12` |
| use | `2d2a195d9f1f976e12a53ec76505189da2f6dafa952ac3225eb404211b426aa3` |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT`, with an
empty environment, 900 s wall timeout, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and
no retries. Planned arms: 8 seeds x 2 transforms x 5 arms + 5 no-UMI = 85.

## Metric and sealing

All outputs are sealed by sha256 before truth is opened. Scoring is the
unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`), post hoc.
`delta(arm, transform, seed)` is the arm score minus the `off` score of the
same case. `D(arm, transform)` is the mean delta over the 8 sparse seeds.

`Suppresses(A,T)` means `D <= -100` and at least 7/8 per-seed deltas `< 0`.
`NotSuppresses(A,T)` means `D > -50`. A mean in `(-100, -50]` is undecided
and is never called attributed.

## Binding decision rule

- **G1 integrity**: 85/85 planned arms recorded exactly once, rc 0, output
  file present, SEAL 85/85 `sha256sum -c` passes; the five no-UMI arms are
  byte-identical; for each seed `off(SPLIT)` is byte-identical to
  `off(EXACT)`; every SPLIT case is verified to differ from its EXACT source
  in `UB:Z` tokens only, with 10000 distinct pair UMIs none equal to a source
  UMI and byte-identical hidden truth.
- **G2 reproduction**: `Suppresses(use, EXACT)` (sparse amplification
  suppression, v14) and `Suppresses(use, SPLIT)` (v10's label-independent
  failure). Failure name: `G2-unreproduced`.
- **G3 attribution**: exactly one of `Suppresses(us, SPLIT)` and
  `Suppresses(ue, SPLIT)` holds, and the other is `NotSuppresses`. The class
  is `M-seed` if only `us`, `M-ext` if only `ue`. Both suppressing is named
  `G3-ambiguous`; neither is named `G3-unattributed`.
- **G4 cap non-binding under SPLIT**: `NotSuppresses(u, SPLIT)`. With one
  copy per `(molecule, coordinate)` the cap cannot bind; suppression here
  would mean the labels or copy accounting are invalid. Failure name:
  `G4-cap-binding-under-split`.

**GO iff G1-G4 all pass.** Otherwise **NO-GO** with every failing gate named.
All per-seed deltas, contig counts, lengths, truth-31 recovery and copy
scales are reported descriptively whether or not binding.

## Predictions (non-binding)

- P1: `u(SPLIT)` is score-neutral (cap cannot bind).
- P2: `use(SPLIT)` suppresses (v10's failure reproduces at this base).
- P3: `us(SPLIT)` suppresses while `ue(SPLIT)` does not (`M-seed`), because
  the seed coordinate has at most 13 distinct fragment-relative positions
  while the extension coordinate is a per-read matched suffix length.
- P4: `off(SPLIT)` equals `off(EXACT)` byte-for-byte on every seed.

## Stopping and honesty rules

Cases are generated once and verified. Arms run once; a nonzero exit is
recorded, never retried. No arm, case or output is discarded. If a script bug
is found before the first arm, only the script may be fixed; pools, seeds,
arms, caps, metric, gates and verdict rule may not change after this hash.
Truth is opened only after every output is sealed. No threshold is tuned, no
feature is enabled by default and no sealed v14 work is rerun.

The board write endpoint has been returning Skrynia HTTP 507. The board post
is attempted exactly once; if it fails, this file's pushed commit is the
durable pre-arm record (same disclosed precedent as v10/v14), and the
handoff is preserved in the evidence directory.

## Limits

Native-only synthetic evidence; exact UMI equality is the declared molecule
identity. One insert length (270 nt) for the sparse jackpot pool and
HXB2-derived truth. No MiCall, container, physical data, integrated panel,
qualification, Psi, admission, promotion or enablement claim is made. The
feature remains default-off and is not proposed for integration.
