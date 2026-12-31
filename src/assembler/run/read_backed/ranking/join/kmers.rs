use super::{rc, K};
use std::collections::{HashMap, HashSet};

/// Each 31-mer's position in one strand, or `None` when it occurs twice.
type Index = HashMap<Vec<u8>, Option<usize>>;

/// Unique 31-mer positions of one candidate in both orientations.
pub(super) struct Kmers {
    pub(super) strands: [(Vec<u8>, Index); 2],
}

impl Kmers {
    pub(super) fn new(seq: &[u8]) -> Self {
        let index = |s: &[u8]| {
            let mut map: Index = HashMap::new();
            for (i, w) in s.windows(K).enumerate() {
                map.entry(w.to_vec())
                    .and_modify(|v| *v = None)
                    .or_insert(Some(i));
            }
            map
        };
        let back = rc(seq);
        let strands = [(seq.to_vec(), index(seq)), (back.clone(), index(&back))];
        Self { strands }
    }
}

/// A tail that mostly repeats the primary (a circle or tandem copy read
/// around again) is not new sequence: half or more of its 31-mers.
pub(super) fn repeats(seq: &[u8], tail: &[u8]) -> bool {
    let known: HashSet<&[u8]> = seq.windows(K).collect();
    let words = tail.windows(K).count();
    words > 0 && tail.windows(K).filter(|w| known.contains(w)).count() * 2 >= words
}
