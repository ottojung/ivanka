# Donor recipe preflight (no build, no window)

Read-only checks against the pinned inputs and the actual base image. They
do not replace a build receipt: the SPAdes compile and the attested hashes
still require the exclusive guarded window.

## Source identity

- `spades-v3.15.5.tar.gz` sha256 is `9848b69a...`, the lineage pin.
- Every archive member was compared to the Git tree at `ablab/spades`
  `896694ce`: 8490 tree entries = 8483 regular files + 7 symlinks,
  0 missing, 0 extra, 0 blob-hash mismatches. Reproduce with
  `verify_spades_archive.py`.
- `assembler/VERSION` is `3.15.5`; `assembler/spades_compile.sh` honours
  `PREFIX` (passes it as `CMAKE_INSTALL_PREFIX`) and `-j`. The install rules
  put `spades.py`, `spades_init.py` and `spades-core` in `$PREFIX/bin`.
- The preserved `cpp_functions.so` is `293f8406...`, built with g++ 12.2.0.

## Base image

`MICALL_PARENT_IMAGE=da795bbd...` is manifest
`sha256:52e6bed1...`, Debian 12 (bookworm), with `g++-12` (12.2.0),
`gcc-12`, `make`, `git`, `zlib1g-dev`, `python3` (3.11 with
`python3-distutils`) and `uv`. `cmake` and `libbz2-dev` are absent, so the
recipe's `apt-get install` line is needed. `/opt/venv/bin/python3` is
CPython 3.12.16; its `pyvenv.cfg` sets `include-system-site-packages =
false`, and the venv has no `setuptools`, `pip` or `.pth` files.

## Why the recipe needed a fix

Python 3.12 removed `distutils`, and both tools import it:

- `assembler/src/spades_pipeline/support.py` imports
  `distutils.version` at module scope, and `spades.py` imports `support`
  at startup, so `spades.py --version` fails under the venv.
- Unicycler's `setup.py` imports `distutils.core` before its `ez_setup`
  fallback, so `python3 setup.py install` fails under the venv too.

The venv is first in `PATH`, so plain `python3` is 3.12. Debian's
`python3-setuptools` installs into the system Python 3.11, which the venv
cannot see.

Installing `setuptools` into the venv would fix the donor build but not the
final adapter image: the adapter runs `uv sync --frozen` against
`/opt/venv`, and MiCall's `uv.lock` does not contain `setuptools`. A local
experiment (empty-dependency project, `uv sync --frozen` against a venv)
uninstalled both a `uv`-installed `setuptools` and a console-script package
installed with `setup.py install`. So the native tools must stay outside
the venv.

The recipe now installs both tools on the system Python 3.11, which still
ships `distutils`: Unicycler via `/usr/bin/python3 setup.py install`, and a
`/usr/local/bin/spades.py` wrapper that runs the installed SPAdes script
with `/usr/bin/python3`. `/usr/local/bin` precedes `/opt/spades/bin`, and
`spades_init.py` finds `spades-core` beside the real script, so no SPAdes
file is modified. `apt` provides `python3-setuptools` for 3.11.

## Remaining risk

The SPAdes C++ compile already succeeded in the executed donor pass of
2026-12-12 (SPAdes core `c3cb44db…`). The revision's one new leg —
installing Unicycler on the system Python 3.11 — was executed 2026-12-13
in a chroot of the read-only mounted frozen parent on marceline-dev: the
pinned Unicycler tree (without `.git`) was bind-mounted into scratch with
the extracted `python3-setuptools`/`python3-pkg-resources`
`66.1.1-1+deb12u2` packages (`.deb` SHA-256 `96f934b8…`/`25dfb378…`),
`/usr/bin/python3 setup.py install --root=<scratch>` exited 0, the
installed `cpp_functions.so` reproduces the lineage pin `293f8406…`, and
the installed console script (`#!/usr/bin/python3`, outside `/opt/venv`)
imports and prints help under 3.11. The chroot needed a writable
`/dev/null` shim (a chroot artefact; a real build provides one natively).
Still unexecuted in recipe form: the `apt-get` line itself (the same
`.deb` versions were verified by extraction), and the `spades.py`
wrapper, which remains reasoned from the sources. The recipe's two-pass
`SPADES_CORE_SHA256` check remains the reproducibility guard for the donor
core.
