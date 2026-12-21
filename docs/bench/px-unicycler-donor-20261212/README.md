# Unicycler donor recipe (SPAdes 896694ce + Unicycler 1429301e)

Status: **executed 2026-12-13 from this revision on marceline-dev; both
images are no longer present** (verified 2026-12-21, see the
[image loss note](../px-unicycler-image-loss-20261220.md)). The
donor is `localhost/ivanka-exploratory-unicycler-donor:896694ce-20261213`,
image ID `12ae8f12…`, manifest `sha256:871c90d2…`; the final adapter image
built from it and adapter `5ad7874f` is
`localhost/ivanka-exploratory-unicycler:5ad7874fe193-spades896694ce`,
image ID `865b3924…`, manifest `sha256:1259ca8e…`. The attested
`spades_core_sha256`, `donor_image_id` and `final_image_sha256` are recorded in
`frozen_unicycler_lineage.json` under `attested_build`. Neither image is a
benchmark image, and no registry, pilot or canary was written.

The 2026-12-12 executed donor (`23aa87fb…` / `sha256:b9f18005…`) installed the
native tools inside the MiCall venv, which the final adapter image's
`uv sync --frozen` would prune (see "Adapter-stage constraint"); it is
superseded by the 2026-12-13 donor built from the system-Python revision.

## Verified source identity

| Input | Pin | Verification |
| --- | --- | --- |
| SPAdes source | `ablab/spades` `896694ce5c7a9050a6ffa9fccc950a4cd9f04363` | `spades-v3.15.5.tar.gz` (`9848b69a...`) is byte-identical to the pinned tree: 8490 entries = 8483 regular files + 7 `spades.py` symlinks, 0 missing/extra/mismatched |
| SPAdes archive | `sha256:9848b69a3a6bab4621eb82b71cac6ed96b111c4109c754e283596e9fa3184b1b` | cached at `/workspace/ivanka-exploratory-ten-20261121/dependency-evidence-cache-20261125/` |
| Unicycler source | `rrwick/Unicycler` `1429301eb24df9162f3c9386e8522f942594ae42` | GPL-3.0-or-later, `LICENSE` `8ceb4b9e...` |
| Unicycler archive | `sha256:62cb582468f18b3597e818990f4a6d15e58d3115300695eb92f776b5f549512e` | GitHub archive of the pinned commit extracts byte-identically to the checkout (`diff -r` empty) |
| Unicycler C++ artifact | `cpp_functions.so` `293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668` | the preserved donor artifact `/workspace/ivanka-exploratory-ten-20261121/native/unicycler-pinned/cpp_functions.so` matches this exactly; its log shows g++ 12.2.0 (Debian bookworm) |

The SPAdes archive-to-commit check is reproducible with
`git clone --filter=blob:none https://github.com/ablab/spades`, fetching
`896694ce`, and comparing each archive member's Git blob hash to
`git ls-tree -r 896694ce`; `verify_spades_archive.py ARCHIVE REPO COMMIT`
does this and reports 8490 entries with no mismatch. The Unicycler archive is
`https://codeload.github.com/rrwick/Unicycler/tar.gz/1429301e...`; extracting
it and diffing against a checkout of the pin reports no difference.

## Preflight

[`PREFLIGHT.md`](PREFLIGHT.md) records the read-only checks against the
base image and the pinned inputs. They found one recipe defect: the venv's
Python 3.12 is first in `PATH`, excludes system site-packages and has no
`setuptools`, while both SPAdes' `support.py` and Unicycler's `setup.py`
import `distutils` (removed in 3.12). The adapter's `uv sync --frozen` also
prunes anything outside MiCall's lockfile from that venv, so the native
tools are now installed on the system Python 3.11 (which still ships
`distutils`) instead: Unicycler with `/usr/bin/python3 setup.py install`,
and a `/usr/local/bin/spades.py` wrapper that runs the real SPAdes script
with `/usr/bin/python3`.

## Adapter-stage constraint

The executed donor cannot feed the final adapter image unchanged. Its
Unicycler lives in the MiCall venv
(`/opt/venv/lib/python3.12/site-packages/unicycler`, `/opt/venv/bin/unicycler`),
and both the base and the donor set `UV_PROJECT_ENVIRONMENT=/opt/venv`. The
adapter recipe at `5ad7874f` runs
`uv sync --frozen --managed-python --project /opt/micall …`, and `uv sync`
removes extraneous packages by default (`--inexact` is the documented opt-out;
uv 0.10.12). A disposable local experiment confirmed that it uninstalls both a
`uv`-installed `setuptools` and a console-script package installed with
`setup.py install`. Building the adapter image from donor `23aa87fb…` would
therefore delete `unicycler` and the venv `setuptools`, and SPAdes' Python
entry point would fall back to the venv's Python 3.12 without `distutils`.
The donor's native smoke does not cover this: it ran in the donor image
directly, not after the adapter's sync.

The current recipe avoids the pruning by installing both tools outside the
venv. It produced the 2026-12-13 donor and final adapter images recorded
above; the Unicycler install leg was also executed in a chroot of the frozen
parent and reproduced the pinned `cpp_functions.so` hash (see
[`PREFLIGHT.md`](PREFLIGHT.md)).

