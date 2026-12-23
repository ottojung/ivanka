#!/usr/bin/env bash
# Run the 64 declared v32 arms once each: per case, OFF then ON.
set -u
ROOT=/tmp/opencode/PtPif-x0Ksvf-v32-20261223
COHORT=/mnt/slow-drive/workspace/ivanka-synthetic-abundance15-464-20261117
OUT=$ROOT/arms/v32
CASES=$ROOT/ivanka/benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v32-20261223/cohort.tsv
mkdir -p "$OUT"

run_arm() {
  local arm=$1 case=$2
  local bin
  case $arm in
    OFF) bin=$ROOT/bin/ivanka-off ;;
    ON)  bin=$ROOT/bin/ivanka-on ;;
  esac
  local case_dir=$COHORT/$case
  local prefix=$OUT/$arm-$case
  local start end rc elapsed
  start=$(date +%s)
  ( ulimit -v 4000000; ulimit -t 2400; ulimit -c 0
    timeout 900 env -i "$bin" \
      --reads1 "$case_dir/reads/R1.fastq.gz" \
      --reads2 "$case_dir/reads/R2.fastq.gz" \
      --output "$prefix.fasta" ) > "$prefix.log" 2>&1
  rc=$?
  end=$(date +%s); elapsed=$((end - start))
  local logd fastad
  logd=$(sha256sum "$prefix.log" | cut -d' ' -f1)
  fastad=$(sha256sum "$prefix.fasta" 2>/dev/null | cut -d' ' -f1 || echo missing)
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$arm" "$case" "$rc" "$elapsed" "$logd" "${fastad:-missing}" "$bin" \
    > "$OUT/$arm-$case.result"
}
export -f run_arm
export ROOT COHORT OUT

# Fixed arm list in cohort.tsv order, OFF then ON per case.
: > "$OUT/arms.list"
tail -n +2 "$CASES" | cut -f1 | while read -r case; do
  printf 'OFF %s\nON %s\n' "$case" "$case"
done >> "$OUT/arms.list"

xargs -P 8 -n 2 -a "$OUT/arms.list" bash -c 'run_arm "$1" "$2"' _
echo DONE > "$OUT/done.marker"
