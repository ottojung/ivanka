# Intent 024 — Reconstructable synthetic cohort

Founder decision, December 12, 2026 UTC:

> let's make sure that the synthetic cases can be successfully
> reconstructed (according to the sensible definition based on other
> assemblers). those that cannot, must be replaced by ones that can.

## Binding requirement

Every synthetic benchmark case must be one that other assemblers can
reconstruct. A case that no other assembler can reconstruct must be
replaced by one that can.

- **Definition.** A synthetic case is reconstructable when it meets the
  existing synthetic admission witness rule in the
  [benchmark specification](../benchmark-specification.md) and
  [admission plan](../bench/p1-unweighted-admission-20261203.md): one
  assembler shows at least 90% reconstructed length and at least 50%
  identity, on the same covered final MAX alignment, for every
  generating truth separately, minority truths included. Following the
  decision's "based on other assemblers", the witness must be an
  assembler other than the Ivanka candidate: the six frozen original
  rivals or the ten registered PX assemblers. Remap never witnesses.
- **Replacement.** A case without such a witness is replaced by a
  versioned, independently checked case that has one. Replacements keep
  the case's family and mixture design (for example a higher-depth
  version of the same recipe), keep the truth, recipe and parent
  hashes, and prefer existing evidence over new runs. The replaced
  case's data, runs and results stay as immutable history and are not
  scored in the current cohort.
- **Scope.** This changes which cases belong to the synthetic cohort. It
  does not drop cases for low reliability (W at or below 0.9); those stay
  in the cohort and are reported by the reliability audit. It does not
  change scoring, the qualification algebra, frozen MiCall, reference
  blindness, resource limits, or the public benchmark contract.
- **Explicit, not silent.** Each cohort change is a new cohort version
  with a recorded list of replaced and replacement cases and the
  witness for each replacement.
