# Read-support backfill operation

The three optional v2 diagnostics are molecule-deduplicated k-mer support,
continuity support, and paired-read consistency. Their evidence families and
scientific policies remain distinct. They do not replace fixed-prior or
abundance-fitted likelihood, the original v1 metrics, or any qualification
criterion.

The publication service accepts three independent optional cache paths:
`KMER_SUPPORT_CACHE`, `CONTINUITY_SUPPORT_CACHE`, and
`PAIRED_CONSISTENCY_CACHE`. Each is the owner-only directory containing that
family's append-only, stage-bound proofs. The publisher opens the directories
read-only, observes each binding only once per projection (including missing
proofs), validates the proof independently, and checks the canonical and
combined cohort views agree. An absent proof is not a numerical zero.
After enabling publication for a family, retain that exact cache: loss of a
previously published proof must block publication rather than erase it.

Before enabling a continuously supervised worker, independently review its
exact source commit and run bounded real and synthetic pilots using the same
source/receipt pins as the ordinary signed-snapshot backfill. Verify a restart
does not rewrite existing proof files. Keep the worker low priority and limit
it to one process so it does not consume a guarded assembler slot. Do not run
standalone writers against the same live cache.

Only change the deployed publisher configuration at a verified transaction
boundary under its existing lock, preserving the prior configuration and
the original benchmark inputs. Do not interrupt an active publication or
benchmark execution. A cache proof is local evidence until its exact signed
public snapshot is independently read back. A bounded pilot or an increase
in diagnostic coverage is not an admission or qualification decision.
