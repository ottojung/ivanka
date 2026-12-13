use std::collections::HashSet;

#[cfg(feature = "residual-fragment-tails")]
use super::tails;

/// Emit intact read-derived residual fragments that no selected contig covers.
///
/// Fragments are ranked by distinct observed-pair support with the same
/// minimum support and library-share filters as slot retention. A fragment
/// sharing any 31-mer with an already represented sequence is skipped, so a
/// short fragment never duplicates or extends a selected contig implicitly.
/// This adds independent sequences only; it never merges them.
///
/// With `residual-fragment-tails`, a second pass may add maximal runs of
/// unrepresented k-mers from partially represented fragments. The whole-
/// fragment pass keeps its exact output as a prefix, so a capped run never
/// trades a complete fragment for a tail. Nothing is merged or linked.
pub(crate) fn residual(
    output: &mut Vec<(String, Vec<u8>)>,
    reads: &super::super::Reads,
    max: usize,
) -> usize {
    let mut represented = output
        .iter()
        .flat_map(|(_, seq)| super::super::rolling_canonical_kmers(seq))
        .collect::<HashSet<_>>();
    let ranked = super::super::support::ranked(reads);
    let mut added = 0;
    for (seq, observed) in ranked.iter() {
        if output.len() >= max {
            break;
        }
        if super::super::represent::uncovered(&represented, seq) {
            emit(output, &mut represented, seq, *observed);
            added += 1;
        }
    }
    #[cfg(feature = "residual-fragment-tails")]
    for (seq, observed) in ranked.iter() {
        if output.len() >= max {
            break;
        }
        added += tails::emit(output, &mut represented, seq, *observed, max);
    }
    (added > 0).then(|| eprintln!("IVANKA_RESIDUAL_FRAGMENT_EMITTED {added}"));
    added
}

fn emit(
    output: &mut Vec<(String, Vec<u8>)>,
    represented: &mut HashSet<u64>,
    seq: &[u8],
    observed: usize,
) {
    super::super::represent::cover(represented, seq);
    output.push((
        format!(
            ">ivanka_residual_fragment_{} len={} observed_pairs={observed}",
            output.len(),
            seq.len()
        ),
        seq.to_vec(),
    ));
}
