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
`gcc-12`, `make`, `git`, `zlib1g-dev`, `python3` and `uv`. `cmake` and
`libbz2-dev` are absent, so the recipe's `apt-get install` line is needed.
`/opt/venv/bin/python3` is CPython 3.12.16 and its `pyvenv.cfg` sets
`include-system-site-packages = false`.

## Why the recipe needed a fix

The venv is first in `PATH` and has no `setuptools` or `pip`. Python 3.12
removed `distutils`, and both tools import it:

- `assembler/src/spades_pipeline/support.py` imports
  `distutils.version` at module scope, and `spades.py` imports `support`
  at startup, so `spades.py --version` would fail.
- Unicycler's `setup.py` imports `distutils.core` before its `ez_setup`
  fallback, so `python3 setup.py install` would fail.

Debian's `python3-setuptools` installs into the system Python 3.11, which
the venv cannot see. The recipe now installs `setuptools==75.6.0` into the
venv with `uv` before the Unicycler install, and no longer installs the
unused Debian package.

`setuptools` 75.6.0 is on PyPI with `requires_python >=3.9`; its wheel is
`sha256:ce74b49e8f7110f9bf04883b730f4765b774ef3ef28f722cce7c273d253aaf7d`
and contains `distutils-precedence.pth`, `_distutils_hack`, and
`setuptools/_distutils/{version,dir_util,core}.py`, which are the modules
the two imports need.

## Remaining risk

The SPAdes C++ compile with g++ 12.2 has never run; a compiler error would
still surface in the window. The recipe's two-pass `SPADES_CORE_SHA256`
check remains the reproducibility guard for the donor core.
