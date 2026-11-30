# Intent 020: Only necessary, fast tests in canonical repository suites

**Binding founder decision, November 30, 2026.**

All repository tests belong to the canonical Rust or Python test suite,
run by their respective CI job under Intent 019. No tests may be run
outside these suites. Do not retain separate regression harnesses,
standalone test scripts, or ad hoc out-of-suite test invocations.

Keep only necessary tests. Remove redundant tests and assertions,
expensive repeated integration work, real sleeps, oversized fixtures,
and obsolete cases. Use the smallest representative inputs that verify
the required behavior. Put necessary regression coverage in the normal
suite rather than creating another test path. Do not hide slow tests
behind exclusions, sharding, deferred suites, or optional jobs.

Actual scientific benchmark experiments and their immutable measurements
are distinct from repository software tests; this intent does not alter
scientific acceptance requirements or authorize fabricated measurements.
