use super::keep::{alternative, contained};
use super::{decode, extend_forked, HashSet, Reads};

pub(super) fn assemble_primary(
    candidates: Vec<(u64, u32)>,
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    primary_limit: usize,
    phase_variants: &mut Vec<Vec<u8>>,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) -> HashSet<u64> {
    let mut attempted = 0usize;
    let mut attempted_seeds = HashSet::new();
    let mut alternates = Vec::<(Vec<u8>, usize)>::new();
    for (seed, count) in candidates {
        if attempted >= primary_limit || count < 15 {
            break;
        }
        let seedseq = decode(seed);
        // A k-mer can occur in both a dominant strain and a distinct supported
        // haplotype. Keep independent seed starts rather than treating a
        // previously traversed 31-mer as proof of redundant full contigs.
        // The bounded attempt budget and final read-support/novelty ranking
        // still cap work and reported output.
        attempted += 1;
        attempted_seeds.insert(seed);
        let grown = extend_forked(seedseq, &reads, 4, 1);
        alternates.extend(grown.alternate);
        late_phase_variants.extend(grown.late_alternates);
        let (seq, support) = (grown.seq, grown.support);
        if !seq.is_empty() {
            eprintln!(
                "candidate {} coverage {} produced {} nt",
                attempted,
                count,
                seq.len()
            );
            // Do not merge contigs, merely suppress exact contained duplicates.
            if !contained(contigs, &seq) {
                contigs.push(seq);
                supporting_counts.push(support);
            }
        }
        if attempted.is_multiple_of(20) {
            eprintln!("tried {} seeds, accepted {}", attempted, contigs.len());
        }
    }
    // One phase-preserving alternative represents a minority haplotype;
    // more would crowd the bounded downstream ranking panel.
    super::variants::collect(&alternates, contigs, phase_variants);
    super::late::collect_late(contigs, phase_variants, late_phase_variants);
    let primary = contigs.iter().max_by_key(|c| c.len());
    if let Some((seq, support)) = primary.and_then(|p| alternative(&alternates, p)) {
        contigs.push(seq);
        supporting_counts.push(support);
    }
    // A second bounded, high-evidence search complements balanced-depth
    // exploration. We deliberately revisit seeds represented in an earlier
    // contig: a different internal anchor can extend through a difficult
    // junction, while final support/novelty selection still de-duplicates.
    attempted_seeds
}
