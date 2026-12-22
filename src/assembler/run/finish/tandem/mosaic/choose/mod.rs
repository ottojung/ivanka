use super::chain::{self, Chain};
use super::{anchor, index, rc};

mod pair;

/// A crossover between two final contigs: the parent record indices and the
/// homologous chain whose end is the exchange point.
#[derive(Clone, Copy)]
pub(super) struct Junction {
    pub(super) a: usize,
    pub(super) b: usize,
    pub(super) chain: Chain,
}

/// Best junction among the at most three longest contigs. Comparing all
/// pairs rather than only the two longest keeps a partial second haplotype
/// from being paired with a near-duplicate of the first.
pub(super) fn choose(records: &[(String, Vec<u8>)]) -> Option<Junction> {
    let mut order: Vec<usize> = (0..records.len()).collect();
    order.sort_by_key(|&i| std::cmp::Reverse(records[i].1.len()));
    order.truncate(3);
    let mut best: Option<Junction> = None;
    for (at, &a) in order.iter().enumerate() {
        for &b in &order[at + 1..] {
            let Some(chain) = pair::best(&records[a].1, &records[b].1) else {
                continue;
            };
            if best
                .is_none_or(|junction| chain.a1 - chain.a0 > junction.chain.a1 - junction.chain.a0)
            {
                best = Some(Junction { a, b, chain });
            }
        }
    }
    best
}
