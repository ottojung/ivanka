# Commands (continuation, 2026-12-12)

Host: marceline-dev (x86_64 Linux). Working root:
`/workspace/IcmMhlbRnmem7GM2q4GSIY-sharp-pxc-20261212`.
The prior sealed artifact
`/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact` was read
only.

## 1. Board and host

```
hostname    # marceline-dev
antonina board show --id lOL3vqAAfepDN53KggHDNO-guest --page 1 --json
antonina board show --id lOL3vqAAfepDN53KggHDNO-guest --page 2 --json
```

Read all 100 messages, including the 2026-12-11T13:35Z saddle awaiting-human
packet and the 17:44Z PX-C handoff.

## 2. Prior artifact (reuse, verify instead of trusting)

```
cd /workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact
sha256sum -c SHA256SUMS        # 37/37 OK
```

## 3. Policy identity at the current main

```
D=/workspace/IcmMhlbRnmem7GM2q4GSIY-sharp-pxc-20261212
mkdir -p $D && cd $D
git clone --filter=blob:none --no-checkout https://github.com/ottojung/ivanka.git ivanka
cd ivanka
git sparse-checkout init --cone
git sparse-checkout set AGENTS.md docs benchmarks scripts
git checkout main
git rev-parse HEAD             # b1cd48b047af1924d41ed8c92eb4652eaeb5022e
sha256sum AGENTS.md docs/intents/021-alignment-ram-qualification.md
```

Frozen MiCall clone (read only):

```
cd $D
git clone --filter=blob:none --no-checkout https://github.com/ottojung/MiCall.git micall
cd micall
git sparse-checkout init --cone && git sparse-checkout set micall
git checkout 8458f9e5d34c39a6694b1fb6a40e055d7ce89553
sha256sum micall/utils/referenceless_contig_stitcher.py   # 4ad49cba...
```

Watchdog clamp at the policy base:

```
cd $D/ivanka
grep -n DEFAULT_WALL_SECONDS benchmarks/fail_closed_guard/watchdog.py \
  benchmarks/fail_closed_guard/watchdog_contract.py \
  benchmarks/fail_closed_guard/copy_overlay.py
```

## 4. Exact input retention check

The recorded Stage-0 input no longer exists at its path, so it was searched
for by exact size and hash:

```
find /workspace -xdev -type f -size 1596580c | while read f; do
  [ "$(sha256sum "$f" | cut -d' ' -f1)" = \
    088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61 ] && echo "MATCH $f"
done
# same over /tmp and /home/lubko; no match anywhere
ls -la /workspace/ivanka-exploratory-ten-20261121/outputs/penguin-PX-H292/
```

## 5. Reconciliation

```
cd $D/continuation-20261212
CURVE=/workspace/dKeXsXMyyyCkZCw47fmAMW-travelers-pxc-20261211/artifact/evidence/stitcher-scaling.json
sha256sum $CURVE      # 09706d46...
python3 reconcile_profile.py --curve $CURVE \
  --json-out evidence/profile-reconciliation.json > evidence/profile-reconciliation.txt
```

## 6. Journal replay against the corrected profile

```
cd $D/continuation-20261212
O=/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact
python3 replay_journal.py --evidence $O/evidence/stage0-exact-544-attempt3 \
  --peak-rss 6451040256 --peak-vsz 22914629632 --stage0-seconds 2685.2 \
  --expected-stitched-sha256 d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe \
  --json-out evidence/replay-attempt3.json
python3 replay_journal.py --evidence $O/evidence/stage0-exact-544 \
  --peak-rss 6215901184 --peak-vsz 22684151808 --stage0-seconds 2555.951 \
  --json-out evidence/replay-attempt2.json
```

## 7. Bounded runs on the retained 5-contig smoke input

Inputs are copied into `inputs/` so the evidence is self-contained
(`first5.fasta`, `R1.fastq.gz`, `R2.fastq.gz`).

```
cd $D/continuation-20261212
S=/workspace/qai-repo/repos/MiCall/.venv/lib/python3.12/site-packages
# positive: exact corrected profile, including RLIMIT_AS
PYTHONPATH=$D/micall:$S python3 bounded_stitcher.py run \
  --out evidence/smoke-corrected-profile \
  --soft-limit 7257420288 --hard-limit 8063800320 \
  --address-space 27497555559 --wall-seconds 3854 --no-idle-gate -- \
  /home/lubko/.local/bin/python3.12 -m micall.core.contig_stitcher without-references \
  inputs/first5.fasta evidence/smoke-corrected-profile/stitched.fasta \
  --fastq1 inputs/R1.fastq.gz --fastq2 inputs/R2.fastq.gz \
  --minimum-read-depth 1 --read-length 150
# negative control: 1 GiB address space must abort
PYTHONPATH=$D/micall:$S python3 bounded_stitcher.py run \
  --out evidence/smoke-as-guard-negative \
  --soft-limit 7257420288 --hard-limit 8063800320 \
  --address-space 1073741824 --wall-seconds 3854 --no-idle-gate -- \
  /home/lubko/.local/bin/python3.12 -m micall.core.contig_stitcher without-references \
  inputs/first5.fasta evidence/smoke-as-guard-negative/stitched.fasta \
  --fastq1 inputs/R1.fastq.gz --fastq2 inputs/R2.fastq.gz \
  --minimum-read-depth 1 --read-length 150
```

## 8. Focused tests

```
cd $D/continuation-20261212
python3 -m unittest -v test_bounded_stitcher > evidence/test-bounded-stitcher.log 2>&1
# 23 tests, OK
```

