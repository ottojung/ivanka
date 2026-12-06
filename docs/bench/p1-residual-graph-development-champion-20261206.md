# Residual graph development champion — 2026-12-06

Development promotion only. Formal P1 and prior measured checkpoints
remain separately pinned and immutable. No historical run was repeated.

Exact measured source `405249486cb4c629fc2a93e82a6cc5a248b31e65`.
Native binary SHA256 `673d59718f602e22679f0a89baa0bfe20e972b14e4c2e3133bd2967ba638b380`.
Portable overlay SHA256 `afc96bb5c0a25872a330085b16d88ed5a9cc5b1d85b600d1334898fc7e576f8d`.
Additional tests commit `d96f856b72912230efb1500b0ef07d532ce25371`:
release ELF .text, .rodata, .data and .eh_frame identical to the measured
native artifact, but full file digest differs. Provenance retains the
exact measured artifact rather than substituting this rebuild.

The last-resort fallback operates only when existing pair selectors
refuse and a residual candidate explains at least 5% novel distinct
read pairs. Its canonical 32-mer graph is bounded to 20,000 sampled
original pairs and one million distinct edges; overflow abandons the
experiment. It follows observed edges using abundance consistency and
extracts contiguous intervals supported by a distributed, bounded-gap
collinear anchor chain against de novo scaffolds. At most 32 additional
paths; exact paired-read coverage, exclusivity, novelty and baseline
retention constraints still apply. No reference, truth, case identifier,
or expected genome length enters assembly. The monotone cost transform
avoids an extra shared-library dependency; frozen MiCall is unchanged.

Fixed native screen 758/758: 757 byte-identical to PR965, one gain and
zero losses. All 198 physical and 96 replacement outputs identical.
Complex mixture s010 4791.300754210146 -> 9878.973538215061.
SHA256 `2f0b50e682c341cfee9e692d2ebab1d1e24ed0d1eb559bb6c1db9ad18b964cf9` at `/workspace/ivanka-development-20261206T0604Z/graph-portable-screen.jsonl`.

Separate nonofficial prospective seed tests: 20/20, two gains, 18
identical. Complex mixture s6001 4994.810047747561 -> 9969.51580863957;
s6003 4990.718779003816 -> 9966.941253934034. Eight controls unchanged.
No official P2 seeds used; this is a small exploratory generalization
check, not P2 qualification. Results SHA256:
`e78e9b895f56278f8721e6e49e842a5a3d1acd6d5573352b6beb542d55b7b16c` (12 related-strain cases)
and `fbfb3522e337cea7f52d2db87a5af2c7568a79e8ed19b31374f628b5e4e9d754` (8 controls).

Frozen MiCall guarded overlay on s010 achieved 9878.973538215061,
106.017% of best frozen rival. Whole-container sampled RSS 378589184
bytes versus earlier formal pair-cover 374796288 (+1.01%).
Not a direct-parent integrated RAM comparison or RAM dominance proof.
Registration `2fd8831c3c333438d25ca646b4e7da769321044613c5868515c4877538fca865`.
Independently verified signed snapshot `68e00e8adb88af3f6b9387db3935390a62720953` contains exact
source, artifact and H059. 204 Rust tests, canonical Clippy, 21
reference-isolation tests and both CI jobs pass.
