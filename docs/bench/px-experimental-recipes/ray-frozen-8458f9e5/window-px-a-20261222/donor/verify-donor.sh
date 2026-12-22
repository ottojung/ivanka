#!/bin/sh
# In-image verification for the Ray zlib donor. Fails closed.
# argv: RAY_ELF_SHA256 RAY_ELF_SIZE DONOR_CONTEXT_MANIFEST_SHA256
# Pure POSIX shell: the frozen parent carries no Python.
set -eu
elf_sha=$1
elf_size=$2
manifest_sha=$3

fail() { echo "FAIL: $*" >&2; exit 1; }

test -n "$elf_sha" || fail "empty ELF sha256"
test "${#elf_sha}" -eq 64 || fail "ELF sha256 is not 64 hex"
test -n "$elf_size" || fail "empty ELF size"
test "${#manifest_sha}" -eq 64 || fail "manifest sha256 is not 64 hex"

# 1. The attested ELF: exact hash, size and executable mode.
test -f /usr/local/bin/Ray || fail "Ray ELF missing"
test ! -L /usr/local/bin/Ray || fail "Ray ELF is a symlink"
test "$(stat -c %a /usr/local/bin/Ray)" = "755" || fail "Ray mode is not 755"
test "$(stat -c %s /usr/local/bin/Ray)" = "$elf_size" || fail "Ray size mismatch"
test "$(sha256sum /usr/local/bin/Ray | cut -d' ' -f1)" = "$elf_sha" \
  || fail "Ray sha256 mismatch"

# 2. The donor context manifest is the sealed one.
test "$(sha256sum /donor/rootfs-manifest.json | cut -d' ' -f1)" = "$manifest_sha" \
  || fail "rootfs manifest sha256 mismatch"

# 3. Every runtime file recorded with a hash matches in-image.
(cd / && sha256sum -c --quiet /donor/runtime-sha256.txt) \
  || fail "runtime file mismatch"
echo "runtime files verified: $(wc -l < /donor/runtime-sha256.txt)"

# 4. The Ray ELF and mpiexec resolve every shared library in-image.
missing=$(ldd /usr/local/bin/Ray 2>&1 | awk '/not found/ {print $1}')
test -z "$missing" || fail "Ray unresolved libraries: $missing"
missing=$(ldd /usr/bin/mpiexec 2>&1 | awk '/not found/ {print $1}')
test -z "$missing" || fail "mpiexec unresolved libraries: $missing"

# 5. Record the real in-image facts.
echo "== Ray =="
sha256sum /usr/local/bin/Ray
stat -c '%a %s %n' /usr/local/bin/Ray
ldd /usr/local/bin/Ray
echo "== mpiexec =="
/usr/bin/mpiexec --version
ldd /usr/bin/mpiexec
echo "DONOR-VERIFY: PASS"
