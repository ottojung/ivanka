# SAVAGE: input orientation and overlap accumulation

Candidate only; no replacement image or cohort result is claimed. Retain the
active image and its measured successes, zero outputs and failures.

The pinned SAVAGE manual requires `--revcomp` for ordinary Illumina
forward/reverse mates; its default assumes forward/forward mates from PEAR.
The canonical generator reverse-complements R2 (with random strand swapping).
MiCall trimming preserves the paired orientation. The existing SAVAGE
launcher omitted the required option. This recipe corrects only the tool
launcher, not the common MiCall source or any assembly threshold.

The independent `-g` patch streams overlaps instead of collecting all
solutions in memory. SAVAGE's existing converter externally sorts and
deduplicates the records. The exact native binary produced identical unique
records and byte-identical converter output in dense and heterogeneous
artificial development fixtures. On 768 and 1536 reads, measured native
peak RSS fell by 50.1% and 68.4%, respectively.

An independent 600-pair, 1200-base artificial development fixture exercised
all three native SAVAGE stages and kallisto filtering. The original launcher
produced one exact 1176-base contig; corrected orientation produced one
exact 1183-base contig. Streaming with corrected orientation produced
byte-identical final FASTA to the corrected nonstreaming run
(SHA256 9f666dd9d27c11d42a860320ca97cdd21c264c20804e8a11a120c443fffb9c34).
These fixtures are not biological cohort inputs or qualification evidence.

## Reproduce and admit

Verify the exact parent tag, image ID and digest in `recipe.json`. Extract
its original `/opt/savage/savage.py` through the existing guarded operator
procedure and verify the parent source hash in the Containerfile. Apply
`stream-overlaps.patch` to that source, verify the patched source hash in
`recipe.json`, and place it as `savage.py` beside the Containerfile.
The original launcher hash and installed replacement hash are also checked
during the build. The orientation patch records the signed source change;
the launcher file is supplied directly.

Use the existing guard and source-pinned staging registry for the build,
not a concurrent unguarded Podman command. Bind the exact completed build
receipt, log, new image ID/digest, both source patches and parent evidence.
Run the previously failed R006 physical arm as a separate diagnostic first.
Do not publish the candidate as active or reset prior measurements until a
reviewed immutable version transition has valid physical and synthetic pilot
evidence. Preserve all original measurements and exact source identities.