## Window status

Done 2026-12-12 (see the executed record below):

1. First build pass with `SPADES_CORE_SHA256` empty recorded
   `/opt/spades/bin/spades.py` `66626872…` and `/opt/spades/bin/spades-core`
   `c3cb44db…`.
2. Second pass with the recorded core hash rebuilt from scratch and reported
   `/opt/spades/bin/spades-core: OK`.
3. `donor_image_id` is image ID `23aa87fb…`, manifest `sha256:b9f18005…`.
   Superseded by the 2026-12-13 system-Python donor.

Done 2026-12-13:

4. Donor pass from the current recipe (tools outside the venv), with its own
   two-pass core hash: image ID `12ae8f12…`, manifest
   `sha256:871c90d2…`, `spades-core` `c3cb44db…` reproduced by pass 2.
5. Final adapter image from that donor and `5ad7874f` on the plan tag
   `…:5ad7874fe193-spades896694ce`: image ID `865b3924…`, manifest
   `sha256:1259ca8e…`; `final_image_sha256` recorded in the lineage.

Still needed:

6. One physical and one synthetic canary from the frozen input manifest.
   Blocked: the pilot registry does not name this image, so launcher admission
   is refused until build-mode registry authority (or an armed supervisor
   dispatch) is available.
7. Cut the adapter pin over to the diagnostic `--verbosity 2` branch
   (`df3f960e`, parent `5ad7874f`) with its own image rebuild, if desired.

## Executed build record (2026-12-12)

The shared `.global-worker.lock` was momentarily free with no `STOP`, no
`P1_BOUNDARY_CLAIM` and no active lease, so one bounded donor build ran under
`flock` on that lock on marceline-dev. No registry, lineage, receipt or
frozen-MiCall state was written.

- First executed attempt (recipe before this fix): the SPAdes 3.15.5 build
  and install succeeded, then Unicycler's `setup.py install` failed with
  `ModuleNotFoundError: No module named 'distutils'` because the frozen
  parent's venv is Python 3.12. That attempt's log was overwritten by the
  rebuild; the failing recipe is the pre-fix file in git history.
- After installing `setuptools==75.6.0` (whose distutils shim resolves the
  pinned import), a rebuild reused the completed layers and produced image
  `7fe80098…` with SPAdes core `c3cb44db…`.
- Final pass with `SPADES_CORE_SHA256=c3cb44db…`: changing a build arg
  invalidated the cache, so buildah re-executed `apt-get`, the archive COPY
  and the entire SPAdes compile, and the final `sha256sum -c` reported
  `/opt/spades/bin/spades-core: OK`: the recorded hash was reproduced by a
  genuine rebuild. Image ID
  `23aa87fba3ab1e540b74a0bbe1a1bcaccabfe24f1b2e016c8e9ff96dceec573b`,
  manifest `sha256:b9f18005cc46fb898003c59436e581877dcd725d686943b3248de58bef2b73d7`,
  4,386,183,967 bytes.
- Independently re-hashed from the image (not from the build log):
  `spades.py` `6662687222f6d9a345a167fb4107a10e60ca4b06f28cbc93d2362dcc676acbfa`,
  `spades-core` `c3cb44dbff142b52ea96ed8e476a66bdae2b7dbffd3bd312a49efc03d3d26e45`,
  `cpp_functions.so` `293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668`
  (equal to the lineage pin), `SPAdes v3.15.5`, `Unicycler v0.5.1`.
- The core hash is build-environment-specific: the earlier host source build
  reported `2d01b2ba…`, this image build attests `c3cb44db…`. The 2026-12-13
  donor from the system-Python revision reproduced the same `c3cb44db…`, and
  that donor's provenance is what `frozen_unicycler_lineage.json`
  `attested_build` records.
- Reproducibility caveat: the `apt-get` packages are unpinned and the parent
  is referenced by image ID, so the core hash is reproduced in this
  environment, not proven portable to another one.
- Bounded native smoke in the built image (2000 real frozen physical pairs,
  no reference, 4 GB container memory limit, no network): Unicycler v0.5.1
  assembled one 1,231 bp contig, `assembly.fasta` sha256
  `fd9c30d05d5a27b96ea8e13e24dd1abe6aa14f133af45e157ee527c7cd538ff4`.
  An earlier toy input with near-uniform coverage was rejected by SPAdes's
  coverage model (`Invalid kmer coverage histogram`); that is an input
  property, not an image defect. The retained log records the failure, not
  the container's memory/network flags, which were the run's fixed guard
  arguments.

## What still needs a window

One physical and one synthetic canary from the frozen input manifest, then
registry migration. The pilot registry does not name this image and the
parallel launcher path is pilot-only, so the canary still needs build-mode
registry authority (or supervisor dispatch under an armed watchdog). Adopting
the diagnostic `--verbosity 2` pin `df3f960e` would need its own image rebuild
first.

See `Containerfile.donor-spades-896694ce` in this directory.
