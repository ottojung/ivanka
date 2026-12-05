# Frozen MiCall stitching: synthetic perfect-assembly oracle (2026-12-05)

## Scope and reproducibility

This is diagnostic evidence, not a qualification run. No assembler was executed, no benchmark arm rerun, and no frozen MiCall code, benchmark input, historical score, or terminal receipt changed. The canonical hybrid score remains unchanged.

The original synthetic reads and qualifying truth sequences were verified against the case manifests. The three retained candidate assemblies and their pre-/post-stitch outputs were replayed using frozen MiCall source commit `8511b5da2e85f76a2d13d2a4c311c78d915f2fa4`, candidate image `daa25883d0575fb940b70f28d3a8896feb5c4ff2275bdb78438897a5f2ff13b9`, and the image's Bowtie2 2.2.8 executable. The perfect-assembly oracle additionally used the frozen BLAST 2.12.0+ binary, reference database and genotyping functions. Source and database file hashes are recorded in the evidence. Reads were original, untrimmed FASTQs; the diagnostic did not reproduce the entire production preprocessing, consensus or clinical workflow. No merged-read contigs were introduced into the oracle inputs.

## Actual retained candidate assemblies

| Case | Mapped read ends, raw | After referenceless | After reference-full | Observed event |
|---|---:|---:|---:|---|
| complex_mixture-s012 | 19605 | 19605 | 10445 | Stitch, composite of two strains |
| complex_mixture-s015 | 19497 | 19497 | 13501 | Drop, dominant contig |
| minority_30pct-s012 | 20000 | 10463 | 9113 | Referenceless collapse, then reference-full split/drop |

Denominator 20,000 original read ends per case; standalone Bowtie2 counted unique read ends. All three frozen reference-full final output CSV rows and sequences were independently reproduced exactly, as were referenceless outputs (up to orientation). In the second case the dropped contig had 13,715 mapped read placements against 7,362 for the retained contig. Mapped placements are not unique ends; these counts are the frozen stitcher support inputs.

## Perfect assembly input, actual genotyping

Selected four predetermined seed indices (000, 004, 008, 012) in each of the three related-strain families. Both qualifying truths were supplied directly as contigs; this is not a random sample of the entire cohort.

| Case | Unmapped before | Unmapped after referenceless | Unmapped after reference-full | Contig counts (raw / referenceless / final) | Additional unmapped (pp) |
|---|---:|---:|---:|---|---:|
| complex_mixture-s000 | 216 | 216 | 1634 | 2/2/1 | 7.090 |
| complex_mixture-s004 | 66 | 66 | 1311 | 2/2/1 | 6.225 |
| complex_mixture-s008 | 614 | 2909 | 2909 | 2/1/1 | 11.475 |
| complex_mixture-s012 | 395 | 395 | 9732 | 2/2/1 | 46.685 |
| minority_30pct-s000 | 0 | 0 | 7338 | 2/2/1 | 36.690 |
| minority_30pct-s004 | 0 | 2470 | 2470 | 2/1/1 | 12.350 |
| minority_30pct-s008 | 0 | 1656 | 1656 | 2/1/1 | 8.280 |
| minority_30pct-s012 | 0 | 9537 | 10887 | 2/1/1 | 54.435 |
| equal_strains-s000 | 0 | 0 | 5373 | 2/2/1 | 26.865 |
| equal_strains-s004 | 0 | 3298 | 3298 | 2/1/1 | 16.490 |
| equal_strains-s008 | 0 | 2714 | 2714 | 2/1/1 | 13.570 |
| equal_strains-s012 | 0 | 6984 | 8225 | 2/1/1 | 41.125 |


All 12 perfect two-contig panels were reduced to a single final contig, 7 during referenceless stitching. Additional unmapped read ends ranged from 6.225 to 54.435 percentage points (median 15.03; mean 23.44). This is evidence of downstream loss independent of assembly accuracy, not an estimate of its prevalence in clinical data. The separate original three-case oracle also tested complex_mixture-s015: 431 / 431 / 3395 unmapped ends and 2 / 2 / 1 contigs.

