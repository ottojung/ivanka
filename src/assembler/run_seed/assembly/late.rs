use super::rolling_canonical_kmers;
use std::collections::{HashMap, HashSet};

const LATE_CAP: usize = 2;
const MIN_LENGTH: usize = 500;
type Variant = (Vec<u8>, usize);

/// Filter the raw later-fork alternates in `out` and keep at most two,
/// additively: they never displace the ordinary phase family. Each accepted
/// variant is mutually divergent (<0.95 canonical 31-mer Jaccard) from every
/// emitted contig, every ordinary phase variant and every earlier late one.
pub(super) fn collect_late(emitted: &[Vec<u8>], ordinary: &[Vec<u8>], out: &mut Vec<Variant>) {
    if !cfg!(feature = "late-fork-append-experiment") {
        return;
    }
    let mut best: HashMap<Vec<u8>, Variant> = HashMap::new();
    for (seq, support) in std::mem::take(out) {
        if seq.len() < MIN_LENGTH {
            continue;
        }
        let entry = best.entry(canonical(&seq)).or_insert((seq, support));
        entry.1 = entry.1.max(support);
    }
    let mut blocked: Vec<HashSet<u64>> =
        emitted.iter().chain(ordinary).map(|s| rolling(s)).collect();
    let mut ordered: Vec<Variant> = best.into_values().collect();
    ordered.sort_by_key(|(seq, support)| (std::cmp::Reverse(*support), canonical(seq)));
    for (seq, support) in ordered {
        if out.len() == LATE_CAP {
            break;
        }
        let set = rolling(&seq);
        if blocked.iter().any(|other| similar(&set, other)) {
            continue;
        }
        blocked.push(set);
        out.push((seq, support));
    }
}

fn rolling(seq: &[u8]) -> HashSet<u64> {
    rolling_canonical_kmers(seq).collect()
}

fn similar(a: &HashSet<u64>, b: &HashSet<u64>) -> bool {
    let shared = a.intersection(b).count();
    shared * 100 >= (a.len() + b.len() - shared) * 95
}

fn canonical(seq: &[u8]) -> Vec<u8> {
    let reversed = super::super::rc(seq);
    if seq <= reversed.as_slice() {
        seq.to_vec()
    } else {
        reversed
    }
}
