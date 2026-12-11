use std::collections::HashSet;

/// Emit intact read-derived residual fragments that no selected contig covers.
///
/// Fragments are ranked by distinct observed-pair support with the same
/// minimum support and library-share filters as slot retention. A fragment
/// sharing any 31-mer with an already represented sequence is skipped, so a
/// short fragment never duplicates or extends a selected contig implicitly.
/// This adds independent sequences only; it never merges them.
pub(crate) fn residual(
    output: &mut Vec<(String, Vec<u8>)>,
    reads: &super::super::Reads,
    max: usize,
) -> usize {
    if output.len() >= max {
        return 0;
    }
    let mut represented = HashSet::new();
    for (_, seq) in output.iter() {
        super::super::represent::cover(&mut represented, seq);
    }
    let mut added = 0;
    for (seq, observed) in super::super::support::ranked(reads) {
        if output.len() >= max {
            break;
        }
        if !super::super::represent::uncovered(&represented, &seq) {
            continue;
        }
        super::super::represent::cover(&mut represented, &seq);
        output.push((
            format!(
                ">ivanka_residual_fragment_{} len={} observed_pairs={}",
                added,
                seq.len(),
                observed
            ),
            seq,
        ));
        added += 1;
    }
    if added > 0 {
        eprintln!("IVANKA_RESIDUAL_FRAGMENT_EMITTED {added}");
    }
    added
}
