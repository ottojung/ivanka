#!/usr/bin/env bash
# Run one declared arm under the issue's native limits, no retry.
# usage: arm.sh ARM BINARY CASE_DIR OUT_PREFIX
set -u
ARM=$1 BIN=$2 CASE=$3 PREFIX=$4
( ulimit -v 4000000; ulimit -t 2400; ulimit -c 0
  timeout 900 env -i "$BIN" \
    --reads1 "$CASE/reads/R1.fastq.gz" \
    --reads2 "$CASE/reads/R2.fastq.gz" \
    --output "$PREFIX.fasta" ) > "$PREFIX.log" 2>&1
rc=$?
echo "$ARM rc=$rc"
exit "$rc"
