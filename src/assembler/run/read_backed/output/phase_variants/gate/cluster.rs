//! Count haplotypes as clusters under the identity relation that governs
//! suppression, so a fragment of one haplotype cannot prove a second.
//!
//! Two entries belong to the same haplotype when the shorter shares at least
//! half of its k-mers with the longer, which is exactly the near-copy test the
//! append applies to a novel path. Pairwise distinctness is not a haplotype
//! count: a chain of mutually similar fragments would pass it at its ends.

use super::{full_length, shares};
use std::collections::HashSet;

/// True when at least two full-length haplotype clusters are present.
pub(crate) fn several(contigs: &[(String, Vec<u8>)], variants: &[Vec<u8>]) -> bool {
    let full = full_length(contigs, variants);
    let mut labels: Vec<usize> = (0..full.len()).collect();
    for i in 0..full.len() {
        for j in i + 1..full.len() {
            if same(full[i], full[j]) {
                merge(&mut labels, i, j);
            }
        }
    }
    let roots: HashSet<usize> = (0..full.len()).map(|i| root(&mut labels, i)).collect();
    roots.len() >= 2
}

/// True when the shorter sequence shares at least half of its k-mers with the
/// longer one.
fn same(a: &[u8], b: &[u8]) -> bool {
    if a.len() <= b.len() {
        shares(a, b)
    } else {
        shares(b, a)
    }
}

/// Representative of `i`'s cluster, halving the path on the way up.
fn root(labels: &mut [usize], mut i: usize) -> usize {
    while labels[i] != i {
        labels[i] = labels[labels[i]];
        i = labels[i];
    }
    i
}

fn merge(labels: &mut [usize], a: usize, b: usize) {
    let (ra, rb) = (root(labels, a), root(labels, b));
    if ra != rb {
        labels[ra] = rb;
    }
}

#[cfg(test)]
mod tests;
