# Realistic cohort, first results (Intent 027, milestone 3)

Generator: `benchmarks/realistic` (main d3690de), cohort v1 plus the deep
2x251 tier: 286 cases. Eleven designs (HIV near-full-length, HIV V3, HCV
NS5b for genotypes 1a, 1b, 2a, 2b, 3a, 4a, 5a, 6a, diploid HLA-B), clonal
(seed 0) and three-haplotype quasispecies at 1% diversity (seed 1), plus a
heavily contaminated sample per design and read length. Read qualities,
insert sizes and overlap come from an aggregate profile of the 198 physical
samples (all 2x251); the 2x301 quality tail is an assumption.

Both arms ran inside frozen MiCall through the blind benchmark image
(`localhost/ivanka-blind:57889bc`: frozen MiCall 8458f9e5 with IVA, and the
beta.1 Ivanka build 4980781), with no network. Scores are the reference-panel
alignment of the final MAX consensus; reconstruction is
`benchmarks/realistic/score.py` (every truth at frequency >= 0.15 covered to
fraction >= 0.9 at identity >= 0.5).

## Real-sample depths (1000x and 3000x, 2x251)

The 198 physical samples hold a median of 22,000 to 45,000 read pairs per
project, thousands-fold coverage, so these 44 cases are the ones that match
real runs.

| | IVA | Ivanka |
| --- | --- | --- |
| Cases reconstructed (of 44) | 27 | 44 |
| Cases with a MiCall consensus | 42 | 44 |
| Cases where the arm scores below the other (no consensus counts as below) | 20 | 0 |

- On every clonal case both arms give the same score.
- On 15 quasispecies cases IVA's consensus covers only part of the genome
  (0 to 0.89 of each truth) while Ivanka's covers 0.94 to 1.0. On HCV 4a
  IVA gives no consensus at all.
- HLA-B: the first runs gave no MiCall consensus with either arm, because
  the merged blind image ran MiCall without `--all_projects`, and frozen
  MiCall then skips the HLA-B seed. The open benchmark's command has that
  option, and the merged image now does too. Rerun 2026-12-22 with the
  open runner and images (`benchmarks/blind/hidden_run.py`: frozen IVA
  image and the beta.1 Ivanka image), all 4 HLA-B cases give a consensus.
  Ivanka reconstructs all 4 (0.95 to 0.98 of each allele, identity 0.99 to
  1.0) and IVA 2 (0.83 to 0.93 of each allele), and Ivanka's alignment
  score is higher on each (1309 to 1365 against 1150 to 1286). The table
  above includes them.
