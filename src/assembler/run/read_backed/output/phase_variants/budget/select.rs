//! Allocate the per-case attribution budget over the ranked candidates.

use super::gate;
use super::rank::ranked;

/// Share of candidate windows, summed over one append call, that may be
/// admitted without being explained by the candidate's own best single parent.
const ATTRIBUTION_BUDGET: f64 = 0.5;

/// Decide which attested variants may be appended, respecting `slots`.
///
/// `variants` is the whole novel family in call order. The returned mask has
/// one entry per variant, true only for attested variants selected by the
/// budget. The walk is by descending best-parent attribution, so a
/// worse-attributed candidate can never take the place of a better one.
pub(super) fn select(
    variants: &[(Vec<u8>, bool)],
    base: &[(String, Vec<u8>)],
    slots: usize,
) -> Vec<bool> {
    let mut chosen: Vec<usize> = Vec::new();
    let mut spent = 0.0f64;
    for candidate in ranked(variants, base) {
        let cost = candidate.union - candidate.best;
        if spent + cost > ATTRIBUTION_BUDGET + 1e-12 {
            eprintln!(
                "IVANKA_NOVEL_APPEND budget_reject len={} best={:.4} union={:.4} spent={spent:.4}",
                variants[candidate.index].0.len(),
                candidate.best,
                candidate.union
            );
            continue;
        }
        let chained = chosen
            .iter()
            .any(|&j| gate::shares(&variants[candidate.index].0, &variants[j].0));
        if chained {
            eprintln!(
                "IVANKA_NOVEL_APPEND chain_reject len={}",
                variants[candidate.index].0.len()
            );
            continue;
        }
        if chosen.len() >= slots {
            eprintln!(
                "IVANKA_NOVEL_APPEND slot_reject len={}",
                variants[candidate.index].0.len()
            );
            continue;
        }
        spent += cost;
        chosen.push(candidate.index);
    }
    let mut mask = vec![false; variants.len()];
    for index in chosen {
        mask[index] = true;
    }
    mask
}
