# IDBA-UD scaffolding crash: re-derived evidence and fix-consumption request packet

Board issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann`
Agent: `OWvmNx0mbljBOBW4fdnuZo-continue`
Host: `marceline-dev` (verified with `hostname`), 2026-12-15 UTC.
Scope of this document: source/provenance audit and a **plan-only** grant
request. No MiCall change, OCI build, pilot, registry/receipt/STOP/lease
mutation or frozen-seven change was made.

## 1. Re-derived identities (not board claims)

| Item | Value |
| --- | --- |
| Ivanka `origin/main` | `a477d4355c6ebc081dac64f0f54bb8be3ab4684c` |
| MiCall `master` (clinical base) | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| IDBA-UD adapter pin | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` |
| Repair head | `0849c22f82b18a27a8279040645068165dc34930` |
| Merged bench tip | `0929af1eeb297f30c9775d084dfc7e89abbd5598` |
| PR 25 | closed, draft, `merged=true`, `merged_at=2026-12-09T10:28:55Z`, into bench base only (not master) |
| Open PRs for either IDBA-UD branch | 0 |

The pin is an ancestor of both repair heads. `master` is still the pin's
parent. PR 25 is merged only into its `bench/assembler-idba-ud-conservative-fix-*`
base; it is not in `master`.

### 1.1 Relationship to the existing adapter-pin audit

The pushed audit branch `audit/idba-ud-adapter-pin-20261211` (tip
`3250a052d3ab89bf4bca837d43753e36edbe2bdc`, reconciled against main
`78cc04b0` on 2026-12-14) records
that the current receipt root has 595 IDBA-UD case receipts, all on overlay
`25787095...` with adapter `ea51b503...`, and no current invalid-insert or
SIGSEGV failure. My 39-log re-derivation is the **historical crash corpus**,
not a contradiction of that current success corpus. That audit also records
three unmerged pin-advance branches (`09dcbe71...`, `1e196875...`,
`f0bfd9e0...`) and a bounded local canary image
`6ba04fc0c1077127795d0610d14b5611b8db0a7bf5fb43bb404bf91526507388`
with adapter `e12f36c7...` and patched native `edf3d1fb...`.

This packet deliberately takes a different, freeze-compatible route: it does
**not** advance the adapter pin at all. It keeps `ea51b503...` and changes only
the external-tool donor. A pin-only advance still fails closed without a new
matching image receipt, as the audit reproduced.

## 2. Crash evidence re-derived from durable receipts

- **39** receipts/logs under the live receipt root
  `/workspace/ivanka-exploratory-ten-20261121` are IDBA-UD launcher logs that
  contain `SIGSEGV` (78 occurrences, two tracebacks each). The exact sorted
  path list is `evidence/39-sigsegv-logs.txt`, sha256
  `e94caf3960753261db1872a4bde6830cf259d6eced9b4eb0191ba90183815a52`.
- **Exact R004 launcher record**: `run-idba-ud-1795670736054820114.log`,
  sha256 `0cf6de8202ed62eacda7033c43cb950789c5ac09fac77ec8e11c2eb1d5ccd1cb`.
  Line 27 is the exact
  `subprocess.CalledProcessError: ... died with <Signals.SIGSEGV: 11>`.
  Its launcher receipt binds container
  `53efaf65f269ba645ead60ed9f21ce77c878be7b98d1fd74c89d21e6802bc52c`; the
  terminal evidence is sealed at `1795670775.3248324` with failure receipt
  sha256 `6cad4697a2d307ded871ce0db30403070cea93fce31ce475189f80c3b1ae4305`.
  The R004 failure receipt records image
  `36ae5c23a20e86cf1f93ef9e85fe9fee8b89b38c405f133e800aecc86a094a94`,
  adapter `ea51b503`, `outcome=failure`, `failure_reason=error`, R1
  `43c37993...`, R2 `17274f54...`.
