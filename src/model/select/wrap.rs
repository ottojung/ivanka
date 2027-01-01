//! A walk that ran around a cycle, or past a terminal repeat, onto its own
//! start carries that start twice. Offer the candidate without its repeated
//! end too, so the score, not a cutoff, decides whether the copy is needed.
//! Only with `IVANKA_MODEL_WRAPTRIM` set (a screen of docs/model-core.md,
//! step 4); the report never changes the output.

#[path = "gapwrap.rs"]
mod gapwrap;
use gapwrap::gapped_wrap;
#[cfg(test)]
pub(super) use gapwrap::gapped_wrap as gapped;

/// Shortest repeated end that counts as a wrap.
const MIN_WRAP: usize = 64;

/// Shortest repeated end, and the largest share of differing letters (one
/// in 50), that count as a wrap with mismatches: the walk may have run onto
/// the start of a close second strain.
const MIN_NEAR: usize = 256;
const NEAR_PER: usize = 50;

/// Longest exact repeat of the start at the end, at most half the contig.
fn wrap(seq: &[u8]) -> Option<usize> {
    (MIN_WRAP..=seq.len() / 2)
        .rev()
        .find(|&n| seq[..n] == seq[seq.len() - n..])
}

/// Longest end that repeats the start with at most one letter in 50 changed.
fn near_wrap(seq: &[u8]) -> Option<usize> {
    (MIN_NEAR..=seq.len() / 2).rev().find(|&n| {
        let tail = &seq[seq.len() - n..];
        let changed = seq[..n].iter().zip(tail).filter(|(a, b)| a != b).count();
        changed * NEAR_PER <= n
    })
}

/// Add, for each candidate that ends on a copy of its start, the candidate
/// without that copy.
pub(crate) fn unwrap(all: &mut Vec<Vec<u8>>) {
    if std::env::var_os("IVANKA_MODEL_WRAPTRIM").is_none() {
        return;
    }
    let mode = std::env::var("IVANKA_MODEL_WRAPTRIM").unwrap_or_default();
    add_unwrapped(all, mode == "near" || mode == "gap", mode == "gap");
}

fn add_unwrapped(all: &mut Vec<Vec<u8>>, near: bool, gap: bool) {
    for i in 0..all.len() {
        let found = wrap(&all[i])
            .or_else(|| near.then(|| near_wrap(&all[i])).flatten())
            .or_else(|| {
                gap.then(|| gapped_wrap(&all[i], MIN_NEAR, NEAR_PER))
                    .flatten()
            });
        if let Some(n) = found {
            let trimmed = all[i][..all[i].len() - n].to_vec();
            if !all.contains(&trimmed) {
                all.push(trimmed);
            }
        }
    }
}

#[cfg(test)]
#[path = "wrap_tests.rs"]
mod tests;
