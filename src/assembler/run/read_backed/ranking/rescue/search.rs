use super::support;
use std::cmp::Reverse;

pub(super) fn choose(seqs: &[Vec<u8>], eligible: &[bool], masks: &[u16]) -> Option<(usize, usize)> {
    let total = masks.len();
    let placed = masks.iter().filter(|&&m| m != 0).count();
    if total == 0 || placed * 2 < total {
        return None;
    }
    let baseline = masks.iter().filter(|&&m| m & 1 != 0).count();
    let hist = support::histogram(masks);
    #[cfg(feature = "haplotype-owner-exchange")]
    let owners = super::owner::Owners::new(seqs);
    let mut best = None;
    for a in 0..seqs.len() {
        for b in a + 1..seqs.len() {
            let (x, y) = (seqs[a].len(), seqs[b].len());
            if !eligible[a] || !eligible[b] || x.min(y) * 5 < x.max(y) * 4 {
                continue;
            }
            let fit = support::fit(&hist, a, b);
            if fit.union * 100 < placed * 90 || fit.smaller * 100 < total * 10 {
                continue;
            }
            let novel = support::novel(&fit, total, baseline, a == 0);
            let split =
                fit.lost * 100 <= baseline * 5 && support::split(&seqs[0], &seqs[a], &seqs[b]);
            #[cfg(feature = "haplotype-owner-exchange")]
            let lost_replacement = a != 0 && !split && !owners.exchange(a, b);
            #[cfg(not(feature = "haplotype-owner-exchange"))]
            let lost_replacement =
                cfg!(feature = "haplotype-owner-experiment") && a != 0 && fit.lost > 0;
            if (!novel && !split) || lost_replacement {
                continue;
            }
            #[cfg(feature = "haplotype-owner-margin")]
            let margin = owners.margin(a, b);
            #[cfg(not(feature = "haplotype-owner-margin"))]
            let margin = 0i64;
            let key = (margin, fit.union, fit.smaller, Reverse((x + y, a, b)));
            best = best.max(Some(key));
        }
    }
    best.map(|(_, _, _, Reverse((_, a, b)))| (a, b))
}

#[cfg(test)]
mod tests;
#[cfg(all(test, feature = "haplotype-owner-exchange"))]
mod tests_owner;
