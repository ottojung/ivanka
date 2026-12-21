//! Add haplotype-distinct pair witnesses after ordinary selection.
//! The exclusive multi-truth metric credits each distinct contig to at most
//! one truth, so an appended witness adds an option without displacing any
//! path the ordinary flow chose. Pair counts are evidence, not proof.
use super::augment_search::best;
use super::Entry;

/// Append at most the two members of the best accepted pair.
pub(in super::super) fn apply(
    output: &[Entry],
    contigs: &[Vec<u8>],
    eligible: &[bool],
    masks: &[u16],
    primary: usize,
    extras: &mut Vec<Vec<u8>>,
) {
    let lengths: Vec<_> = (0..contigs.len())
        .map(|i| {
            if i == primary {
                output[0].1.len()
            } else {
                contigs[i].len()
            }
        })
        .collect();
    let Some((a, b)) = best(masks, eligible, &lengths, primary) else {
        return;
    };
    for i in [a, b] {
        if i == primary || extras.contains(&contigs[i]) {
            continue;
        }
        extras.push(contigs[i].clone());
    }
    eprintln!("IVANKA_AUGMENT_PAIR primary={primary} components={a},{b}");
}
