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
