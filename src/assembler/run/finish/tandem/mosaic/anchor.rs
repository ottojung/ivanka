use super::index::Positions;
use super::K;

/// One exact 31-mer match: offset `i` in the contig, offset `j` in the
/// reference orientation.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(super) struct Anchor {
    pub(super) i: usize,
    pub(super) j: usize,
}

/// At most this many anchors are kept per contig pair; a dense repeat could
/// otherwise spend unbounded work on matches that no chain can use.
pub(super) const CAP: usize = 2_000_000;

pub(super) fn collect(contig: &[u8], positions: &Positions, out: &mut Vec<Anchor>) -> Option<()> {
    for (i, window) in contig.windows(K).enumerate() {
        let Ok(key) = <[u8; K]>::try_from(window) else {
            continue;
        };
        let Some(list) = positions.get(&key) else {
            continue;
        };
        for &j in list {
            out.push(Anchor { i, j });
            if out.len() >= CAP {
                return None;
            }
        }
    }
    Some(())
}
