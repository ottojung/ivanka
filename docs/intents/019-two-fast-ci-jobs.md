# Intent 019: Exactly two CI jobs, each under one minute

**Binding founder decision, November 30, 2026.**

CI must contain exactly two jobs: one Rust job and one Python job.
Each job must finish in strictly less than 60 seconds on hosted CI,
including setup, dependency preparation, linting, and all tests for that
language. Actual hosted job duration is the acceptance measurement; a
local timing or a cache-only estimate is not sufficient.

Do not use a matrix, shards, separate lint or test jobs, aggregate jobs,
or additional CI test workflows to circumvent the two-job limit. An
independent website deployment workflow is not a third test job and
must not duplicate the test suite.

Keep both jobs fast as the repository evolves. Reduce unnecessary work
rather than move it outside the suite or disguise it as another job.
Intent 020 defines the accompanying minimal test-suite requirement.
