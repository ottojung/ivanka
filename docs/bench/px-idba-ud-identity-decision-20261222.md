# IDBA-UD identity transition: reviewed decision packet (2026-12-22)

Status: **decision packet; nonqualifying PX**. This record changes no adapter,
image, registry, receipt, grant, lease, STOP sentinel or worker state. The
frozen plan, frozen attestation and live pilot registry are untouched.

- Board issue: `WsnZSSKuTZcpMSKoZwXnRj-passes`
- Parent: `V9roZ0y80gjXs7WrOCgNbH-moral`
- Host: `marceline-dev`
- Frozen MiCall master: `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`
- Read first at this origin/main: `AGENTS.md`, Intent 021,
  [frozen MiCall base](frozen-micall-base.md)

## 1. Decision question and recommendation

IDBA-UD has two source identities. The frozen attestation and the checked-in
source plan pin `ea51b503` (call it **F**). The live pilot registry pins
`0929af1e` (call it **L**), a merge commit that brings the fail-closed tool
preflight. The official frozen-ten verifier rejects L by construction, so L
cannot enter the frozen plan without changing the frozen lineage contract.

**Recommendation: keep both identities as they are (option A), and record the
split as the intended state for this cycle.** The only adapter difference is a
diagnostic preflight that does not change a successful assembly; L also carries
nine non-adapter MiCall commits and a different native IDBA binary from F's
attestation. If a future window and a concrete operational need justify
consolidation, the only lawful route is option D: a new single-parent,
adapter-only descendant of F carrying exactly the preflight change, followed by
a new admitted image and pilot. Options B and C are not recommended; C is not
lawful under the current contract.

## 2. The two identities, independently re-derived

Every value below was re-read on 2026-12-22 from Git objects, the checked-in
files and the preserved receipts, not copied from a prior report.

