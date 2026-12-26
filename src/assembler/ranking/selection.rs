use super::{ranked_candidates, FastMap};
/// Prioritize read evidence and k-mer novelty with a protected seed prefix.
/// Redundant local SNV alternatives are withheld from the ordinary contigs
/// and may be reported separately as explicitly unphased observations.
pub(crate) fn select_supported_contigs_with_kmers(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
    sampled: &FastMap<u64, u32>,
) -> super::ContigSelection {
    let candidates = ranked_candidates(seqs, counts, n, protected);
    // Use read support to prioritize assemblies and k-mer novelty to avoid
    // passing hundreds of near-identical contigs into MiCall's stitcher.
    let mut retained = Vec::new();
    let mut retained_support = Vec::new();
    let mut seeds = Vec::new();
    let mut variants = Vec::new();
    let mut duplicates = 0usize;
    let mut no_extension_support = 0usize;
    for (index, (seq, support)) in candidates {
        if retained.len() >= n {
            break;
        }
        let is_seed = index < protected;
        if !is_seed && support == 0 {
            no_extension_support += 1;
            continue;
        }
        let (valid, shared, short_shadow, snv, unauditable, _union_shadow) =
            super::evaluation::evaluate(&seq, support, &retained, &retained_support, sampled);
        let redundant =
            !is_seed && valid > 0 && !unauditable && (shared * 20 >= valid * 19 || short_shadow);
        if redundant {
            // The same path with an end the retained copy lacks replaces it.
            if let Some(j) = super::superset::replaced(&seq, &retained, &seeds) {
                eprintln!(
                    "IVANKA_SELECTION_EXTENDED {} {}",
                    retained[j].len(),
                    seq.len()
                );
                (retained[j], retained_support[j]) = (seq, support);
                duplicates += 1;
                continue;
            }
            super::report::duplicate(snv, seq, support, &mut variants, &mut duplicates);
            continue;
        }
        retained.push(seq);
        retained_support.push(support);
        seeds.push(is_seed);
    }
    super::report::finish(retained, variants, duplicates, no_extension_support)
}
