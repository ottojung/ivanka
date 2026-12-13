use super::{ranked_candidates, HashMap};
/// Prioritize read evidence and k-mer novelty with a protected seed prefix.
/// Redundant local SNV alternatives are withheld from the ordinary contigs
/// and may be reported separately as explicitly unphased observations.
/// A union shadow that explains original read pairs no retained contig
/// explains is kept: sequence containment alone cannot distinguish a mosaic
/// fusion from a genuine composite haplotype.
pub(crate) fn select_supported_contigs_with_kmers(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    n: usize,
    protected: usize,
    sampled: &HashMap<u64, u32>,
    read_seqs: Option<&[Vec<u8>]>,
) -> super::ContigSelection {
    let candidates = ranked_candidates(seqs, counts, n, protected);
    // Use read support to prioritize assemblies and k-mer novelty to avoid
    // passing hundreds of near-identical contigs into MiCall's stitcher.
    let (mut retained, mut retained_support) = (Vec::new(), Vec::new());
    let mut variants = Vec::new();
    let (mut duplicates, mut no_extension_support) = (0usize, 0usize);
    for (index, (seq, support)) in candidates {
        if retained.len() >= n {
            break;
        }
        let is_seed = index < protected;
        if !is_seed && support == 0 {
            no_extension_support += 1;
            continue;
        }
        let (valid, shared, short_shadow, snv, unauditable, union_shadow) =
            super::evaluation::evaluate(&seq, support, &retained, &retained_support, sampled);
        #[cfg(feature = "guard-u-experiment")]
        let (shared, short_shadow, consult) = {
            let _ = (shared, short_shadow);
            super::pair_shadow::guard_shared(&seq, &retained, valid, union_shadow)
        };
        #[cfg(not(feature = "guard-u-experiment"))]
        let consult = union_shadow;
        let redundant =
            !is_seed && valid > 0 && !unauditable && (shared * 20 >= valid * 19 || short_shadow);
        let unexplained =
            super::pair_shadow::unexplained(redundant, consult, &seq, &retained, read_seqs);
        #[cfg(feature = "u-shadow-experiment")]
        if redundant && consult {
            eprintln!("IVANKA_SHADOW len={} unexplained={unexplained}", seq.len());
        }
        if redundant && unexplained == 0 {
            super::report::duplicate(snv, seq, support, &mut variants, &mut duplicates);
            continue;
        }
        retained.push(seq);
        retained_support.push(support);
    }
    #[cfg(feature = "pair-explained-consolidation-experiment")]
    super::consolidate::read_explained(&mut retained, &mut retained_support, protected, read_seqs);
    super::report::finish(retained, variants, duplicates, no_extension_support)
}
