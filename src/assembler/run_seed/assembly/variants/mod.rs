#[cfg(feature = "phase-variant-append-experiment")]
mod measure;
#[cfg(all(test, feature = "phase-variant-append-experiment"))]
mod tests;
#[cfg(feature = "phase-variant-append-experiment")]
use super::rolling_canonical_kmers;
#[cfg(feature = "phase-variant-append-experiment")]
use measure::{canonical, similar, Variant, CAP, MIN_LENGTH};
#[cfg(feature = "phase-variant-append-experiment")]
use std::collections::{HashMap, HashSet};

/// Collect mutually divergent read-backed phase alternates into `out`.
pub(super) fn collect(_c: &[(Vec<u8>, usize)], _e: &[Vec<u8>], _out: &mut Vec<Vec<u8>>) {
    #[cfg(feature = "phase-variant-append-experiment")]
    _out.extend(select(_c, _e).into_iter().map(|(seq, _)| seq));
}

/// Pick variants by support. Being a near-copy of one emitted haplotype is the
/// evidence here, so only variants are compared with each other; exact copies
/// of emitted contigs are dropped.
#[cfg(feature = "phase-variant-append-experiment")]
fn select(candidates: &[Variant], emitted: &[Vec<u8>]) -> Vec<Variant> {
    let mut best: HashMap<Vec<u8>, Variant> = HashMap::new();
    for (seq, support) in candidates {
        if seq.len() < MIN_LENGTH {
            continue;
        }
        let entry = best
            .entry(canonical(seq))
            .or_insert_with(|| (seq.clone(), *support));
        entry.1 = entry.1.max(*support);
    }
    let emitted: HashSet<Vec<u8>> = emitted.iter().map(|s| canonical(s)).collect();
    let mut ordered: Vec<Variant> = best
        .into_values()
        .filter(|(seq, _)| !emitted.contains(&canonical(seq)))
        .collect();
    ordered.sort_by(|a, b| {
        b.1.cmp(&a.1)
            .then_with(|| canonical(&a.0).cmp(&canonical(&b.0)))
    });
    let mut accepted: Vec<Variant> = Vec::new();
    let mut sets: Vec<HashSet<u64>> = Vec::new();
    for (seq, support) in ordered {
        if accepted.len() == CAP {
            break;
        }
        let set: HashSet<u64> = rolling_canonical_kmers(&seq).collect();
        if sets.iter().any(|other| similar(&set, other)) {
            continue;
        }
        sets.push(set);
        accepted.push((seq, support));
    }
    accepted
}
