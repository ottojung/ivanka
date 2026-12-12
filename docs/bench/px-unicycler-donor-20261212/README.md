# Unicycler donor recipe (SPAdes 896694ce + Unicycler 1429301e)

Status: **source-only, reviewed, never executed.** This directory is a
preparation artifact for the next granted exclusive build window; it is not
an image, a receipt or a pilot. It changes no lineage file and is not wired
into `build_plans.json`.

## Verified source identity

| Input | Pin | Verification |
| --- | --- | --- |
| SPAdes source | `ablab/spades` `896694ce5c7a9050a6ffa9fccc950a4cd9f04363` | `spades-v3.15.5.tar.gz` (`9848b69a...`) is byte-identical to the pinned tree: 8490 entries = 8483 regular files + 7 `spades.py` symlinks, 0 missing/extra/mismatched |
| SPAdes archive | `sha256:9848b69a3a6bab4621eb82b71cac6ed96b111c4109c754e283596e9fa3184b1b` | cached at `/workspace/ivanka-exploratory-ten-20261121/dependency-evidence-cache-20261125/` |
| Unicycler source | `rrwick/Unicycler` `1429301eb24df9162f3c9386e8522f942594ae42` | GPL-3.0-or-later, `LICENSE` `8ceb4b9e...` |
| Unicycler C++ artifact | `cpp_functions.so` `293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668` | the preserved donor artifact `/workspace/ivanka-exploratory-ten-20261121/native/unicycler-pinned/cpp_functions.so` matches this exactly; its log shows g++ 12.2.0 (Debian bookworm) |

The SPAdes archive-to-commit check is reproducible with
`git clone --filter=blob:none https://github.com/ablab/spades`, fetching
`896694ce`, and comparing each archive member's Git blob hash to
`git ls-tree -r 896694ce`; `verify_spades_archive.py ARCHIVE REPO COMMIT`
does this and reports 8490 entries with no mismatch.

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

## What the window must produce

1. First build pass with `SPADES_CORE_SHA256` empty: record
   `/opt/spades/bin/spades.py` and `/opt/spades/bin/spades-core` hashes.
2. Second pass with the recorded core hash: fails closed if the build is not
   reproducible.
3. `donor_image_id` from the second pass.
4. The final adapter image from the donor and `5ad7874f`, then
   `final_image_sha256` in `frozen_unicycler_lineage.json`.
5. One physical and one synthetic canary from the frozen input manifest.

## Why it has not run

The shared `.global-worker.lock` is held shared by the live PX supervisor
and P1 runners; `exploratory_runtime/launch.py` takes `LOCK_EX` for
`--mode build`, the parallel slot is pilot-only, and no build/donor/window
authorization exists. The source inputs, the adapter recipe and the
attestation procedure are ready; only the exclusive window is missing.

See `Containerfile.donor-spades-896694ce` in this directory.
