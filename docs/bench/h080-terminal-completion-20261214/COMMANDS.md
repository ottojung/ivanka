# H080 COMMANDS - exact commands run

```
# clone and pins
git clone https://github.com/ottojung/ivanka.git repo   # at 7b9806781d62fe6544275aaed1a7600f8b289e50
sha256sum bin/*                                          # 407efa7d base / 01a00b7d h079b (predecessor pins)

# builds (fresh, in this clone; binaries byte-identical to predecessor pins)
CARGO_TARGET_DIR=target-base cargo build --release --locked
git checkout -b agent/h080-terminal-completion-current-main-20261214 7b980678
git apply h079b-late-placement.patch                     # from H079b bundle
git add -A && git commit -S -m "H080: complete every contig from read overhangs after pair joins ..."
CARGO_TARGET_DIR=target-cand cargo build --release --locked --features terminal-polish-experiment
sha256sum target-base/release/ivanka target-cand/release/ivanka
#   407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2 (base)
#   01a00b7d339106ca7999f9aa01d0bd4164a431371d5fa7eef4ff237866d491b5 (candidate)

# seal plan (65 cases; hashes of every input/truth/manifest) - before any arm
python3 harness/plan.py                                  # plan.json 7d8dca82...
python3 harness/verify_plan.py                           # 65 cases, 260 hashes, 0 mismatches

# panel (append-only; interrupted at 54/65 by backend failure, recovered, resumed)
./harness/panel.sh                                       # 130 arms, alternating order, env -i,
                                                       # timeout 2400, prlimit --as=4e9 --cpu=2400,
                                                       # shared worker lock, frozen MiCall trim

# post-panel validation
python3 harness/verify_plan.py                           # 0 mismatches (again)
cargo fmt --all -- --check                               # PASS
cargo test --release --locked --features terminal-polish-experiment   # 229+51+13+6 PASS
python3 benchmarks/reference_isolation.py                # PASS

# summary + patch
python3 (inline scorer over evidence/arms)               # evidence/summary.json; GO per sealed rule
git diff 7b980678..cac9360a > h080-late-placement.patch  # sha256 d3977d95... (= sealed H079b patch)

# publication of this branch (Otto-signed code commit cac9360a + this report)
git push origin agent/h080-terminal-completion-current-main-20261214
```