- Run time: Ivanka is within a few seconds of IVA on clonal cases and slower
  on quasispecies cases, where it assembles the whole genome that IVA does
  not (HIV near-full-length at 3000x: 996 s against IVA's 371 s). Peak
  memory is the same or lower except where IVA stopped early.

## Low depth (5x to 300x)

- Frozen MiCall makes no consensus for most cases at 300x or less with
  either arm (2x251: 96 of 121 cases neither, 22 both, 3 Ivanka only).
- Frozen MiCall's `merge-mates` step panics on 301-cycle reads ("index out
  of bounds: the len is 502 but the index is 525", `src/main.rs:153`), so 53
  of the 121 2x301 cases fail in both arms. MiCall is frozen; the 2x301 cases
  are for the assemblers' own output only.
- Ivanka's own output at 5x and 13x: beta.1 gives output on 7 of 88 cases.
  The thin-sample seed floor (maxloop/next bf1ad4f) gives output on 54 of 88,
  mean best-truth 31-mer recall 0.30 (0.04 before), with every output 31-mer
  in the truth except two near-full-length 2x301 13x cases, which already gave
  wrong output before the change.

## When milestone 3 is done

Intent 027 asks for realistic reads and coverage that widen the benchmark
before more tuning on the 662 cases, and for a fix for low depth. The
milestone is done when all four parts hold.

1. **The cohort covers what the intent names.** It has 2x251 and 2x301
   reads, homopolymer-aware indel errors, contamination from real
   sequences (phiX and human mitochondria), three-haplotype within-patient
   diversity, HCV genotypes 1a to 6a, diploid HLA-B, and depths from 5x to
   3000x. `benchmarks/realistic` rebuilds every case byte for byte. This
   holds since main d3690de.
2. **Its cases are locked.** The CI output lock holds every case up to 300x.
   This holds since main 37660e1.
3. **It is scored like the open benchmark.** The founder's rule for the
   hidden inputs ("the requirements should be the same as with open
   inputs") applies here too. The realistic cases run through frozen MiCall
   with the same seven podman images as the open inputs, rivals included.
   A case counts only when some rival reconstructs it (Intent 024).
   Where frozen MiCall makes no consensus for any arm (most cases at 300x
   or less, and the 2x301 cases its `merge-mates` step cannot read), the
   arms are compared on their own output against the truth instead, with
   the same `score.py` rule.
4. **The candidate is measured on it.** The build that goes on to the
   ModelCore milestone has results on every counted case, in the same form
   as the deep 2x251 table above, so the simpler core is measured against
   them. On low-depth cases, the candidate gives output wherever a rival
   does.

Parts 1, 2 and 3 hold. Part 4 holds on the deep cases and fails at low
depth: see the next section.

## All seven assemblers, candidate 1efc0e23 (2026-12-31)

All 286 cases ran through `benchmarks/blind/hidden_run.py` on marceline-dev
from 2026-12-29 to 2026-12-31, in four shards, with the seven open-benchmark
images: frozen MiCall 8458f9e5 with IVA, ABySS, Haploflow, MEGAHIT, SPAdes
and Velvet, and the candidate 1efc0e23 (image `bbe1d6e6`, signed
`v0.1.0-alpha.13`). They were scored with
`python -m benchmarks.realistic.score_hidden` (main 2638712c): each arm's
final MAX consensus where any arm has one ("consensus", 79 cases), and
otherwise each arm's own contigs as MiCall's de novo step kept them
(`unstitched_contigs.csv`, "contigs", 154 cases). On 53 cases (2x301, where
frozen MiCall's `merge-mates` step fails first) no arm has either, so no
case there counts. A case counts when some rival reconstructs it (Intent
024): 173 of 286.

Cases reconstructed, of the counted cases:

| Cases | Counted | Ivanka | IVA | Haploflow | MEGAHIT | SPAdes | Velvet | ABySS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2x251 at 1000x and 3000x (MiCall consensus) | 44 | 44 | 27 | 43 | 43 | 44 | 23 | 0 |
| 5x to 300x, MiCall consensus | 5 | 5 | 4 | 5 | 5 | 4 | 5 | 0 |
| 5x to 300x, own contigs | 124 | 68 | 17 | 100 | 109 | 98 | 53 | 41 |
| All | 173 | 117 | 48 | 148 | 157 | 146 | 81 | 41 |

- **Real-sample depths.** Ivanka reconstructs all 44 deep cases, as on
  beta 1, and SPAdes is the only rival that matches it. Its alignment score
  is never below IVA's on a counted consensus case.
- **Low depth.** On 56 counted cases a rival reconstructs and Ivanka does
  not, and all 56 are at 30x or less: all 16 counted cases at 5x, 29 of 36 at
  13x, 11 of 38 at 30x, none of 34 at 100x. On 12 of them Ivanka keeps no
  contig at all; on the rest its contigs cover only part of the genome
  (typically 0.2 to 0.9 of a truth), where MEGAHIT and SPAdes cover 0.9 or
  more. 32 of the 56 are quasispecies cases and 24 clonal. The thin-sample
  seed floor (bf1ad4f) is already in this build.
- **At 300x**, MiCall makes a consensus for every arm but it covers about
  0.82 of each truth for all of them, so none of those cases counts.
- ABySS fails on 183 of 286 cases (its 4 GB cap and its exits), SPAdes on
  96.

So part 4's low-depth clause ("the candidate gives output wherever a rival
does") does not hold for 1efc0e23: on 30x and below, MEGAHIT and SPAdes
reconstruct far more of these cases from their own contigs. Real MiSeq
samples are thousands-fold deep (first section), where Ivanka leads, so this
is a gap on thin samples, not on the depths MiCall sees today. It is the
next assembly work for this milestone; ModelCore (the simpler core) should
be measured against this table too. The per-case results are in
`realistic30/scores2.jsonl` and `cases2.tsv` on marceline-dev (synthetic
cases only).

