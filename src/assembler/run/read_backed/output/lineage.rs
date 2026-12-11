use super::Entry;

/// Keep the exact complementary pieces of the same armed split as the
/// chosen contig.
///
/// The finish-stage phase split emits exact substrings of one parent; the
/// read-backed dominant-path selection can keep one piece and drop the
/// other, losing a whole generating truth. This pass appends the remaining
/// pieces of the chosen piece's lineage, skipping sequences already
/// selected and never exceeding `max`. No new sequence is created.
pub(in super::super) fn retain(
    entries: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    lineage: &[usize],
    chosen: usize,
    max: usize,
) {
    let Some(&parent) = lineage.get(chosen) else {
        return;
    };
    for (index, &piece_parent) in lineage.iter().enumerate() {
        if index == chosen || piece_parent != parent || entries.len() >= max {
            continue;
        }
        let Some(seq) = contigs.get(index) else {
            continue;
        };
        if entries.iter().any(|(_, kept)| kept == seq) {
            continue;
        }
        eprintln!("IVANKA_PHASE_SIBLING {} {}", seq.len(), index);
        let header = format!(">ivanka_{} len={}", index + 1, seq.len());
        entries.push((header, seq.clone()));
    }
}
