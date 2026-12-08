#!/usr/bin/env bash
# Reproduce the evidence transcripts for the m86lRjV end-SNV port.
# Runs in the port checkout; restores evaluation.rs byte-identically on exit.
set -u
cd "$(dirname "$0")/../.."
E="evidence/tenotomy-port-m86lRjV-20261208"
export CARGO_TARGET_DIR=/tmp/opencode/m86lRjV-tenotomy-target
SRC=src/assembler/ranking/evaluation.rs
BAK=/tmp/opencode/m86-evaluation.rs.bak
TMP=/tmp/opencode/m86-capture.out
cp "$SRC" "$BAK"
trap 'cp "$BAK" "$SRC"' EXIT

run() { # $1 title, $2 test filter
  echo "## $1"
  echo "\$ cargo test --locked --bin ivanka $2"
  cargo test --locked --bin ivanka "$2" >"$TMP" 2>&1
  echo "rc=$?"
  grep -E 'FAILED|test result|panicked' "$TMP" | head -6
}

mutate() { # $1 old text, $2 new text
  cp "$BAK" "$SRC"
  python3 - "$SRC" "$1" "$2" <<'PY'
import sys
p, old, new = sys.argv[1:4]
s = open(p).read()
assert old in s, "probe text not found"
open(p, "w").write(s.replace(old, new, 1))
PY
}

GUARD="    let unauditable =
        keep_unauditable_haplotype(seq, support, snv, retained, retained_support, sampled);"

{
  echo "# red/green for end_proximal_supported_snv_neighbour_is_kept"
  echo "# $(rustc --version) / $(cargo --version)"
  mutate "$GUARD" "    let unauditable = false;"
  run "guard forced off - RED required" end_proximal_supported_snv_neighbour_is_kept
  cp "$BAK" "$SRC"
  run "ported guard - GREEN required" end_proximal_supported_snv_neighbour_is_kept
} >"$E/red-green.txt" 2>&1

{
  echo "# fail-closed probes: each mutation must make its named test FAIL"
  mutate "$GUARD" "    let unauditable = false;"
  run "unauditable forced false" end_proximal_supported_snv_neighbour_is_kept
  mutate "$GUARD" "    let unauditable = true;"
  run "unauditable forced true" end_proximal_low
  mutate "support.saturating_mul(4) >= prior_support
                    && " ""
  run "relative-abundance floor removed" end_proximal_low_relative_abundance_is_still_suppressed
  cp "$BAK" "$SRC"
  cmp -s "$BAK" "$SRC" && echo "source restored byte-identically"
} >"$E/failclosed-probes.txt" 2>&1

{
  echo "# validation $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo '$ cargo fmt --all -- --check'
  cargo fmt --all -- --check; echo "rc=$?"
  echo '$ cargo test --locked --all-targets'
  cargo test --locked --all-targets >"$TMP" 2>&1; echo "rc=$?"
  grep -E 'Running|test result' "$TMP"
  echo '$ cargo clippy --locked --all-targets -- -D clippy::correctness -D clippy::suspicious -D clippy::perf -D clippy::complexity'
  LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu cargo clippy --locked --all-targets -- -D clippy::correctness -D clippy::suspicious -D clippy::perf -D clippy::complexity >/dev/null 2>&1; echo "rc=$?"
  echo '# exact structural-lint counts (code_lines) and directory entries'
  rustc -O "$E/loc-probe.rs" -o /tmp/opencode/m86-loc-probe
  /tmp/opencode/m86-loc-probe src/assembler/ranking/evaluation.rs src/assembler/ranking/selection.rs \
    src/assembler/ranking/mod.rs src/assembler/ranking_tests/mod.rs src/assembler/ranking_tests/end_snv.rs \
    src/assembler/ranking_tests/end_snv_negatives.rs src/assembler/run/finish/audit.rs \
    src/assembler/run/finish.rs src/assembler/run/mod.rs
  echo "ranking_tests entries: $(ls src/assembler/ranking_tests | wc -l)"
  echo "run entries: $(ls src/assembler/run | wc -l)"
} >"$E/validation.txt" 2>&1
