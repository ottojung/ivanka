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