- **Independent native reproduction** on the committed nonclinical fixture
  (`tests/fixtures/idba_ud_invalid_insert` in MiCall `0929af1e`; 500 pairs,
  100 bp, bimodal 100/2000 bp inserts, seed 20261129) with the attested pin
  binary `cf59219b...`: stdout repeats `distance mean 211.297 sd 446.181`
  followed by `invalid insert distance` five times, then **SIGSEGV, exit
  139**. That ties the source defect to the 39 receipts: `AddPairs()` returns
  before `set_library_info()`, and `Scaffold()` later reads an unregistered
  level's `sd`.
- **Runtime mitigation already present**: overlay image
  `25787095fa9584f61542d0ce774adac37d97b2cf7202f0d06bb0e50dc0f536ee`
  (receipt sha256 `8141b660...`) keeps adapter `ea51b503` but carries native
  binary `edf3d1fb...` with conservative `5e5155c0...`, fail-closed
  `e0db04d4...` and kMax512 `52673198...` patches. Its paired pilots show
  PX-R004 success (147.2 s in the paired pilot receipt; 151.9 s in the case
  results receipt; 369,704,960 B) and PX-H037 success (75.9 s in the paired
  pilot receipt; 89.1 s in the handoff; 369,434,624 B). The lineage record
  says this overlay is COPY packaging, not
  the committed recipe, and attests no donor image id.

## 3. Repair under test and today's red/green evidence

Source: IDBA `a1bafe6b012912cd9a76926ec75a98aee6213af6`, patches from MiCall
`0929af1e`:

- conservative scaffold fix `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc`
- fail-closed diagnostic `e0db04d4fe03806a71df2c0b2478e7896779f56f2ccfa1054e0962695bb6adb1`
  (applies only after the conservative patch; alone it fails `git apply --check`
  by design; reverse-check on the stacked tree passes)

The conservative layer makes `AddPairs()` return `bool`, returns `false`
before any `AddPair()`/`set_library_info()`, and makes every caller skip the
whole level. The fail-closed layer adds a genuine stderr diagnostic and a
defense-in-depth registered-level accessor. No zero statistics are fabricated
and no exit error is swallowed.

Re-derived on 2026-12-15 (logs in `evidence/`):

| Check | Pristine `a1bafe6b` | Stacked patched |
| --- | --- | --- |
| `check_idba_ud_conservative_fix.py` | FAIL, exit 1 | PASS, exit 0 |
| `check_idba_ud_failclosed.py` | FAIL, exit 1 | PASS, exit 0 |
| invalid-insert native fixture | SIGSEGV, exit 139 | exit 0, diagnostic, `contig.fa == contig-100.fa` = `204252a3...` |
| valid-library native fixture | exit 0, `contig.fa` `b225e0d7...` | exit 0, byte-identical `contig.fa` |
| valid-library C++ accessor regression | n/a | PASS, exit 0 |

The patched native binary in this diagnostic is `5191c910...` (manual `-O0`
GCC 15.2.0 build), **not** a release identity. The valid-library A/B differs
byte-wise only in the five `align-*` files (documented upstream
`HashAlignerRecord` padding artifact); every other output is byte-identical.
The pinned binary `cf59219b...` was used unchanged for the pristine side.

## 4. Policy analysis: consume the native fix without touching MiCall

`AGENTS.md` and Intent 011 forbid fixing or modifying MiCall, including fork
PRs intended to repair a benchmark failure. The adapter pin is therefore
**not** advanced. This is not a blocker for the crash repair itself:

- the crash is in the external tool `idba_ud`, not in MiCall Python;
- the frozen adapter `ea51b503` already invokes `/usr/local/bin/idba_ud` and
  consumes `contig.fa` written before `Scaffold()`;
- the registered overlay proves the same frozen adapter runs successfully
  with a patched native binary;
- a new **IDBA donor image** carrying the native patches can be supplied as
  `ASSEMBLER_TOOL_IMAGE` to the unchanged hash-guarded
  `Containerfile.assembler-bench`.

So the compliant repair is a native-tool donor rebuild, not a MiCall source
change. The adapter-preflight part of `0929af1e` is not consumed and is not
needed for this route.