| Fact | F (frozen) | L (live pilot) |
| --- | --- | --- |
| Adapter commit | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` | `0929af1eeb297f30c9775d084dfc7e89abbd5598` |
| Parents | `8458f9e5` (single) | `513203fb`, `0849c22f` (merge) |
| Merge base with frozen master | `8458f9e5` | `8458f9e5` |
| Commits ahead of frozen master | 1 | 10 |
| `micall/core/benchmark_assembler.py` SHA256 | `fb38bfde…` | `e12f36c7…` |
| `micall/core/denovo.py` SHA256 | `7cfac4f3…` | `7cfac4f3…` (identical) |
| Branch | `bench/assembler-idba-ud-frozen-8458f9e5` (head `ea51b503`) | `bench/assembler-idba-ud-conservative-fix-…-20261129` (head `0929af1e`) |
| Recorded in | Frozen attestation `bd4c0a14`; checked-in source registry `9af4b9da`; build plan `ffa4d575` | Live pilot registry `b585f448` |
| OCI image | `25787095` (plan-pin overlay, OCI `sha256:16290d97…`) and base/rebuild IDs `36ae5c23`, `59157a6d` | `c82de913` (OCI `sha256:f4031d9f…`, tag `…:0929af1eeb29`) |
| Image receipt | `90cd9eb2` (kmax512 `36ae5c23`), `8141b660` (overlay `25787095`) | `650c1638` (`c82de913`) |
| Pilot receipt / handoff | pilot `eba6c264` (`25787095`) | pilot `bb85dd04`; handoff `04bf0023` |
| Native `idba_ud` in the recorded image chain | attestation `cf59219b…`; overlay `edf3d1fb…` | `edf3d1fb…` (unchanged overlay) |
| Native helper `fq2fa` | `bdea4ad1…` | `bdea4ad1…` |

Frozen attestation entry: source `loneknightpy/idba` `a1bafe6b`, native
`cf59219b…`, helper `bdea4ad1…`, source patch `f501a433…`, parent exactly
`8458f9e5`. The recorded image chain is already layered: the lineage record
`a6e5d698` calls `25787095` (native `edf3d1fb`) a "later live-pilot overlay
provenance; not the frozen adapter pin". The attestation's native pin and the
live image's native binary were therefore never the same binary; L does not
introduce that difference.

## 3. Why L cannot enter the frozen plan

Three independent checks, each re-run or re-read here:

1. **Attestation parent rule.** The official verifier computes
   `git rev-parse <pin>^` and requires frozen master. For L that is
   `513203fb…`; a one-tool dry run of `verify_adapters` returned
   `ok=false, reason "ValueError: adapter parent 513203fbbded04ebb350f6af760c5ae44dd560b9 != frozen master"`.
2. **Frozen source rule.** `assembler_bench/frozen_contract.py` requires the
   MiCall checkout HEAD to be exactly `8458f9e5` (tree `4174e1cd`) for new
   benchmark work, and rejects shared-implementation changes. L's tree is
   `9e68b120`, not the frozen tree.
3. **Scope of the merge.** `git diff 8458f9e5 0929af1e` touches 20 files with
   5,550 insertions. The ten commits are:
   `ea51b503` (initial adapter), `e54c0994` and `be49ff8a` (conservative
   scaffold patch, provenance), `08a31094`, `a80f6355`, `0092da98`
   (fail-closed diagnostic, fixture, pytest collection), `b2e24e7f`
   (adapter preflight), `0849c22f` (assembler-bench README hash),
   `513203fb` (CI job exemption), and the merge `0929af1e`.
   Only `ea51b503` and `b2e24e7f` touch `micall/core/`; the other eight touch
   `patches/`, `tests/`, `docs/` and `.github/`.

The only adapter delta F -> L is 20 added lines in
`benchmark_assembler.py`: `_require_tools()` checks that `fq2fa` and `idba_ud`
are executable files and raises a named `RuntimeError` before any subprocess
work. It neither selects another assembler nor changes a successful run; its
value is a clearer failure when the dedicated image is misconfigured. The
focused adapter test count grows from 8 to 12 (one new test is parametrized
twice). Rerun here on the exact extracted MiCall trees with pytest 9.2.0:
8 passed at `ea51b503` and 12 passed at `0929af1e`.

## 4. Options and consequences

### A. Keep both identities (recommended)

Change nothing. The attestation and checked-in plan stay F; the live pilot
registry stays L; both images (`c82de913`, `25787095`, plus the older
`36ae5c23`/`59157a6d` chain) stay in the dedicated store.

- Consequences: no window needed; no evidence discarded; registry finalization
  continues under L; the source plan remains F and its build remains blocked by
  its existing donor/build-attestation blockers (`build_ready: false`).
- Cost: two identities persist and must be documented wherever image and plan
  are compared. The split is already the three-layer model used for SKESA.
- Risk: low. The layer that matters for a future build (plan) is the attested,
  single-parent lineage; the layer that matters for measured evidence
  (registry) is receipt-bound by `exploratory_policy.checked`.

### B. Revert the live registry to F (`ea51b503` / `25787095`)

- Requires the reserved IDBA transition grant and a STOP window; migration
  `verify_additive` rejects an eligible arm's identity change without a new
  migration.
- Consequences: discards the 2026-12-21 pilot evidence and the preflight fix;
  `25787095` itself carries a patched native (`edf3d1fb`) that differs from the
  attestation's `cf59219b`, so a revert does not restore the attested binary
  either.
- Recommendation: no.

### C. Adopt L into the frozen attestation and plan

- Consequences: fails the official verifier and the frozen source contract as
  written; imports eight non-adapter MiCall commits (patches, tests, docs, CI)
  into a frozen comparison plan; would require a founder-level change to the
  frozen lineage contract and a re-attestation, not a routine migration.
- Recommendation: no. This is the option the issue already rules out.

### D. Derive a new adapter-only descendant F' and consolidate later

Create a new commit F' whose single parent is F (or `8458f9e5`) and whose only
MiCall delta is the `benchmark_assembler.py` preflight (`e12f36c7`) plus the
assembler-bench README hash refresh; keep the attestation at F, advance the
source registry/plan to F' when a build is authorized, then build a new OCI
image and run a genuine pilot under F'.

- Consequences: preserves the frozen lineage rule; costs one adapter branch,
  one OCI build, one pilot and a coordinator admission (a granted window), and
  produces a new image identity that does not inherit L's pilot evidence.
- Recommendation: the only lawful consolidation path, but lower priority than
  the SKESA functional repair and the PX OCI/pilot queue. Trigger it only if
  the preflight diagnostic becomes operationally required.

## 5. What this packet does not decide

The transition grant `px-transition-idba-c82de913-20261221T0930Z` (granted
2026-12-21 09:31Z, window establishment reported failed on a packet lease-gate
defect and continuous P1 arms) remains parent/operator-owned. Draining and
finalizing the active cohort under L, or issuing a new migration, is not
authorized here. All ten PX arms remain NONQUALIFYING.

## 6. Evidence index (SHA256)

| Artifact | SHA256 |
| --- | --- |
| `benchmarks/assembler_bench/px_frozen_ten_attestation.json` | `bd4c0a14ca9d67ef73768b4823bcd4ff7fe2eb0a02188ffdd27fa5e6aab56d76` |
| `benchmarks/assembler_bench/exploratory_candidates.json` | `9af4b9da3c24408a4cc0dca9c74d788dbbac822fcef75509da44e4f9377535b6` |
| `benchmarks/exploratory_builds/build_plans.json` | `ffa4d5752803a041947893dfae2b6e7a7e85736ecb6a148705aefd9276704a4c` |
| `benchmarks/exploratory_builds/frozen_idba-ud_lineage.json` | `a6e5d698e160498ad5fa00a3e6930d018d3a841d06b3d5fe242472aad6458af2` |
| Live pilot registry `private-frozen-ten-pilot-registry-20gib-20261124.json` | `b585f4487de4021157d3ac5482ae5ee22a29b26d5a533bf58e60eecad99ab3e4` |
| `receipts/image-idba-ud-adapter-0929af1e-20261221.json` | `650c16384b90cfb6ef22718efdb2df9956243a774b84f5c8132912e73e71aef8` |
| `receipts/pilot-idba-ud-c82de9139b54114f-dual.json` | `bb85dd0414849634d89373bef1972e88869bc7465c8f18f9757f5b8b646ab504` |
| `receipts/image-idba-ud-overlay-25787095fa9584f6.json` | `8141b6603580f45dacf55ec1dfd4f5ccb9079a9f85798bcad4de09a9b5402683` |
| `receipts/image-idba-ud-kmax512-ea51b503-20261123.json` | `90cd9eb2c0a1e94e504835fa3e823c0e43266c64743b69e6d7fbed11ae08180a` |
| `handoff/idba-ud.json` | `04bf0023129adf330c2129bdc4e3641c37e18a53bac0a05ba5e4959d9e07d637` |

## 7. Validation performed for this packet

- Re-derived both pins and the ten-commit range from `ottojung/MiCall` Git
  objects fetched at their exact 40-character SHAs.
- Recomputed adapter and denovo SHA256 values at F, L and each intermediate
  commit; F and L values match the attestation, plan and registry.
- Demonstrated the official verifier's rejection reason for L in a one-tool
  dry run (no file was modified).
- Re-hashed the attestation, source registry, build plan, lineage, live pilot
  registry and all receipts listed above.
- Focused MiCall adapter suite on exact extracted trees: 8 passed at
  `ea51b503`, 12 passed at `0929af1e` (pytest 9.2.0).
- Ivanka focused suite on this evidence branch
  (`test_exploratory_builds test_px_frozen_ten_attestation test_frozen_contract`):
  51 passed, 188 subtests passed; `exploratory_builds.cli validate`: PASS, 10
  nonqualifying plans; live registry `exploratory_policy.checked(...)`: OK.
- No OCI, pilot, registry, receipt, grant, STOP, lease or worker write.
