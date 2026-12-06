#[cfg(test)]
use super::support::Fit;
use super::{candidates::Candidate, CostRow};

pub(super) fn choose(
    seqs: &[Vec<u8>],
    candidates: &[Candidate],
    rows: &[CostRow],
) -> Option<(usize, usize)> {
    let total = rows.len();
    let base = rows.iter().filter(|&&(_, b)| b).count();
    if base == 0 {
        return None;
    }
    let mut best = None;
    for (a, b, f) in candidates {
        let (a, b) = (*a, *b);
        let (mut cost, mut exact_lost, mut approx_lost) = (0usize, 0usize, 0usize);
        for (c, baseline) in rows {
            let v = c[a].min(c[b]);
            cost += v as usize;
            if *baseline {
                exact_lost += usize::from(v != 0);
                approx_lost += usize::from(v == 5);
            }
        }
        // Exact union and exclusive support were checked before this stage.
        // Allow bounded substitution evidence to retain baseline witnesses.
        if exact_lost * 100 > base * 10 || approx_lost * 100 > total * 5 {
            continue;
        }
        let key = (
            cost,
            std::cmp::Reverse(f.union),
            std::cmp::Reverse(f.smaller),
            seqs[a].len() + seqs[b].len(),
            a,
            b,
        );
        if best.is_none_or(|old| key < old) {
            best = Some(key);
        }
    }
    best.map(|(_, _, _, _, a, b)| (a, b))
}

#[cfg(test)]
mod tests;
