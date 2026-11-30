# SAVAGE deterministic splitter: stream records to patches

The pinned upstream `random_split_fastq.py` retains complete first and second
mate FASTQ records in lists before writing. This separately versioned patch
preserves the first-pass ID-to-patch assignment (including seeded randomness
and the original duplicate-ID behavior), header handling, per-patch order,
mate lookup, filenames and all records. It writes directly to patch files
with an LRU of at most 16 open handles and creates empty patches as before.

The pinned original source and patch hashes are recorded in
`splitter-development.json`. Apply `stream-split.patch` to the exact
`scripts/random_split_fastq.py` from the pinned upstream archive and verify
the patched hash before any prospective guarded build.

Artificial 20,000-pair fixture: every output file is byte-identical for
1, 7 and 23 patches, preserving all 40,000 records, including duplicate
headers. The single-end fixture also matches and preserves all 20,000
records. Both versions return nonzero on a missing mate. The rewrite may
leave partial patch files on invalid input; the parent must not treat a
nonzero exit as success. In the translated-host seven-patch experiment,
child peak RSS was 39,000 versus 14,456 KiB (not whole-container RAM).

This does not change the selected number of patches. The upstream manual
recommends 500–1000x patches for deep sequencing; selecting that number
without a reference is a separate unresolved parameter experiment.
The test used a Python 3 translation of the exact Python 2 script, not a
native guarded pilot. No active image, old receipt, benchmark gate, frozen
MiCall source or disk-space policy is modified.
