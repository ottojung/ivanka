//! A conservative detection margin at the nominal 15% abundance boundary.
//! The score-test scale is heuristic: fragments need not be IID or equally mappable.
pub(super) fn near_boundary(support: usize, total: usize) -> bool {
    if total == 0 || support > total || support * 100 < total * 12 {
        return false;
    }
    let deficit = (15 * total as u64).saturating_sub(100 * support as u64);
    // Three null standard deviations, without floating-point roundoff.
    deficit * deficit <= 9 * total as u64 * 15 * 85
}

/// Keep the measured and missing-evidence counts separate. Only when almost
/// all pairs are classified can a plausible near-boundary component be
/// retained without assigning ambiguous pairs or claiming its true abundance.
fn possible_boundary(counts: [usize; 4], total: usize) -> bool {
    let [unknown, primary, other, _ambiguous] = counts;
    total > 0
        && (primary + other) * 100 >= total * 95
        && other * 100 >= total * 12
        && (other + unknown) * 100 >= total * 15
}

/// At least 100 pairs on the other path alone, and a tenth of those placed.
pub(super) fn exact_enough(exact: usize, placed: usize) -> bool {
    !(exact < 100 || exact * 10 < placed)
}

/// Under two thirds of the pairs placed: the cycle may need repair.
pub(super) fn repair_cycle(placed: usize, total: usize) -> bool {
    placed * 3 < total * 2
}

pub(super) fn accepted(counts: [usize; 4], total: usize, membership: bool) -> bool {
    let assigned = counts[1] + counts[2];
    if counts.iter().sum::<usize>() != total || assigned * 3 < total * 2 || counts[3] * 100 > total
    {
        return false;
    }
    if near_boundary(counts[2], assigned) {
        return true;
    }
    membership && possible_boundary(counts, total)
}

#[cfg(test)]
mod tests;
