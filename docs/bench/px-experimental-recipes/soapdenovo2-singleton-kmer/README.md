# SOAPdenovo2 singleton-k-mer experiment (source only)

**Not measured, not approved for activation.** The native executable,
frozen MiCall adapter and bridge remain byte-identical. A wrapper adds the
documented native `-d 1` parameter only to the exact frozen `all` invocation.
The default is `-d 0`; the new graph-construction setting removes singleton
k-mers before contiging. It is reference-blind and does not filter output
contigs by length, use sample identities, or use reference/truth/scoring data.

Observed private diagnostic, 2026-12-01: 26 physical exit-241 failures
all produced nonempty native contigs, unstitched CSV and BLAST CSV, but
empty stitched FASTA and no stitched CSV. All 62 measured successes with
retained native contigs produced nonempty stitched FASTA and CSV. Native
contig counts were 1,590–26,945 in the failures versus 20–1,488 in the
successes. Median native-header coverage <=1 fraction was 97.0% versus
95.7%. These observations localize the failed stage and motivate the
experiment; they do not establish memory exhaustion or a causal threshold.
Reported contig coverage is not a k-mer-frequency count, and `-d 1` does
not guarantee the same reduction as filtering contig headers. Low-depth
and minority-strain losses are possible.

Pinned parent: the current SOAPdenovo2 registry image
`bac9c5c1b45ea8e9f0d9501357bd9bf1ebe2412fefa73598ce96e5ce0fd6d8e6`.
Upstream native source `7560c0b9d59e253cb0c819eca40d60f8636b4a11`,
adapter `39cfa22fad92157680382d1ea124b70b2e8515b3`.
Verify the local OCI ID, original binary and MiCall adapter/bridge SHA-256
before a guarded overlay build; bind the new launcher and image IDs in
the candidate receipt. No live tag lookup is sufficient for admission.

After existing ready P1 and the SAVAGE repair: run a bounded, guarded
physical failure diagnostic and an untouched synthetic pilot with the
same frozen input, scoring, resource policy and reference-blind assembly.
Use ordinary posthoc alignment, coverage, abundant-truth floors,
kernel resources and failures; include low-depth and successful controls
before considering activation. Do not choose a parameter per truth or
case outcome. Never relabel historical receipts or change MiCall. A
measured-version transition, if justified, must preserve all original
observations and pass the existing reviewed archival/publication path.
