# Realistic cohort references (Intent 027, milestone 3)

Generator-only inputs. Never give these sequences to Ivanka or any other
assembler. manifest.json pins every file by SHA-256.

- HCV genomes from NCBI nuccore (retrieved 2026-12-21): AF009606.1 (1a, H77),
  AJ238799.1 (1b, Con1), AB047639.1 (2a, JFH-1), D10988.1 (2b, HC-J8),
  D17763.1 (3a, NZL1), Y11604.1 (4a, ED43), Y13184.1 (5a, EUH1480),
  Y12083.1 (6a, EUHK2).
- Contaminants: NC_001422.1 (phiX174, the Illumina spike-in) and
  NC_012920.1 (human mitochondrial genome).
- micall-regions-8458f9e5.json: the HLA-B seed and the NS5b region
  references of the frozen MiCall project catalog.
- read-profile-2x251-20261221.json: aggregate read statistics of the 198
  physical libraries (benchmarks/realistic/derive_profile.py).

## Cohort v1

`python -m benchmarks.realistic.cohort OUT_DIR` writes 242 cases: eleven
designs (HIV near-full-length, the HIV V3 amplicon, the HCV NS5b amplicon
for genotypes 1a to 6a, diploid HLA-B) at depths 5, 13, 30, 100 and 300,
with 2x251 and 2x301 reads, clonal (seed 0) and as a three-haplotype
quasispecies at 1% diversity (seed 1), plus one heavily contaminated sample
per design and read length. Read lengths, per-cycle qualities and amplicon
insert lengths come from the physical libraries; the parameters that no
real library calibrated are listed in `model.ASSUMPTIONS` and copied into
every case manifest.