These observations suggest that both stitchers need explicit preservation of distinct supported haplotypes; reference-coordinate containment alone is not a safe redundancy criterion. Future development should distinguish genuine redundant fragments from competing genomes and measure preservation of original read mappings as well as single-strain regression behavior. A simple global identity threshold or unconditional disabling of stitching is not yet justified. Any MiCall changes belong in a separate development environment and must not silently alter the frozen comparison.

## Potential historical raw-sequence recovery (not canonical)

Frozen `micall/core/denovo.py` counts FASTA headers and logs the count. `micall/drivers/sample.py` concatenates the raw FASTA first and the merged-read FASTA second. `micall/utils/fasta_to_csv.py` emits one sequence per record in order, possibly reverse-complementing it for genotype orientation. Therefore if the logged raw count equals the combined CSV record count, and this evidence is authentic for the same run, no additional merged records can be present.

A read-only inventory audit found 770 archive observations without FASTA with equal counts (out of 1552 archive observations), and 22 version observations without FASTA with equal counts (out of 203 matched version observations). Among 181 controls with native FASTA and a count, all 181 CSV sequence multisets matched exactly up to reverse complement. Twenty of the 22 missing version observations had a matching sealed log hash. None of the missing observations had both log and CSV hashes pinned to their original receipts. A further 16 archive controls with native FASTA had no unique log-count match. These are discovery inventory counts, not counts of distinct missing selected qualification arms.

Do not treat matching counts alone as an authenticated raw FASTA or publish reconstructed historical scores under the canonical revision. A future explicit recovery policy would need per-image source verification, trustworthy binding of both the log and CSV to the run, validation of duplicate records, sequence orientation and count, and independently reviewable evidence labels. Existing raw-file admission policy is unchanged. No reconstructed FASTA was materialized or added to any registry.

## Evidence

On marceline-dev: `/workspace/ivanka-policy-diagnostic-20261205T2326Z`.

The following SHA-256 hashes bind the local diagnostic scripts and results (not historical benchmark receipts):

- `frozen-source-verification.json`: `21de8a3033052ea0990fced9bea6c81aca591ea52b4a9d259ad6b465741d4b0a`
- `frozen_stage_trace.py`: `04cacea3564d7a7910a559ba7b21d47953ad9a9684fab59463896947c5aed43b`
- `frozen-stage-trace.json`: `35ac17e1904964c13aa3e9d39bf9c2d318601a5b5a59b332b8827af8bceb911e`
- `referenceless_trace.py`: `375fb1c597ab1c0b100d99e5f439d3bb57e99ca362168a9b5a1853a72820daf9`
- `referenceless-trace.json`: `3325cee4424c6c3bc17c3ff711885f889b5bbb15ac099b4fdffe7fd01dabeb2d`
- `remap_counterfactual.py`: `8e91757c0f534669814c4c5ec7949279e99aec641fa7ff2be16f3e2beb980d80`
- `remap-counterfactual.json`: `aca2ff300d25922b918ba0d416814acf0cbb9423dd9c9bd33617a34255c35e0a`
- `full_oracle_trace.py`: `a9bb7ebd730bef04ef577fbb8b289cfe721da01d1bcc98ef464068a614358497`
- `full-oracle-three.json`: `b1267b5e00f7c894e2e3e269d9fb2fa0e8f4fd1c4feca7251986e87f28a720a0`
- `full-oracle-systematic12.json`: `1d034a2e5b797d9f5474e64e227163e2da4bcdf875ecea7a1a2c4b782e00db55`
- `audit-count-recovery.py`: `7e489639ec2aad3c36c0b9b07fc8b822d9af45ae42bf323179108beedec77e3a`
- `count-recovery-audit.json`: `a459bac187c7e2ee66092756c2dfd4efa75260734cca1b6759c388e25fe3dcd2`
