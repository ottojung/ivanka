//! Prefer a near-identical peer for its exclusive pair support only when it
//! does not reduce the pair evidence the abundance estimator already explains.
//! Exclusive support alone favours idiosyncratic near-copies; a peer that
//! loses non-primary or total containment is not a better explanation.
mod counts;
mod kmers;
#[cfg(test)]
mod tests;
use counts::Counts;

pub(super) fn prefer(
    contigs: &[Vec<u8>],
    masks: &[u16],
    eligible: &[bool],
    selected: u16,
    primary: usize,
    current: usize,
) -> usize {
    if contigs.len() <= current {
        return current;
    }
    let family = (0..contigs.len())
        .filter(|&i| eligible[i] && selected & (1 << i) == 0)
        .filter(|&i| i == current || kmers::near(&contigs[current], &contigs[i]))
        .collect::<Vec<_>>();
    if family.len() < 2 {
        return current;
    }
    let counts = family
        .iter()
        .map(|&i| Counts::of(masks, i, primary))
        .collect::<Vec<_>>();
    let at = family.iter().position(|&i| i == current).unwrap_or(0);
    let best = (0..family.len())
        .filter(|&j| counts[j].dominates(&counts[at]))
        .max_by_key(|&j| (counts[j].key(), std::cmp::Reverse(family[j])));
    best.map_or(current, |j| family[j])
}
