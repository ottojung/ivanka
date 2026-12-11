# IDBA-UD adapter pin vs. the scaffolding fix

Status: **source/provenance audit only; no pin or registry change**. No MiCall
change, OCI build, pilot, registry/receipt/STOP/lease mutation, or frozen-seven
change was made. Board issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann`.

Context was read at Ivanka `origin/main`
`a23857ebd988573d70b9c414d98434d6c1887171` on 2026-12-11, including
`AGENTS.md`, the binding 2026-12-01 founder decision on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016.

## 1. Re-derived MiCall refs (2026-12-11)

`git ls-remote` and the anonymous GitHub API, not board claims:

| Ref | Commit |
| --- | --- |
| `master` (clinical base) | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| `bench/assembler-idba-ud-frozen-8458f9e5` (Ivanka pin) | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` |
| `bench/assembler-idba-ud-failclosed-Ko9Dluh1TsVNXWSNw5VuZp-20261206` | `0849c22f82b18a27a8279040645068165dc34930` |
| `bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129` (merged tip) | `0929af1eeb297f30c9775d084dfc7e89abbd5598` |

PR 25 is independently re-derived as **closed, draft, merged=true** at
`2026-12-09T10:28:55Z` into the *bench* base
`be49ff8a8fccffeaffb4da16177c7e556695f7ad` (the conservative-fix branch),
with merge commit `0929af1e`, head `0849c22f`, 5 commits, 14 files,
+3766/-1016. It is **not** merged to `master`; `master` is still
`8458f9e5`. The merge commit `0929af1e` carries a Good EDDSA signature
from Otto Jung (`08AF2726…1BEDDF96D7B1BA2B`) and `verify-otto-commit` OK.

Ancestry (git merge-base): `ea51b503` is an ancestor of both `0849c22f`
and `0929af1e`; `0929af1e` is not an ancestor of `ea51b503`. There are
9 commits from the pin to the merged tip.

## 2. The Ivanka adapter pin does not consume the fix

The pinned adapter commit is `ea51b503` in every committed record:
`adapter_branch_refs.json`, `exploratory_candidates.json`
(`adapter_branch_commits.idba-ud`), `frozen_idba-ud_lineage.json`,
`build_plans.json`, `px_frozen_ten_attestation.json`, and
`recipe_audit.json` (`adapter_commands_sha256`).

Exact source hashes from the MiCall Git objects:

| File | at `ea51b503` (pin) | at `0849c22f`/`0929af1e` (fix) |
| --- | --- | --- |
| `micall/core/benchmark_assembler.py` | `fb38bfded362ec773e9a09252216b16fb8ba63cf99060a9b79573b533eccd750` | `e12f36c768891a251b6699067d85380044a2b56d02fd2d67126d4056bfa6ce63` |
| `micall/core/denovo.py` | `7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694` | same |
| `Containerfile.assembler-bench` | `413e3d63f152d034b77bb8d893ec986fd41fee1ee870e1ba3fd30252ed919a07` | same |

The adapter delta is `b2e24e7f` "Fail closed with explicit IDBA-UD tool
preflight": a `_require_tools()` check that raises one `RuntimeError` naming
missing/non-executable `/usr/local/bin/{fq2fa,idba_ud}` before any
subprocess. The native repair is carried by the two vendored patches
(conservative `5e5155c0…`, fail-closed diagnostic `e0db04d4…`) plus the
kMax512 patch in the donor build, not by the adapter file itself.

## 3. What the live registry actually runs

The live registry is
`/workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json`.
Its IDBA-UD row is `status=pilot`, `image_sha256=25787095…`, and
`adapter_branch_commits.idba-ud=ea51b503`.

The image receipt `image-idba-ud-overlay-25787095fa9584f6.json`
(sha256 `8141b660…`) records:

- `adapter_commit=ea51b503`, `image_sha256=25787095…`;
- `native_binary_sha256=edf3d1fb…` with patches
  `conservative_scaffold_fix=5e5155c0…`,
  `failclosed_diagnostic=e0db04d4…`, `kmax512=52673198…`.

So the registered image contains the **native** repair through a later
overlay, while its **MiCall adapter is still the pre-fix pin**. The
`frozen_idba-ud_lineage.json` evidence records that this overlay is COPY
packaging over a preserved local base, not the committed hash-guarded
`Containerfile.assembler-bench`; no donor image id is attested.

