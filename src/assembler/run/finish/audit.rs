use super::{canonical_kmer, write_snv_audit};
use std::{collections::HashMap, io};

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

use super::{select_supported_contigs_with_kmers, Reads};

/// Pre-selection phase split with aligned support counts (see finish.rs).
pub(super) fn phase_split(
    contigs: &mut Vec<Vec<u8>>,
    counts: &mut Vec<usize>,
    reads: &Reads,
    protected: usize,
) -> Vec<usize> {
    super::native_fragments::phase_split_counted(contigs, counts, reads, protected)
}
pub(super) type Selection = (Vec<Vec<u8>>, Vec<(Vec<u8>, usize)>);
pub(super) fn select(
    contigs: Vec<Vec<u8>>,
    supporting_counts: Vec<usize>,
    max: usize,
    protected_seed_count: usize,
    reads: &Reads,
    parents: Vec<usize>,
) -> (Selection, Vec<usize>) {
    // Always pass the read-sampled map: with an empty map a suppressed
    // Hamming-1 neighbour has no audit channel and a true haplotype would be
    // lost. The ordinary FASTA stays separate from that unphased evidence.
    let originals = contigs.clone();
    let selection = select_supported_contigs_with_kmers(
        contigs,
        supporting_counts,
        max,
        protected_seed_count,
        &reads.seed_counts,
        Some(&reads.seqs),
    );
    let lineage = super::lineage::remap(&originals, &selection.0, &parents);
    (selection, lineage)
}