## 9. Diffs and seal

```
P=/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact
for f in bounded_stitcher.py test_bounded_stitcher.py analyze_design.py; do
  diff -u $P/$f $D/continuation-20261212/$f > $D/continuation-20261212/diffs/${f%.py}.diff || true
done
cd $D/continuation-20261212
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
```

## 2026-12-14 continuation: correctness checks

Run from this directory at origin/main `47341aae` with the frozen MiCall
clone at `8458f9e5` (`micall/utils/referenceless_contig_stitcher.py`
`4ad49cba...`).

```sh
# Unit suites (no arm, no container).
python3 -m unittest -v test_bounded_stitcher      # 45 tests
python3 -m unittest -v test_analyze_design        # 13 tests
python3 -m unittest -v test_make_dispositions     # 5 tests

# Design records and exact dispositions.
python3 make_design_checks.py                     # 43: 36 hold / 7 fail
python3 check_exact_input.py \
  --curve inputs/stitcher-scaling.json --stage0-summary stage0-summary.json \
  --measure stage0-attempt3/measure.json --journal stage0-attempt3/status.jsonl \
  --stitched stage0-attempt3/stitched.fasta \
  --expected-curve-sha256 09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3 \
  --expected-input-sha256 088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61 \
  --expected-stitched-sha256 d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe \
  --json-out evidence/exact-input-checks.json
# Add --exact-input PATH only when the 544-contig input is actually retained.
python3 make_dispositions.py                     # 59: 44 PASS / 15 WAIVED / 0
python3 reconcile_profile.py --curve inputs/stitcher-scaling.json \
  --json-out evidence/profile-reconciliation-v2.json

# Real frozen-stitcher smoke. The shared pool is active, so --no-idle-gate is
# used at low priority; no arm is touched and no STOP or exclusive lock is taken.
M=/workspace/Ykr4otf7ZYBKXHbyLQlu4u-congress-pxc-20261214/micall-pin
S=/workspace/qai-repo/repos/MiCall/.venv/lib/python3.12/site-packages
PY=/home/lubko/.local/bin/python3.12
PYTHONPATH=$M:$S $PY bounded_stitcher.py run \
  --out evidence/smoke-corrected-20261214/run \
  --soft-limit 7257420288 --hard-limit 8063800320 \
  --address-space 27497555559 --wall-seconds 3854 --no-idle-gate -- \
  $PY -m micall.core.contig_stitcher without-references \
  inputs/first5.fasta evidence/smoke-corrected-20261214/stitched.fasta
# guard negative: --soft-limit 20000000 --hard-limit 1000000000
# wall refusal: --wall-seconds 3854 --require-realizable-wall (exit 2, no out dir)

# Seal.
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
```

## 2026-12-15 continuation: fixture validation

At origin/main `10db915c` (the reviewed Stage-0/teardown fix) with the frozen
MiCall pin `8458f9e5` (stitcher `4ad49cba...`).

```sh
# Canonical fixture tests (no MiCall dependency): 11 tests.
python3 -m unittest -v test_fixture_validation

# Real frozen stitcher through the bounded runner. The shared pool was active,
# so this ran at nice 19 with --no-idle-gate; no arm, lock or STOP was touched.
M=/workspace/vo2opqFM-satin-pxc-lOL3-20261215/micall
S=/workspace/qai-repo/repos/MiCall/.venv/lib/python3.12/site-packages
nice -n 19 python3 fixture_harness.py \
  --out evidence/fixture-validation-20261215 \
  --python /home/lubko/.local/bin/python3.12 \
  --micall "$M" --site-packages "$S" --no-idle-gate
sha256sum -c evidence/fixture-validation-20261215/SHA256SUMS
```

## 2026-12-20 continuation: retained input, projection range, cap arithmetic

Run from this directory at origin/main `fae51c77` with the retained exact
input `../pxc-penguin-exact-input-20261220/unstitched_contigs.fasta`
(sha256 `088a26ed...`).

```sh
python3 -m unittest -v test_check_exact_input      # 15 tests
python3 -m unittest -v test_derive_parameters      # 21 tests

# Same 9 hold / 7 fail; now records every projection pairing and the
# 10 GB-cap arithmetic (H margin, W shortfall, smallest H for W).
python3 check_exact_input.py \
  --curve inputs/stitcher-scaling.json --stage0-summary stage0-summary.json \
  --measure stage0-attempt3/measure.json --journal stage0-attempt3/status.jsonl \
  --stitched stage0-attempt3/stitched.fasta \
  --expected-curve-sha256 09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3 \
  --expected-input-sha256 088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61 \
  --expected-stitched-sha256 d73e395688bd928c94f2a4ab4d93b908ebbe0b4732e7ea4d1edd00d7cba048fe \
  --exact-input ../pxc-penguin-exact-input-20261220/unstitched_contigs.fasta \
  --json-out evidence/exact-input-checks-retained-20261220.json

python3 derive_parameters.py \
  --curve inputs/stitcher-scaling.json \
  --stage0-measure stage0-attempt3/measure.json \
  --stage0-journal stage0-attempt3/status.jsonl \
  --arm-wall inputs/px-penguin-wall-times.json \
  --watchdog-source ../../../benchmarks/fail_closed_guard/watchdog.py \
  --json-out evidence/parameter-derivation.json

find . -type f ! -name SHA256SUMS ! -path '*/__pycache__/*' -print0 \
  | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS                            # 117/117
```
