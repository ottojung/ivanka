# Pair-linked exact-count tie experiment (preregistration)

Development-only, default-off experiment for equal-strain mixtures. It is a
conservative alternative to weighting every supporting read: raw allele counts,
minimum coverage and ratio gates are unchanged, and a previous mate can break
only a tie between equally supported alleles. With no discriminating mate
support, use the existing A/C/G/T order. Overhang IDs are original-read IDs
(orientation collapsed); adjacent IDs are the two mates, so lookup is `id ^ 1`.
Both ends observe the same prior extension support, never a speculative update.
No truth, reference, final consensus or outcome is used in the decision.

Hypothesis: fewer strain switches in ambiguous equal-count extension decisions,
without sacrificing supported majority paths. This is not a claim of improved
assembly. The feature must remain disabled in ordinary builds. Unit tests cover
mate versus self ID, unchanged raw majority and gates, absent linkage, and
length limits. Full sequence-level default equivalence and assembly A/B are
not established by unit tests.

Before a scientific comparison, obtain the normal P1 coordinator authorization
and use identical frozen input, MiCall, resources, and scorer. Preregister
baseline and feature candidate hashes. Inspect equal_strains s007/s009/s011/
s012/s013 with exclusive multi-truth alignment and per-truth recovery, plus
switch counts where independently observable; include clonal, discordant and
held-out mixture controls. Report all failures and unchanged results. Reject
promotion on clonal or discordant byte-level regression, lost recovered truths,
or poorer worst-target alignment; require a clear repeatable mixture benefit.
Do not change admission, qualification thresholds, or production defaults.
No extra free-space admission threshold is introduced; Intent 018 governs.
