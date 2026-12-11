# Standalone raw alignment diagnostic

The hybrid primary alignment and its qualification policy are unchanged:
only synthetic samples with two generating truths at abundance >=15%
replace final MiCall alignment with the existing exclusive raw score.
The separate website diagnostic is now also defined on single-truth and
physical samples.

- Synthetic: 10,000 times the equally weighted normalized local alignment
  to the qualifying truth(s). Deduplicate contigs modulo reverse complement.
  Each contig is assigned exclusively to one of its best-fitting truths.
  Each truth can use only one contig; missing truth contributes zero.
- Physical: no known generating truth. Evaluate all distinct raw contigs
  against the existing fixed reference panel, using the maximum local
  alignment in points. This avoids counting overlapping copies of one
  unknown genome as independent reconstructed genomes. The physical and
  synthetic units are intentionally the same as their existing final
  alignment counterparts.
- Mapping-only remap has no raw assembly. Missing evidence is unavailable,
  not zero; a verified empty raw assembly scores zero.

## Retained CSV sources

The retained native FASTA takes precedence. Multiple retained FASTA copies
must agree as sequence multisets modulo reverse complement, preserving
record multiplicity; file-specific digest checks remain exact. The historical pre-stitch CSV
is a separately labeled proxy. When an exact audited adapter image and
its native contig count are known, the first N CSV rows recover the native
sequences modulo reverse complement: the original MiCall `run_denovo`
concatenates native FASTA before merged-read FASTA, `cat` preserves order,
`fasta_to_csv` iterates FASTA records in order and only changes orientation,
and `collate_samples` prepends the sample column without reordering rows.
The native count is emitted by `denovo` after copying the assembler FASTA.

The exact audit in raw-csv-prefix-audit-20261206.json binds the seven
original image source commits, ten PX adapter commits and the three
archived PX image identities. The signature hashes the full bytes of
`cat.py` and `fasta_to_csv.py`; the other entries hash
`json.dumps([ast.dump(node, include_attributes=False), ...])` for the
named functions `run_denovo`, `denovo`, `count_fasta_sequences` and
`collate_samples` in ast.walk order. The contract hash is SHA256 of the
sorted compact JSON signature map. The individual full-file digests are
also recorded in path order: sample.py, cat.py, fasta_to_csv.py, denovo.py,
analyze.py. Every image source matches the frozen contract.

Only the audited image, exact CSV header, single sample, matching count
logs and a CSV with at least N records authorize prefix recovery. The
public proof records full CSV digest, count-log digests, image contract,
original native count and full CSV row count. No assembly or read mapping
is rerun; no existing signed score is rewritten. Count-less historical
CSVs remain explicit proxies, not native FASTA claims. Conflicting
counts, short CSVs, unknown pipelines, invalid source binding and multiple
samples fail closed.
