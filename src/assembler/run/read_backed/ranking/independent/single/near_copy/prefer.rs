use super::measure::{exclusive, near_identical, shared_count};
use std::cmp::Reverse;

/// Replace a selected component with zero exclusive pair support by the best
/// mutually near-identical eligible alternative that does have exclusive
/// support. Ties prefer more shared pairs and then the lower component index.
pub(crate) fn prefer(
    selected: &mut [usize],
    contigs: &[Vec<u8>],
    masks: &[u16],
    eligible: &[bool],
    primary: usize,
) {
    let mut taken = 1u16 << primary;
    for slot in selected.iter_mut() {
        let chosen = *slot;
        let prior = taken;
        taken |= 1 << chosen;
        if exclusive(masks, chosen) > 0 {
            continue;
        }
        let best = (0..contigs.len())
            .filter(|&other| other != chosen && eligible[other] && prior & (1 << other) == 0)
            .filter(|&other| near_identical(&contigs[chosen], &contigs[other]))
            .map(|other| {
                (
                    exclusive(masks, other),
                    shared_count(masks, prior, other),
                    Reverse(other),
                    other,
                )
            })
            .filter(|&(own, _, _, _)| own > 0)
            .max();
        let Some((own, shared, _, other)) = best else {
            continue;
        };
        eprintln!(
            "IVANKA_NEAR_COPY refused={chosen} len={} exclusive=0 kept={other} len={} exclusive={own} shared={shared}",
            contigs[chosen].len(),
            contigs[other].len()
        );
        *slot = other;
        taken = prior | (1 << other);
    }
}
