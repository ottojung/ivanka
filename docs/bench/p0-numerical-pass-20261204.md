# P0 numerical pass — 2026-12-04

The exact per-path read-support candidate has completed the 198 physical
samples and passed the current Intent 021 numerical gate. This is not a
claim of complete evidence or a production release.

## Immutable identity

- Signed source checkpoint: [v0.1.0-alpha.8](https://github.com/ottojung/ivanka/tree/v0.1.0-alpha.8),
  tag object `5b79639dc412347713f65016bcbd305927a10bad`, target
  `dab46923ab98aa92f664d9d79a45008d959af43e`. The tagged main tree's Rust
  source, Cargo files, build script, source lints and Rust tests match the
  exact measured candidate. The tag is a numerical P0 milestone only.

- Candidate source: `35a59e3d97706b5c436f9cd285b6ed3af94800f9` (PR #807).
- Frozen-MiCall candidate image:
  `3762d4067b9aa6c7dd9968860be7a90b22fceca9b5c67527bb34a7ea0b0c90e6`.
- Promoted main merge: `b6153ac002753435c9db39c60e6581f58f46ed46`.
  The complete Rust source, Cargo files, build script, source lints and
  Rust test trees match the measured source. No MiCall code was changed.
- Frozen rival matrix SHA-256:
  `fff5bb662083cbf484463bccccb82f95601716078a1928004ba8e36cb3891094`.
- Shared minimum unmapped-fraction registry SHA-256:
  `029482af417aafa9dc1c20bd718fb88417208715ce303e3fb595989d27ed13aa`.
- Private paired readback SHA-256:
  `9e7bd5502a47885fee6f6cc8e345037dbce7333f126decc5b397a15ae662975a`.
- Independent actual gate evaluation SHA-256:
  `f8601c7bae10fc25965e18f563e2067693c3483868640dc22b28a8167cec161a`.

The private reports and source campaign pins are retained under
`/workspace/ivanka-development-20261204T1730Z/` on Marceline-dev.
All eight experimental infrastructure failures have explicit reviewed
fresh same-input same-image guarded recovery receipts. Original failed
receipts remain intact. Successful retries alone do not establish their
historical cause. The current comparison does not hide failed rivals or
impute missing RAM.

## Observed gate

| Rival | Comparable covered pairs | Ψ(0) | Ψ(1) | Ψ(2) | Strict all finite real r ≥ 0 |
|---|---:|---:|---:|---:|---|
| IVA | 198 | .252525 | .00679526 | .00112129 | Pass |
| ABySS | 128 | .351563 | .02268971 | .00379260 | Pass |
| Haploflow | 182 | .126374 | .02079110 | .00747412 | Pass |
| MEGAHIT | 195 | .246154 | .02442505 | .00624812 | Pass |
| SPAdes | 165 | .163636 | .01347118 | .00295168 | Pass |
| Velvet | 166 | .289157 | .05865865 | .02311804 | Pass |

Mean weighted covered score .9411046095581972; zero sample errors.
The separate direct comparison with the preceding champion uses a shared
scale between the candidates and reports 2 gains, 195 ties and 1 loss,
with positive all-real-r Ψ. The gate itself uses the candidate's own
seven-tool roster and its required common denominator. No complete
comparable seven-tool RAM rows exist; all are deferred to P3 per Intent
021. `p0_pass: true`, `benchmark_complete: false`.

## Development transition

The founder's existing order is now satisfied for numerical P0.
Proceed with P1 synthetic admission, original-input measurements and
versioned calibration witnesses. Preserve P0 results and require
regression checks for prospective assembler changes; do not spend P1
resources on missing P3 measurements. P1 uses unweighted covered C,
the combined 90% floor, and a witness for every truth in every sample.
No change in acceptance definitions is implied.
