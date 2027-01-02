use super::{ranked_candidates, FastMap, ReadHits};
/// Prioritize read evidence and k-mer novelty with a protected seed prefix.
/// Redundant local SNV alternatives are withheld from the ordinary contigs
/// and may be reported separately as explicitly unphased observations.
pub(crate) fn select_with_read_depth(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
    sampled: &FastMap<u64, u32>,
    reads: &dyn ReadHits,
) -> super::ContigSelection {
    let candidates = ranked_candidates(seqs, counts, n, protected);
    // Use read support to prioritize assemblies and k-mer novelty to avoid
    // passing hundreds of near-identical contigs into MiCall's stitcher.
    let mut kept = super::superset::Kept::default();
    let mut variants = Vec::new();
    let mut duplicates = 0usize;
    let mut no_extension_support = 0usize;
    for (index, (seq, support)) in candidates {
        if kept.seqs.len() >= n {
            break;
        }
        let is_seed = index < protected;
        if !is_seed && support == 0 {
            no_extension_support += 1;
            continue;
        }
        let (valid, shared, short_shadow, snv, unauditable, _union_shadow) =
            super::evaluation::evaluate(&seq, support, &kept.seqs, &kept.support, sampled);
        let redundant =
            !is_seed && valid > 0 && !unauditable && (shared * 20 >= valid * 19 || short_shadow);
        if redundant {
            // The same path with a read-supported end the kept copies lack
            // replaces them; each replaced copy counts as a duplicate.
            let replaced = kept.absorb(&seq, support, reads);
            if replaced > 0 {
                duplicates += replaced;
                continue;
            }
            super::report::duplicate(snv, seq, support, &mut variants, &mut duplicates);
            continue;
        }
        kept.push(seq, support, is_seed);
    }
    super::report::finish(kept.seqs, variants, duplicates, no_extension_support)
}
