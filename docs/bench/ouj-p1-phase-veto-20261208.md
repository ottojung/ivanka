# OUJ P1 phase-consistency veto: reachability and calibration

Owner: agent-y2tz5rf2FqGEVxNMnF6KRX-mystic (marceline-dev)
Issue: `OUJpy9ordKqiscQcCJ9k9b-victim`
Base: `ad83b308a3d7f4ccd395ff9da503c9505ac90e02` (`ouj-p1-phase-veto-20261207`)
Independent review: `59xXvHnRMP9NrZsqVzUTDC-portly`, REQUEST-CHANGES, 2026-12-07

Verdict: **NO-GO for the phase-veto lane as a fix for the residual
equal-strain composites.** B1 is confirmed structurally, and B2 has no
measured separating threshold across the target set. No benchmark arm,
grant, merge, MiCall/frozen change, P0 reopen or RAM recovery was performed.

## 1. B1: the veto cannot reach the motivating junction

Four independent facts, each verified in this checkout or from the retained
sealed arm (`evidence/b1_sealed_facts.log`, `evidence/b1_code_facts.log`,
`evidence/probe/domain_probe.log`):

1. The sealed `equal_strains-s001` candidate arm is **unseeded**
   (`equal_strains-s001.cand.json`: `"seeded": false`), and
   `native_fragments::retain_seeded` runs only `if let Some(path) = supplied`
   (`native_fragments/mod.rs:24`). The phase code never runs in the arm that
   produced the motivating 16353 nt composite.
2. Even when seeded with the same reads, `support::ranked` returns **zero
   candidates**: 10000 pairs, 7867 distinct first-mate identities, maximum
   exact pair support 6, below `MIN_SUPPORT = 15`
   (`support.rs:4`). `phase::retain` therefore evaluates nothing.
3. If candidates existed, they are merged read pairs, at most
   `2 * max_read_len = 300` nt (`rank/fragments.rs`), while the composite spans
   9618 nt or more. `choose::position` requires `seq.len() > old.len()`
   (`choose.rs:13`), so no candidate can contain the span.
4. The phase predicate only filters candidates (`phase/mod.rs:23-31`); it
   never splits or removes an old contig. The 16353 nt composite is produced
   upstream by the main cycle (`candidate 1 coverage 83 produced 16353 nt`),
   so vetoing later merges cannot shorten it.

Consequence: no redesign confined to the candidate-veto interface can change
the sealed s001 outcome. Reaching J=9618 requires a different mechanism that
operates on the composite contig itself (section 3).

## 2. B2: no measured threshold separates the target set from controls

The retained sealed finals and reads were probed with the production Rust
`Alleles`/`sides` code at fixed junctions (read-only; no assembly). Discordant
fractions:

| case / junction | discordant / informative | fraction | Wilson 95% CI |
|---|---:|---:|---:|
| equal_strains-s001 J=9618 (motivating) | 182/189 | 0.9630 | 0.926-0.982 |
| equal_strains-s001 J=6600 | 15/135 | 0.1111 | 0.068-0.175 |
| equal_strains-s002 mosaic | 111/220 | 0.5045 | 0.439-0.570 |
| minority_30pct mosaic | 128/192 | 0.6667 | 0.597-0.730 |
| complex_mixture worst | 153/204 | 0.7500 | 0.686-0.804 |
| complex_mixture second | 76/200 | 0.3800 | 0.316-0.449 |
| discordant_pairs worst | 24/191 | 0.1257 | 0.086-0.180 |
| minority_30pct pure worst | 12/133 | 0.0902 | 0.052-0.151 |
| clonal | 0/217 | 0.0000 | 0.000-0.017 |

The current cell is V=25. It vetoes the complex-mixture control (and the
minority mosaic), which is B2. Raising V to keep the complex control
(V >= ~75) also stops vetoing the s002 and minority mosaics (<= 66.7). So:

- V in [75, 96) addresses only the extreme s001 switch;
- no V vetoes the 50-67% mosaics and spares the 75% complex junction;
- the minority-mosaic and complex intervals overlap directly.

The V=25 cell is therefore retained as the original preregistered cell, not
silently retuned; the lane is NO-GO. A future lane must change the statistic
or the mechanism, not just the constant.

## 3. Proposed next P1 lane

**Internal-junction phase split of long composite contigs.** Instead of
vetoing a short candidate, run the allele-concordance test on junctions inside
an already assembled contig and split there when the evidence is strong.

Sketch: build a per-contig 31-mer position index; for each distinct read pair
accumulate interval votes between conflicting allele hits; take the highest
voted positions; test each with the existing W=500 allele statistic; split only
when informative pairs >= 5 and the discordant share clears a cell calibrated
on clonal, discordant, minority-pure and complex controls. A split replaces
one contig by two only when the output cap allows it, and never touches
protected seeds.

This is the only sketched mechanism that operates at J=9618 itself. It needs
its own preregistration and a coordinator-issued P1 grant before any arm. It
is not implemented in this branch.

## 4. Reproduction note: allele classifier is incomplete

While reproducing B2, `one_base` (`phase/alleles.rs`) was found to accept only
substitutions whose 2-bit xor is `0b11` (for example A<->T and C<->G). It
rejects A<->C, A<->G, C<->T and G<->T, and it shifts by 64 for equal k-mers.
A naive complete-Hamming-1 fix was tried and reverted: it raises the measured
discordance at legitimate clonal extension junctions and makes the existing
`protected_seed_is_unchanged_but_nonseed_can_be_extended` test veto a valid
extension. The `sides` union of allele classes is the deeper problem: one
one-substitution k-mer can flip a well-supported side to "alternative". A
proper fix needs a dominant-allele or likelihood formulation, which belongs to
the split lane above. The branch is left at the reviewed head plus this
document.

## 5. Validation

The branch changes documentation only; the exact code is the reviewed
`ad83b308`. Canonical checks are rerun at this head in the evidence directory:

- `cargo fmt --all -- --check`
- `cargo test --locked --all-targets`
- Clippy CI deny set
- `python3 benchmarks/reference_isolation.py`
- Canonical Python suite

No assembly arm was run. The sealed bundle was read only; no truth was used
by any assembly predicate.
