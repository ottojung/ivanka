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
`python -m benchmarks.realistic.score_hidden`.

### Which cases count

A case counts only when some rival reconstructs it (Intent 024: one rival
is enough as a witness). Each case is scored on one basis, the same for all
seven arms:

1. **MiCall consensus**, when at least one arm's final MAX consensus
   reconstructs the case (49 cases).
2. **Own contigs** otherwise: the contigs each arm's assembler gave MiCall's
   de novo step (`unstitched_contigs.csv`), scored with the same rule (184
   cases). This covers the cases where frozen MiCall makes no consensus
   (most cases at 30x or less) and those where it makes one too short for
   every arm alike (at 100x and 300x it covers about 0.82 of each truth for
   all of them).
3. **Not measurable** when no arm has a consensus or a contig (53 cases):
   frozen MiCall's `merge-mates` step fails on 2x301 reads before any
   assembler runs. These are not too hard; MiCall cannot measure them, so they are measured without its merge-mates step (below).

So a case is called too hard only when no rival rebuilds it from its own
contigs either. That leaves 30 too-hard cases, all at 5x and 13x. 203 cases
count.

An earlier scoring (PR 1325) used the consensus whenever any arm had one,
even a consensus that reconstructed nothing. That dropped 30 cases at 100x
and 300x as if they were too hard; on their own contigs Haploflow, MEGAHIT,
SPAdes and Ivanka each rebuild all 30.

### Results

Cases reconstructed, of the counted cases:

| Cases | Counted | Ivanka | IVA | Haploflow | MEGAHIT | SPAdes | Velvet | ABySS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2x251 at 1000x and 3000x (MiCall consensus) | 44 | 44 | 27 | 43 | 43 | 44 | 23 | 0 |
| 5x to 300x, MiCall consensus | 5 | 5 | 4 | 5 | 5 | 4 | 5 | 0 |
| 5x to 300x, own contigs | 154 | 98 | 34 | 130 | 139 | 127 | 54 | 44 |
| All | 203 | 147 | 65 | 178 | 187 | 175 | 82 | 44 |

- **Real-sample depths.** Ivanka reconstructs all 44 deep cases, as on
  beta 1, and SPAdes is the only rival that matches it. Its alignment score
  is never below IVA's on a counted consensus case. At 100x and 300x it
  reconstructs every counted case too.
- **Low depth.** On 56 counted cases a rival reconstructs and Ivanka does
  not, and all 56 are at 30x or less: all 16 counted cases at 5x, 29 of 36 at
  13x, 11 of 38 at 30x. On 12 of them Ivanka keeps no contig at all; on the
  rest one contig stops early, covering about 0.2 to 0.9 of a truth, where
  MEGAHIT and SPAdes cover 0.9 or more. 32 of the 56 are quasispecies cases
  and 24 clonal.
- ABySS ends as an assembler failure on 183 of 286 cases, SPAdes on 96.

So part 4's low-depth clause ("the candidate gives output wherever a rival
does") does not hold for 1efc0e23. Real MiSeq samples are thousands-fold
deep (first section), where Ivanka leads, so this is a gap on thin samples,
not on the depths MiCall sees today.

**Why Ivanka stops early at low depth.** A read helps extend a contig end
only when its whole overlap with the contig matches exactly, and the seed
walks need four such reads. At 13x one sequencing error hides a read, so
ends stop with one to three reads that all agree on the next base. A fix
that admits near-exact reads only at ends with fewer than four exact reads
rebuilds 19 of the 56 misses with no losses on raw contigs; it changes 909
of the branch's 1,412 locked outputs and is being measured on
maxloop/next (PR 1326). The sparse read index and the 5x seed floor limit
thin samples too and are not changed yet.

### The 53 2x301 cases, measured without merge-mates (2026-12-31)

Frozen MiCall trims the reads before `merge-mates` fails, and the trimmed
reads are in each grant folder (identical for all seven arms). Each rival
image's own de novo step, `micall.core.denovo.denovo`, was run on them with
an empty merged-contigs file (so no V3 amplicon seeds; only one case,
hiv_v3-r301-d300-s000, would have had any), under the same 4 GB memory and
time limits, with no network. On three measured 2x251 cases this gives
byte-identical contigs to the normal run's for every rival. Ivanka's de novo
step runs the Ivanka binary on the same trimmed reads with no options, so
the native candidate binaries were run directly the same way (this
reproduces the normal run's Ivanka contigs on every case at 30x and below).
Scoring is the own-contigs rule above.

51 of the 53 cases count (a rival rebuilds them); the two too-hard ones are
HIV near-full-length at 5x.

| Cases | Counted | Ivanka 1efc0e23 | Ivanka 8fd6512c | IVA | Haploflow | MEGAHIT | SPAdes | Velvet | ABySS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2x301, de novo only | 51 | 42 | 46 | 20 | 47 | 49 | 44 | 3 | 10 |

- 1efc0e23 misses 9: 1 of 1 at 5x, 3 of 3 at 13x, 4 of 6 at 30x and 1 of 22
  at 100x. 8fd6512c (near-exact overlaps at thin ends, PR 1326) misses 5,
  all at 30x or less, and loses none that 1efc0e23 rebuilds.
- ABySS fails on 29 of the 53; no arm timed out or ran out of memory.

These cases measure the assemblers, not MiCall: frozen MiCall itself still
cannot process 2x301 reads. With them, 254 of the 286 cases count.

The per-case results are in `realistic30/scores3.jsonl` and, for the 2x301
cases, `ivanka-fast/denovo301/scores301.jsonl` and `ivanka-*.jsonl` on
marceline-dev (synthetic cases only).
