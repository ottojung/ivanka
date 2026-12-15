use super::change::change_point;
use super::pairs::Pair;
use std::cmp::Reverse;
use std::collections::HashMap;

const MAX_CANDIDATES: usize = 4;
const CLUSTER_GAP: usize = 100;
const MIN_SEPARATION: usize = 250;

/// Clustered change-point candidates: at most four per sequence, reused
/// for every junction test on that sequence (no per-junction read rescan).
pub(super) fn candidates(seq: &[u8], pairs: &[Pair<'_>]) -> Vec<usize> {
    let mut votes: HashMap<usize, usize> = HashMap::new();
    for pair in pairs {
        for (read, off) in [(pair.0, pair.1), (pair.2, pair.3)] {
            if let Some(p) = change_point(seq, read, off) {
                *votes.entry(p).or_default() += 1;
            }
        }
    }
    let mut positions: Vec<(usize, usize)> = votes.into_iter().collect();
    positions.sort_unstable();
    let mut reps: Vec<(usize, usize)> = Vec::new();
    let mut cluster: Vec<(usize, usize)> = Vec::new();
    let mut flush = |cluster: &mut Vec<(usize, usize)>| {
        if !cluster.is_empty() {
            let rep = cluster
                .iter()
                .max_by_key(|&&(p, c)| (c, Reverse(p)))
                .map_or(0, |&(p, _)| p);
            reps.push((rep, cluster.iter().map(|&(_, c)| c).sum()));
            cluster.clear();
        }
    };
    for (pos, count) in positions {
        if cluster.last().is_some_and(|&(p, _)| pos - p > CLUSTER_GAP) {
            flush(&mut cluster);
        }
        cluster.push((pos, count));
    }
    flush(&mut cluster);
    reps.sort_by_key(|&(p, v)| (Reverse(v), p));
    let mut picked: Vec<usize> = Vec::new();
    for (pos, votes) in reps {
        if votes >= 3 && picked.iter().all(|&p| pos.abs_diff(p) >= MIN_SEPARATION) {
            picked.push(pos);
        }
        if picked.len() == MAX_CANDIDATES {
            break;
        }
    }
    picked.sort_unstable();
    picked
}
