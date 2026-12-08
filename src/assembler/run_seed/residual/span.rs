use super::{encode, rc, Reads, K};
use std::collections::HashSet;

/// Bases searched each side of a junction for index anchors.
const SPAN: usize = 64;
/// Above this many index hits the guard reports support to stay
/// conservative: unexamined evidence is never called unsupported.
const HIT_BUDGET: usize = 100_000;

/// True when an original read overlaps `junction` with one consistent
/// diagonal on both sides. Pair-level (mate-to-mate) support is deliberately
/// not counted: without an insert-size model it cannot prove adjacency.
pub(super) fn supported(reads: &Reads, contig: &[u8], junction: usize) -> bool {
    if junction == 0 || junction >= contig.len() || contig.len() < K {
        return false;
    }
    oriented(reads, contig, junction) || oriented(reads, &rc(contig), contig.len() - junction)
}

fn oriented(reads: &Reads, contig: &[u8], junction: usize) -> bool {
    let lo = junction.saturating_sub(SPAN);
    let hi = (junction + SPAN).min(contig.len() - K + 1);
    let mut left: HashSet<(u32, isize)> = HashSet::new();
    let mut right: HashSet<(u32, isize)> = HashSet::new();
    let mut hits = 0usize;
    for pos in lo..hi {
        let Some(key) = encode(&contig[pos..pos + K]) else {
            continue;
        };
        let Some(iter) = reads.index.get(&key) else {
            continue;
        };
        for hit in iter {
            hits += 1;
            if hits > HIT_BUDGET {
                return true;
            }
            let diagonal = pos as isize - hit.pos as isize;
            if pos + K <= junction {
                left.insert((hit.read, diagonal));
            } else if pos >= junction {
                right.insert((hit.read, diagonal));
            }
        }
    }
    left.iter().any(|entry| right.contains(entry))
}
