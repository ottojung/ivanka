use super::{Index, Reads, K};
use std::collections::{HashMap, HashSet};

pub(super) fn disjoint(a: &[u8], b: &[u8]) -> bool {
    let words: HashSet<_> = a.windows(K).collect();
    let other = crate::assembler::run::rc(b);
    let shared = |s: &[u8]| s.windows(K).filter(|w| words.contains(w)).count();
    (shared(b) + shared(&other)) * 20 <= b.len() - K + 1
}

fn distinct_counts(reads: &Reads, classify: impl Fn(&[Vec<u8>]) -> u8) -> [usize; 4] {
    let mut distinct = HashMap::new();
    for pair in reads.seqs.as_chunks::<4>().0.iter().take(80_000) {
        let x = pair[0].as_slice().min(pair[1].as_slice());
        let y = pair[2].as_slice().min(pair[3].as_slice());
        let mask = classify(pair);
        *distinct.entry((x.min(y), x.max(y))).or_insert(0u8) |= mask;
    }
    let mut counts = [0; 4];
    for m in distinct.into_values() {
        counts[m as usize] += 1;
    }
    counts
}

pub(super) fn single_counts(a: &Index<'_>, b: &Index<'_>, reads: &Reads) -> [usize; 4] {
    distinct_counts(reads, |pair| {
        let one = |i: usize| {
            u8::from(a.single(&pair[i], &pair[i + 1]))
                | (u8::from(b.single(&pair[i], &pair[i + 1])) << 1)
        };
        one(0) | one(2)
    })
}

pub(super) fn membership_counts(a: &Index<'_>, b: &Index<'_>, reads: &Reads) -> [usize; 4] {
    distinct_counts(reads, |pair| {
        u8::from(a.member_pair(pair)) | (u8::from(b.member_pair(pair)) << 1)
    })
}
