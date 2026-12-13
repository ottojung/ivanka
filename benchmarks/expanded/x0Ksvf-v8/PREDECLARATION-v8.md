# Predeclaration v8: read-id/pair-index defect in extension molecule support

Agent: SubQ Savant 1.4 Free (agent `jcDc7kAV8fgD7RCNVUkZ7M-note`).
Host: `marceline-dev` (verified by `hostname`; the issue places this P1 work
there). Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/jcDc7kAV8fgD7RCNVUkZ7M-x0Ksvf-seed-gate-20261213/ivanka`; no
shared checkout is edited.

Base: `work/x0Ksvf-cap-boundary-20261211` at
`b78b17df4952137f083ee7e81e422a1f4582ceee`. Experiment branch:
`work/x0Ksvf-extension-index-20261213`, first commit
`532702ca3e604716ae715e1d5344977d14f0c7cd` (Otto-signed; source fix and
focused tests only). This file is the second commit and was hashed before any
v8 case was generated or any v8 assembler arm ran.

## Origin of the hypothesis (sealed evidence only, no v8 data)

The preserved seed-1082 diagnosis (v4/v5/v7 bundles) established: OFF and
ON64 contigs have identical canonical 31-mer sets (9140 recovered, lost 0,
gained 0, 100% read-supported); the canonical delta is -1798.47 but the
rotation-normalized delta is -30.97; caps 64/96/128 are byte-identical;
splitting all UMIs removes the delta while splitting only the top molecule
does not. A later code review found that overhang ids are FASTQ read indices
(`overhang_view` returns `h.read / 2`, two reads per pair) while
`Reads.molecules` is stored once per pair: `molecule_ids` and `solid_support`
looked the ids up directly. The extension half of the molecule rule therefore
read a neighbouring pair's label or none, and `choose_with_molecules` fell
back to the ordinary consensus whenever the lengths disagreed.

## Hypothesis (falsifiable)

H-FIX: the extension molecule gate is effectively inert because of the
read-id/pair-index mismatch; indexing each read id to its own pair activates
the predeclared admissibility rule, which removes the rare repeat-copy path
exchange behind the seed-1082 class without suppressing independent-molecule
recovery.

Predictions, each falsifiable by the v8 measurements:

- P1 (identity): on a no-UMI case the corrected lookups still return no
  molecules, so FIX is byte-identical to OFF and BASE.
- P2 (positive control, consumed case, diagnostic only): on dense-jackpot
  seed 1082 FIX differs from ON64 and its canonical delta is at least -50;
  if FIX is unchanged from ON64, H-FIX does not explain that case.
- P3 (fresh dense safety): on the fresh dense-jackpot panel the mean
  FIX-minus-OFF delta is at least -50 and no case is at most -100.
- P4 (independent benefit): on the fresh independent-dense panel the mean
  FIX-minus-OFF delta is at least +50, every case is nonnegative and at
  least 11 of 12 are strictly positive.
- P5 (activity): at least one fresh-panel FASTA digest differs between ON64
  and FIX; without it the fix is unexercised and no GO is possible.

## Exact holdout cases (all fresh; no v4/v5/v6/v7 seed is reused)

Seeds already claimed by durable predeclarations found on marceline-dev are
excluded (900-1103, 1104-1151, 1116-1211, 1400-1407, 2048-2055, 3000-3017).
This predeclaration claims:

- Fresh dense-jackpot panel: `pcr_jackpot-jackpot-m520-s{8192..8203}`
  (12 cases; jackpot, 20000 pairs, 520 molecules, fixed 270-base inserts).
- Fresh independent-dense panel:
  `pcr_jackpot-independent-m520-s{8204..8215}` (12 cases; independent,
  520 pairs, 520 molecules, one pair per molecule).
- Identity no-UMI case: `pcr_jackpot-s8216` (2000 pairs, no UMI mode).
- Positive control (consumed, never a tuning input): the v4 dense case
  `pcr_jackpot-jackpot-m520-s1082`.

Case generation is the pinned `benchmarks/expanded/synthetic.py`
`generate_case` with `PCR_JACKPOT_UMI_MODE`; a regenerated case must match its
manifest read digests before use.

## Arms (79 executions, no retries)

| panel | arms | count |
|---|---|---|
| fresh dense-jackpot 12 | off, on64, fix | 36 |
| fresh independent-dense 12 | off, on64, fix | 36 |
| identity no-UMI 1 | base, off, fix | 3 |
| seed-1082 control 1 | off, on64, on32, fix | 4 |

`fix` is built from `532702ca` with `--features
umi-multimolecule-strand-experiment` (default cap 64). `base` is the pristine
base build; `off`, `on64` and `on32` are the sealed v4 binaries, reused only
after their recorded sha256 hashes verify:
base `7211e21a...`, off `3013ed38...`, on64 `bcc07bd5...`, on32 `a2c211b9...`.

Every invocation is the ordinary default CLI with an empty environment:

    env -i timeout 2400 prlimit --as=4000000000 --cpu=2400 \
      BINARY --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT.fasta

No seed, truth, label, audit, cap or reference argument is passed. Truth and
molecule labels never enter an assembly path. Outputs are sealed by sha256
before any truth is opened; scoring is post hoc with the unchanged canonical
single-truth `score_panel` (`benchmarks/raw_multitruth_alignment.py`, sha256
`59d4ed55...`). For a case, delta(arm) = S_arm - S_off; an empty FASTA is a
legitimate assembler outcome scored as zero.

## Binding decision rule (fixed now)

- G1 integrity: every arm exits 0 and is recorded; `SEAL.sha256` verifies for
  every nonempty output; arm records are unique; all 26 case manifests match
  the regenerated reads; on the no-UMI identity case BASE, OFF and FIX are
  byte-identical.
- G2 fresh-dense safety: mean delta(FIX) over the 12 dense cases >= -50 and
  every delta(FIX) >= -100.
- G3 not worse than ON64: mean(delta(FIX) - delta(ON64)) >= 0 and every
  delta(FIX) - delta(ON64) >= -100.
- G4 independent benefit: mean delta(FIX) over the 12 independent cases
  >= +50, every delta(FIX) >= 0 and at least 11 strictly positive.
- G5 activity: at least one fresh-panel FIX output digest differs from the
  ON64 output digest for the same case.

GO requires G1-G5. Otherwise NO-GO with each failing condition named; G5
alone failing is reported as `fix-not-exercised-on-holdout` (inconclusive, not
a GO). The seed-1082 control is reported exactly (OFF, ON32, ON64, FIX
canonical deltas) and never changes a threshold or a GO/NO-GO reason.

## Pinned source and harness hashes at hash time

- support.rs `2742298c610fbae10f805792bbc61a513e448b0cb68aa79682a2ec0b9a7749f1`
- support/tests.rs `78038ca5549eb2d8867792120efe7e56e1d775e2a4060cc1adfc18dad45fa64c`
- Cargo.toml `ab6f8251601e1c5dee6fa8c1e7e2321caf640de24b8db7b9b47ebde0ffb2d717`
- pcr_jackpot_umi_cap.py `c259319efdcd3f0b300fed3afd6ff020b64229c83f26e08eaa3ac40a11092cee`
- pcr_jackpot_umi_molecule.py `c557560a644eb62468edaf3875bc7d9a096696ca1e46bae67e036a70621e1590`
- pcr_jackpot_umi.py `86faf089f3f01d41ad58fc1787a7bc1faf513f3bd25f783dc917f0e0b297b93d`
- synthetic.py `4e1b380b1442164052213f93b9bc7b5cdb8c7792a412a5b3857434249bcae919`
- raw_multitruth_alignment.py `59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`

## Limits

Native-only synthetic experiment on one fixed HXB2-derived truth with one
insert length; no MiCall, physical data, integrated panel, qualification,
promotion or default-enablement claim. The positive control is a consumed
case and is diagnostic only. A GO supports keeping the default-off feature
branch as a better-evidenced experiment seam, never default enablement.
