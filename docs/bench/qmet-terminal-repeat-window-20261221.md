# QMET! terminal-repeat repair window (2026-12-21)

Branch `qmet/HC47QXVFRzscf9XfNoUzLf-gypsy-terminal-repeat`, based on
`origin/maxloop/next` `257fc7085fc7a1d58bd0a7599c43c40af3a1487f`.
This is a native assembler proxy, never a QMET! claim: only the measuring
loop's 662-row campaign decides QMET!.

## Change

`circle::repair` reopens a closed path that repeats an exact suffix at its
beginning. The overlap search was bounded to 256..512 bp. A proviral HIV
LTR is about 634 bp, and a terminal repeat longer than every read and
fragment leaves no read-supported junction: with the 512 bp ceiling the
walk was never reopened and the overlap could be reported twice.

The repair path now searches 256..1024 bp. `MAX_REPAIR_OVERLAP` is separate
from the rotation window (`cyclic` still uses 256..512), and the existing
length guard (`2 * 512 + 2500`) and the seam evidence check are unchanged.
Every 513..1024 bp candidate therefore still needs original reads covering
every 125-mer across the retained core's seam, exactly like the shorter
ones. Fixtures in `circle/breakpoint/dip/tests/long_repeat.rs` cover 256,
300, 500, 634 (HIV LTR), 700 and 1024 bp terminal repeats and assert that
the walk is returned once with the overlap dropped, plus one contig with no
terminal repeat that must not be opened. `polish/tests/repeat.rs` now also
covers 300, 634 and 700 bp repeats.

## Validation on the committed tree

- `cargo fmt --all -- --check`: pass.
- `cargo test --release --locked --all-targets`: 260 + 53 + 13 + 6 tests
  pass, 0 failed.
- CI clippy deny set (`cargo clippy --locked --all-targets -- -D
  clippy::correctness -D clippy::suspicious -D clippy::perf -D
  clippy::complexity`): exit 0; only non-denied style warnings.
- `benchmarks/reference_isolation.py`: pass.

## Native output-identity and metric comparison

Method: release binaries of `origin/maxloop/next` 257fc708 (base) and of
this branch, run with the ordinary invocation
`ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fasta` on
all 464 synthetic cases of `/workspace/ivanka-synthetic-abundance15-464-20261117`.
`benchmarks/known_truth_eval.py` was applied only after assembly.

Synthetic inputs: **464/464 outputs byte-identical**. No output changed, so
no metric can change; summed best truth alignment is 2,769,183 and 32 exact
truth haplotypes on both builds (the twelve empty low-depth outputs count 0).
One supplementary run with the repair minimum lowered to 150 bp was also
464/464 identical, so the shorter-repeat side of the window is inert on this
cohort as well.

Physical control set: the twelve documented controls (R090, R098, R107,
R111, R120, R127, R131, R142, R152, R169, R184, R198) recovered from the
campaign's preserved `physical-inputs` tree
`/workspace/.janise-bin/39fdfd93e46dc754`, run with the same ordinary
invocation and no truth: **12/12 outputs byte-identical**. CPU and peak RSS
differ only by host noise (parallel runs under the live measuring campaign,
for example R107 92.18 s -> 81.99 s and R120 16.71 s -> 14.04 s with
identical output); no output changed, so no metric delta is attributed.

Every changed output: none on the 464 synthetic cases or the twelve
physical controls.