Scan of the receipt root on 2026-12-11:

- 486 IDBA-UD case receipts exist; **all 486** reference image `25787095`
  and adapter `ea51b503`.
- Outcomes: 476 `success`; 4 `observed_rss_limit`; 3 `wall_limit`;
  2 `watchdog_evidence_unreadable`; 1 `error`. No invalid-insert or
  SIGSEGV failure is recorded.
- The paired pilot receipt shows the originally crashing `PX-R004`
  physical case **success** (151.9 s, 369,704,960 B sampled RSS) and
  `PX-H037` synthetic **success** (89.1 s, 369,434,624 B).
- **No** image or pilot receipt anywhere carries adapter hash `e12f36c7`
  or the fix commits `0849c22f`/`0929af1e` (grep over `image-*.json`,
  `pilot-*.json`: 0 hits).

Net: the crash is not observed at runtime with the overlay, but the adapter
pin does not consume the fix, and no image is attested for the fix adapter.

## 4. A pin-only advance fails closed

`assembler_bench/exploratory_policy.py:verified_receipt()` requires the
image receipt's `adapter_commit` to equal the registry pin. On a read-only
copy of the live registry:

- unmodified copy: `checked()` passes;
- with only `adapter_branch_commits.idba-ud` changed to `0929af1e`:
  `ValueError: no source-bound image proof: idba-ud`.

On the Ivanka tree, changing only `exploratory_candidates.json` to
`0929af1e` makes `test_committed_plan_is_byte_identical_to_regeneration`
fail (build plan still renders `ea51b503`); the lineage, fixtures, recipe
audit, attestation and `EXPECTED` table in `test_exploratory_builds.py` are
separately hard-bound to the pin. A pin advance is therefore not a one-file
change: it requires a matching new image receipt and pilot, and a
coordinated update of all those records.

## 5. Authority: no lawful advance without an explicit founder exception

- `AGENTS.md`: "**Do not fix or modify MiCall** … MiCall bugs are
  diagnostic/reporting opportunities only".
- `frozen-micall-base.md`: no failure-triggered or tool-specific exception;
  forbidden: "changing MiCall Python or other MiCall source … new clinical
  patches, fork PRs intended to fix the benchmark".
- Intent 011: "**No MiCall source or base-image changes** are allowed to
  repair a benchmark failure, including fixes within the fork."
- The binding 2026-12-01 decision on this issue: "no changes to MiCall."

The pin advance would consume a MiCall Python change (`benchmark_assembler.py`)
made to repair an assembler failure. The native patch layer is external tool
source, but it arrives through the same MiCall branch and is not what the
adapter pin selects. No coordinator grant, named idle boundary or PX worker
slot is held by this agent; active shared worker leases (including PX) and
the global worker lock were observed in use by other issues during this
audit. A rebuild and R004/PX-H037 rebenchmark therefore also need a grant
and capacity.

## 6. Exact change surface if a founder exception and PX grant are given

1. New IDBA-UD image built from `0929af1e` (or the exact fix commit) with an
   attested native-tool donor image, guarded `Containerfile.assembler-bench`,
   adapter `e12f36c7…`, denovo `7cfac4f3…`, and the patched `idba_ud`.
2. New immutable image receipt and paired R004/PX-H037 pilot receipt.
3. Ivanka records updated together: `adapter_branch_refs.json`,
   `exploratory_candidates.json`, `frozen_idba-ud_lineage.json`,
   `fixtures/frozen-idba-ud/*`, `recipe_audit.json`, `plan.py`
   (`ADAPTER_BRANCHES`), regenerated `build_plans.json`,
   `px_frozen_ten_attestation.json`, `test_exploratory_builds.py`, and
   `raw_csv_contract.py` for the new image id.
4. Live registry `adapter_branch_commits.idba-ud` advanced only with the
   matching receipt; preserve the old image/pilot receipts as history.
5. Re-register the measured version and re-run the bounded pilots; do not
   rewrite historical receipts or the frozen seven.

## 7. Next action

Owner: founder/coordinator. Either

- grant an explicit exception to consume the bench-lineage IDBA-UD fix and a
  PX rebuild/pilot slot, then execute section 6; or
- keep the pin frozen and the overlay as later provenance only, in which case
  the issue's crash-repair scope is documented as mitigated at runtime but
  not consumable through the adapter pin.

Neither action is available to this agent without that decision.
