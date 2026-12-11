use super::{CONTAINMENT_PERCENT, LENGTH_PERCENT, MINIMUM_CONTIG};
use std::collections::HashSet;

pub(super) fn exclusive(masks: &[u16], component: usize) -> usize {
    let bit = 1u16 << component;
    masks.iter().filter(|&&mask| mask == bit).count()
}

pub(super) fn shared_count(masks: &[u16], selected: u16, component: usize) -> usize {
    let bit = 1u16 << component;
    masks
        .iter()
        .filter(|&&mask| mask & selected == 0 && mask & bit != 0)
        .count()
}

pub(super) fn near_identical(a: &[u8], b: &[u8]) -> bool {
    let (short, long) = if a.len() <= b.len() { (a, b) } else { (b, a) };
    if short.len() < MINIMUM_CONTIG || short.len() * 100 < long.len() * LENGTH_PERCENT {
        return false;
    }
    let first = super::super::super::super::rolling_canonical_kmers(a).collect::<HashSet<_>>();
    let second = super::super::super::super::rolling_canonical_kmers(b).collect::<HashSet<_>>();
    if first.is_empty() || second.is_empty() {
        return false;
    }
    let shared = first.intersection(&second).count();
    shared * 100 >= first.len() * CONTAINMENT_PERCENT
        && shared * 100 >= second.len() * CONTAINMENT_PERCENT
}
