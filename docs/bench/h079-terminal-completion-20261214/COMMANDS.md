# H079 / H079b COMMANDS

Executed 2026-12-14 on marceline-dev (hostname verified), user lubko.
Repository: https://github.com/ottojung/ivanka.git
Isolated clone: /workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo
Source: 78cc04b0f8d449cb563f36cf65b961f9b11a2f1b (origin/main at start)
Branch: h079-terminal-completion

## Builds

```sh
export CARGO_TARGET_DIR="$(antonina agent cache --id "$ANTONINA_AGENT_ID" --init)"
export CARGO_INCREMENTAL=0
cd /workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo

# base, exact current main
cargo build --release --locked
sha256sum "$CARGO_TARGET_DIR/release/ivanka"
# 407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2

# H079 candidate (early placement, preserved binary)
cargo build --release --locked --features terminal-polish-experiment
sha256sum "$CARGO_TARGET_DIR/release/ivanka"
# 93c038518c391ac43ef7a56a91e9e4f57fa610897169a259b7c1d58aca7659fb

# H079b candidate (late placement, current tree)
git apply /workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/h079b-late-placement.patch
cargo build --release --locked --features terminal-polish-experiment
sha256sum "$CARGO_TARGET_DIR/release/ivanka"
# 01a00b7d339106ca7999f9aa01d0bd4164a431371d5fa7eef4ff237866d491b5
```

## Validation

```sh
cargo fmt --all -- --check                       # PASS
cargo test --release --locked --features terminal-polish-experiment   # PASS 229+51+13+6
python benchmarks/reference_isolation.py        # PASS
python -m benchmarks.run_canonical_suite         # 2800 tests, 12 process/lock flakes in the
                                                # parallel suite; the same three modules pass
                                                # standalone (81/81) on this tree and pristine main
```

## One arm

Frozen MiCall trim uses /workspace/micall-frozen-seven-20261117/ivanka with
/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python and the venv
cutadapt on PATH, `project_code=None`, `use_gzip=True`, empty censored-cycle
list. The assembler arm runs with only PATH and LC_ALL=C in the environment:

```sh
timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary> \
  --reads1 trimmed_R1.fastq --reads2 trimmed_R2.fastq --output contigs.fasta
```

under `flock -s /workspace/ivanka-exploratory-ten-20261121/.global-worker.lock`.
The harness wraps both:

```sh
/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python harness/arm.py \
  --case <case> --binary <binary> --outdir evidence/arms-b/<case> --tag base|h079b
```

## Panels

```sh
harness/plan.py     # sealed evidence/plan.json (H079), ac6914c2...
harness/panel.sh    # H079: 24 primaries + 4 controls, alternating order
harness/panel-b.sh  # H079b: fresh 24 primaries + 4 controls, alternating order
harness/evaluate.py   # applies the sealed H079 rule
harness/evaluate_b.py # applies the sealed H079b rule
```

## Seals

- Predeclaration H079 commit 8c41df1f888afd3aad27f05e08f36b75a2021b4b
  (Otto-signed), plan.json sha256 ac6914c260bd877981cb108bfe5068dceb94fa20caf78c83125dd30ad066dd0b.
- Predeclaration H079b commit f80c602ac01bab1f3ea36a5c2a28e1db88caacf2
  (Otto-signed), plan-b.json sha256 6fcb2909d3ef3b505ca1c71ad5d7b376ac73714fee7882eef5e3bc81805044d5.
- Late-placement patch sha256 d3977d950645791897df3dce70176a21193155c6086d79dbc9a259a55232f915.
