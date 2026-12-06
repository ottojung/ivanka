use super::{canonical_kmer, write_snv_audit};
use std::collections::HashMap;
use std::io;

// Preserve the optional evidence-only audit independently of FASTA output.
pub(super) fn write(
    path: Option<&str>,
    audit: &[(Vec<u8>, usize)],
    contigs: &[Vec<u8>],
    counts: &HashMap<u64, u32>,
) -> io::Result<()> {
    if let Some(path) = path {
        let count = write_snv_audit(path, audit, contigs, counts, canonical_kmer)?;
        eprintln!(
            "Ivanka separately observed {} unphased SNV alternatives",
            count
        );
    }
    Ok(())
}

use super::{select_supported_contigs, select_supported_contigs_with_kmers, Reads};
pub(super) type Selection = (Vec<Vec<u8>>, Vec<(Vec<u8>, usize)>);
pub(super) fn select(
    contigs: Vec<Vec<u8>>,
    supporting_counts: Vec<usize>,
    max: usize,
    protected_seed_count: usize,
    audit_path: Option<&str>,
    reads: &Reads,
) -> Selection {
    if audit_path.is_some() {
        select_supported_contigs_with_kmers(
            contigs,
            supporting_counts,
            max,
            protected_seed_count,
            &reads.seed_counts,
        )
    } else {
        (
            select_supported_contigs(contigs, supporting_counts, max, protected_seed_count),
            Vec::new(),
        )
    }
}
