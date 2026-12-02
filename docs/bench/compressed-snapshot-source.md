# Optional lossless source snapshot storage

The checkout may contain exactly one of `site/bench/data/runs.json` and
`site/bench/data/runs.json.gz`. All supported writers keep the existing
representation. Both are checked against the same logical publication
contract, privacy vocabulary, and measurement validators. The Pages build
materializes the original JSON bytes at `/bench/data/runs.json`, so the
browser and public download URL need no changes.

This compatibility change does not switch the current live checkout.
Before a later conversion, deploy the compatible publisher launcher,
acquire the publisher's existing exclusive lock, ensure all writing
processes are quiescent, and use a dedicated clean checkout pinned to
the current main commit. In that checkout only:

```sh
PYTHONPATH=benchmarks python3 - <<'PY'
from assembler_bench import run_storage, site_build
from pathlib import Path
import hashlib
site = Path("site/bench")
site_build.validate_public_site(site)
before = hashlib.sha256(run_storage.read_bytes(site)).hexdigest()
assert run_storage.migrate(site)
assert hashlib.sha256(run_storage.read_bytes(site)).hexdigest() == before
site_build.validate_public_site(site)
PY
git add -A -- site/bench/data/runs.json site/bench/data/runs.json.gz
```

Review the exact two-path diff and commit only the lossless representation
change. Do not convert while a publisher is active or overwrite an
existing compressed variant. A mixed representation fails closed; recover
by checking both variants against the pinned logical digest before
retiring either. Do not stage temporary files or change scientific scores.
