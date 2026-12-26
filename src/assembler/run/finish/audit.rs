use super::FastMap;
use super::{canonical_kmer, write_snv_audit};
use std::io;

// Preserve the optional evidence-only audit independently of FASTA output.
pub(super) fn write(
    path: Option<&str>,
    audit: &[(Vec<u8>, usize)],
    contigs: &[Vec<u8>],
    counts: &FastMap<u64, u32>,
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

use super::{encode, select_with_read_depth, Reads};

/// Pre-selection phase split with aligned support counts (see finish.rs).
pub(super) fn phase_split(
    contigs: &mut Vec<Vec<u8>>,
    counts: &mut Vec<usize>,
    reads: &Reads,
    protected: usize,
) {
    super::native_fragments::phase_split_counted(contigs, counts, reads, protected);
}
pub(super) type Selection = (Vec<Vec<u8>>, Vec<(Vec<u8>, usize)>);
pub(super) fn select(
    contigs: Vec<Vec<u8>>,
    supporting_counts: Vec<usize>,
    max: usize,
    protected_seed_count: usize,
    reads: &Reads,
) -> Selection {
    // Always pass the read-sampled map: with an empty map a suppressed
    // Hamming-1 neighbour has no audit channel and a true haplotype would be
    // lost. The ordinary FASTA stays separate from that unphased evidence.
    // That map is released after extension unless the audit is on, so the
    // read depth a swap needs comes from the read index instead: indexed
    // occurrences of one 31-mer window (every twelfth read window is
    // indexed), zero across a junction no read spans.
    let depth = |word: &[u8]| {
        encode(word)
            .and_then(|key| reads.index.get(&key))
            .map_or(0, |hits| hits.len() as u32)
    };
    select_with_read_depth(
        contigs,
        supporting_counts,
        max,
        protected_seed_count,
        &reads.seed_counts.counts,
        &depth,
    )
}