## 5. Request packet (plan only, gated on a PX coordinator grant)

### 5.1 Requested work

Build one new attested IDBA-UD donor image from the pinned upstream source
plus the reviewed native patch stack, then assemble one new PX IDBA-UD image
with the **unchanged** adapter pin, record a new immutable receipt, run the two
bounded pilots, and advance the live registry only with that receipt.

Combine this with ufDF's pending kMax512 donor request rather than building
two donors: one donor should carry kMax512 + conservative scaffold fix +
fail-closed diagnostic. ufDF owns the kMax512 patch review and the exact OCI
admission request/argv; this packet owns the scaffold-fix source identity,
regression acceptance and pilot acceptance. The delta to ufDF's request is
only the donor identity and `TOOL_BINARY_SHA256`; the adapter stays
`ea51b503` and its `MICALL_ADAPTER_SHA256` stays `fb38bfde...`.

### 5.2 Declared resource request

| Step | vCPU | RAM | Wall | Scratch |
| --- | --- | --- | --- | --- |
| donor OCI build | 2 | 4 GiB | 3600 s | ~3 GiB |
| assembler-bench image assembly | 2 | 4 GiB | 2400 s | ~2 GiB |
| R004 and PX-H037 pilots (each) | 2 | 4,000,000,000 B sampled RSS | 2400 s | per current policy |

No free-space admission test is requested (Intent 018); abort only on a real
ENOSPC/I/O error. These are declared bounds, not measurements. The observed
overlay pilots in the paired receipt were 147.2 s / 369,704,960 B (R004) and
75.9 s / 369,434,624 B (H037); the R004 case results receipt records 151.9 s.

### 5.3 Admission preconditions (read-only snapshot 2026-12-15T11:05Z)

- parent global admission receipt for this issue/tool/request;
- `.global-worker.lock` held in `LOCK_EX` by exactly this build process:
  currently **BLOCKED** (errno 11) by the live supervisor;
- no active lease/claim/owned container; `budget-baseline.json active_job`
  is null;
- canonical `STOP` absent (it is), `P1_BOUNDARY_CLAIM` absent (it is);
  70 non-canonical `STOP.*` entries remain unreconciled;
- watchdog unarmed or in a mode that supports build: watchdog pid 1553 is
  armed and its recorded capability supports only `pilot`/`copy_overlay`;
- registry row `source-pinned` for the build; live row stays `pilot` until
  the new receipt exists.

### 5.4 Acceptance

- New donor/image ids are never predeclared; record the actual podman image id.
- In-image `/usr/local/bin/idba_ud` hash matches the receipt;
  `fq2fa` remains `bdea4ad1...`.
- Adapter and denovo hashes remain `fb38bfde...` and `7cfac4f3...`;
  `Containerfile.assembler-bench` remains `413e3d63...`.
- Invalid-insert fixture under the new image: exit 0, fail-closed diagnostic,
  `contig.fa == contig-100.fa`.
- Valid-library fixture: exit 0 and byte-identical `contig.fa`.
- PX-R004 and PX-H037 both terminal success with the new image receipt.
- Old image/pilot receipts `36ae5c23...`, `25787095...` are preserved
  unchanged as history.

### 5.5 Rollback

Re-point the registry row to the preserved `25787095...` receipt. Do not
delete or rewrite any receipt, and do not touch the frozen seven.

### 5.6 Explicitly not requested

- no MiCall source change, no adapter-pin advance, no PR/merge;
- no seven-image rebuild, qualification or P0/P1 gate change;
- no live registry mutation by this agent;
- no reuse of the un-attested overlay as the new identity.

## 6. Current blocker and next owner

The only blocker to executing 5.1 is admission authority: the global worker
lock is held, the watchdog is armed in a non-build mode, and there is no
parent grant for a combined donor rebuild. Owner: PX coordinator (grant,
capacity, named idle boundary, STOP ownership), with ufDF for the kMax512 OCI
request and this agent for the scaffold-fix source/regression identity.
Without a grant, the pin stays frozen and the overlay remains later
provenance only; the issue stays open.
