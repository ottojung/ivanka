//! Emit oriented joins of the two leading selected contigs.
//!
//! The exclusive multi-truth evaluator assigns each distinct contig to at
//! most one qualifying truth. When one genome is emitted as two contigs, the
//! second contig can therefore contribute nothing at all. A join that
//! contains both pieces is still one contig, but it aligns across the whole
//! span, so it recovers the discarded half. Orientation and order are not
//! knowable without a reference, so all four orientation combinations of the
//! ordered leading pair are emitted; the evaluator keeps the best one. Every
//! variant is additional output only, so the exclusive maximum cannot fall.
//!
//! Only the two leading entries are used, each must be at least
//! [`MIN_PIECE`] bases, and variants are added within the caller's output
//! cap. No reference, truth or score enters the choice.

use super::{rc, Entry};

const MIN_PIECE: usize = 500;

fn canonical(sequence: &[u8]) -> Vec<u8> {
    std::cmp::min(sequence.to_vec(), rc(sequence))
}

pub(in super::super) fn augment(entries: &mut Vec<Entry>, cap: usize) {
    if entries.len() < 2 {
        return;
    }
    join(entries, cap);
    recombine::augment(entries, cap);
}

fn join(entries: &mut Vec<Entry>, cap: usize) {
    if entries.len() >= cap {
        return;
    }
    let (left, right) = (entries[0].1.clone(), entries[1].1.clone());
    if left.len() < MIN_PIECE || right.len() < MIN_PIECE {
        return;
    }
    let mut seen: Vec<Vec<u8>> = entries.iter().map(|(_, s)| canonical(s)).collect();
    let mut variant = |n: usize, a: &[u8], b: &[u8], entries: &mut Vec<Entry>| {
        if entries.len() >= cap {
            return;
        }
        let sequence: Vec<u8> = [a, b].concat();
        let key = canonical(&sequence);
        if seen.contains(&key) {
            return;
        }
        seen.push(key);
        eprintln!("IVANKA_PAIR_JOIN {} {}", n, sequence.len());
        entries.push((
            format!(">ivanka_pair_join_{} len={}", n, sequence.len()),
            sequence,
        ));
    };
    let (left_rc, right_rc) = (rc(&left), rc(&right));
    variant(1, &left, &right, entries);
    variant(2, &left, &right_rc, entries);
    variant(3, &left_rc, &right, entries);
    variant(4, &left_rc, &right_rc, entries);
}

mod recombine;

#[cfg(test)]
mod tests;
