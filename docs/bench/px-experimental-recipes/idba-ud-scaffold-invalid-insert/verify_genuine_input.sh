#!/usr/bin/env bash
# End-to-end A/B harness for the IDBA-UD invalid-insert scaffolding repair.
#
# Runs one genuine (or synthetic) interleaved paired-read FASTA through an
# unmodified idba_ud and through the repaired idba_ud, and asserts:
#   * the unmodified binary dies after "invalid insert distance" (SIGSEGV), and
#   * the repaired binary exits 0, prints the fail-closed diagnostic, and still
#     writes contig.fa.
#
# Usage: verify_genuine_input.sh PRISTINE_BIN FIXED_BIN INPUT_FA WORKDIR [LIVE_CONTIG_FA]
#
# INPUT_FA is an interleaved FASTA of paired reads, as produced by
# `fq2fa --merge --filter R1.fastq R2.fastq merged.fa`. The preserved
# benchmark example is
#   /workspace/ivanka-exploratory-ten-20261121/outputs/idba-ud-PX-R080/
#     scratch/assembly_57t6aik0/idba-reads.fa
#   sha256 6e4dd551e3b151074177c4c746a764e1e0a08299182d79e9123c5da7eff52997
# LIVE_CONTIG_FA optionally compares the repaired contig.fa with a preserved
# reference output (e.g. the live image's idba-out/contig.fa).
set -euo pipefail

if [ "$#" -lt 4 ]; then
  sed -n '2,20p' "$0"
  exit 2
fi
PRISTINE=$(readlink -f "$1")
FIXED=$(readlink -f "$2")
INPUT=$(readlink -f "$3")
WORK=$(mkdir -p "$4" && cd "$4" && pwd)
LIVE_CONTIG=${5:-}

export OMP_NUM_THREADS=1
rm -rf "$WORK/pristine-out" "$WORK/fixed-out"

set +e
"$PRISTINE" -r "$INPUT" -o "$WORK/pristine-out" > "$WORK/pristine.log" 2>&1
PRISTINE_RC=$?
set -e

if [ "$PRISTINE_RC" -eq 0 ]; then
  echo "FAIL: unmodified binary exited 0; the input did not trigger the crash"
  exit 1
fi
if ! grep -q "invalid insert distance" "$WORK/pristine.log"; then
  echo "FAIL: unmodified binary failed without the invalid-insert diagnostic"
  exit 1
fi

"$FIXED" -r "$INPUT" -o "$WORK/fixed-out" > "$WORK/fixed.log" 2>&1
if [ ! -s "$WORK/fixed-out/contig.fa" ]; then
  echo "FAIL: repaired binary did not write contig.fa"
  exit 1
fi
if ! grep -q "fail closed, no scaffold produced" "$WORK/fixed.log"; then
  echo "FAIL: repaired binary did not report the fail-closed skip"
  exit 1
fi

if [ -n "$LIVE_CONTIG" ]; then
  if cmp -s "$LIVE_CONTIG" "$WORK/fixed-out/contig.fa"; then
    echo "PASS: repaired contig.fa identical to preserved live output"
  else
    echo "FAIL: repaired contig.fa differs from preserved live output"
    exit 1
  fi
fi

echo "PASS: pristine rc=$PRISTINE_RC (crash); repaired rc=0 with contig.fa"
sha256sum "$WORK/fixed-out/contig.fa"
