#!/bin/bash
# Build the declared arms for the 18059 source bisection.
# ON64 at all six commits; OFF at both endpoints. All builds are --release
# --locked with an explicitly owned disposable target directory.
set -euo pipefail
ROOT=/workspace/3pk6FRXtH91v8xmwgAfXDq-gasped-x0Ksvf-source-bisect-20261214
export CARGO_TARGET_DIR="$ROOT/target"
export CARGO_INCREMENTAL=0
mkdir -p "$ROOT/evidence/bin" "$ROOT/evidence/logs"

build() {
  local commit=$1 arm=$2
  shift 2
  echo "== $commit $arm $*" >&2
  ( cd "$ROOT/arms/$commit"
    cargo build --release --locked "$@" > "$ROOT/evidence/logs/build-$commit-$arm.out" 2> "$ROOT/evidence/logs/build-$commit-$arm.err"
    cp "$CARGO_TARGET_DIR/release/ivanka" "$ROOT/evidence/bin/ivanka-$commit-$arm"
    sha256sum "$ROOT/evidence/bin/ivanka-$commit-$arm" >> "$ROOT/evidence/bin/SHA256SUMS"
  )
}

for commit in b78b17df 532702ca e6077b08 02aa0a2e c8b48215 360fa1e0; do
  build "$commit" on64 --features umi-multimolecule-strand-experiment
done
for commit in b78b17df 360fa1e0; do
  build "$commit" off
done
echo "builds complete" >&2
