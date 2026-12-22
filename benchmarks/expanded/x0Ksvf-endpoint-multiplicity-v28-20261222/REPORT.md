# v28: UMI-free pair-identity multiplicity on the sealed v27 probes

Binding predeclaration
`benchmarks/expanded/PREDECLARATION-endpoint-multiplicity-v28-20261222.md`
sha256 `52112b613c30e21c41da2e0aa604fa9889e35badeac6d6965a20e66a38788602`. This report summarizes; the
hashed file governs.

## Recovery-first

No assembler arm ran. The sealed v27 verdict
(`9c6080fe31ed2db432d0d7ad4a36808ee8bd1f1c56b3d9dea80a06bb43006219`) and manifests
(`c72b6e081ff3b2ff16847ddf285bbb7b597dd9e305e4fc03125d18524048b91e`) are read-only inputs; the 12
declared cases were regenerated one at a time and accepted only on exact
read/truth digest equality with those manifests (V1), then deleted.

Runner history: The first runner execution stopped INVALID on a runner-side metadata check that compared the requested pairs to the generated pairs; the independent pool caps its library at its 520 molecules, so that check (not part of the predeclared V1 digest gate) was false. Every predeclared digest and row-replay comparison matched in that execution. The binding rerun keeps the predeclared gates and thresholds unchanged.

## Validity

{
  "V0_sealed_inputs": true,
  "V1_case_identity": true,
  "V2_row_replay": true,
  "V3_umi_identity": true,
  "V4_stratum_structure": true,
  "V5_read_pairing": true,
  "V6_controls": true
}

## Results

F probes (K_F = 7):

| seed | span | sealed category | pairs | D20 | dup5 | D12 | D25 |
|---|---|---|---|---|---|---|---|
| 26007 | 5582-9615 | INDEPENDENT | 211 | 2 | 0.0000 | 2 | 2 |
| 26010 | 6228-9621 | INDEPENDENT | 183 | 2 | 0.0000 | 2 | 2 |
| 26013 | 32-704 | INDEPENDENT | 29 | 1 | 0.0000 | 1 | 1 |
| 26015 | 18-896 | INDEPENDENT | 42 | 2 | 0.0000 | 2 | 2 |
| 26015 | 8285-9477 | INDEPENDENT | 68 | 2 | 0.0000 | 2 | 2 |
| 26016 | 9115-9580 | INDEPENDENT | 19 | 2 | 0.0000 | 2 | 2 |
| 26018 | 25-3476 | INDEPENDENT | 153 | 2 | 0.0000 | 2 | 2 |

Z probes (K_Z = 10):

| seed | span | sealed category | pairs | D20 | dup5 | D12 | D25 |
|---|---|---|---|---|---|---|---|
| 26007 | 0-1500 | INCONCLUSIVE | 12019 | 784 | 0.9686 | 787 | 784 |
| 26008 | 0-1500 | INCONCLUSIVE | 12037 | 789 | 0.9683 | 791 | 786 |
| 26009 | 0-1500 | INCONCLUSIVE | 12041 | 787 | 0.9679 | 789 | 784 |
| 26010 | 0-1500 | INCONCLUSIVE | 12034 | 784 | 0.9673 | 788 | 783 |
| 26012 | 0-1500 | INCONCLUSIVE | 12035 | 786 | 0.9661 | 787 | 784 |
| 26013 | 4000-5500 | INDEPENDENT | 12035 | 788 | 0.9685 | 791 | 785 |
| 26014 | 4000-5500 | INDEPENDENT | 12035 | 784 | 0.9621 | 785 | 782 |
| 26015 | 4000-5500 | INDEPENDENT | 12047 | 784 | 0.9651 | 788 | 782 |
| 26016 | 4000-5500 | INDEPENDENT | 12040 | 860 | 0.9669 | 862 | 859 |
| 26018 | 4000-5500 | INDEPENDENT | 12055 | 786 | 0.9660 | 789 | 786 |

Scores: {"fE": 0.0, "sepE": 1.0, "zE": 1.0}

Repair subset (v27-`INDEPENDENT` Z rows): 5/5 endpoint-AMPLIFIED.

Controls:

- `pcr_jackpot-clonal-m520` span [4015, 4285]: D20 38911, dup5 0.9957
- `pcr_jackpot-independent-m520` span [25, 9650]: D20 2, dup5 0.0000

## Binding verdict

**`ENDPOINT-SEPARATES`**

No Rust, gate, cap, threshold, boundary, default, MiCall, main or
maxloop/next change was made. The feature stays default-off.
