#[cfg(test)]
use super::support::Fit;
use super::{candidates::Candidate, CostRow};

fn cost(rows: &[CostRow], a: usize, b: usize) -> (usize, usize) {
    let mut score = 0;
    let mut lost = 0;
    for (c, base) in rows {
        let v = c[a].min(c[b]);
        score += v as usize;
        lost += usize::from(*base && v == 5);
    }
    (score, lost)
}

pub(super) fn choose(
    seqs: &[Vec<u8>],
    alts: &[Candidate],
    rows: &[CostRow],
    chosen: (usize, usize),
) -> Option<(usize, usize)> {
    let old = cost(rows, chosen.0, chosen.1).0;
    let total = rows.len();
    let mut best = None;
    for (a, b, f) in alts {
        let (a, b) = (*a, *b);
        let (c, lost) = cost(rows, a, b);
        if c > old + total / 20 || lost * 100 > total * 5 {
            continue;
        }
        let key = (
            c,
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
