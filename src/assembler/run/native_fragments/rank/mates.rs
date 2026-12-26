use super::offer::{offer, Mates};
use super::pair_support::Counts;
use super::Reads;
use std::collections::{HashMap, HashSet};

pub(crate) fn identity<'a>(forward: &'a [u8], reverse: &'a [u8]) -> &'a [u8] {
    if forward <= reverse {
        forward
    } else {
        reverse
    }
}

/// One observed (read, mate) pair for each canonical read identity.
///
/// Identical pairs count once, so a jackpot of identical pairs cannot supply
/// many mates or hidden copies. Of the distinct pairs, the one whose mate
/// identity has the most distinct-pair support wins; ties keep the first.
/// A mate seen in a single pair may carry a sequencing or PCR error, and a
/// fragment merged with it would present that error as new sequence, so the
/// choice must not depend on which pair the read order happens to put first.
pub(crate) fn pairs<'a>(
    reads: &'a Reads,
    support: &Counts<'a>,
) -> HashMap<&'a [u8], (&'a [u8], &'a [u8])> {
    let votes = |id: &[u8]| support.get(id).map_or(0, |&(_, n)| n);
    let mut seen = HashSet::<(&[u8], &[u8])>::new();
    let mut found = Mates::new();
    for observed in reads.seqs.chunks_exact(4) {
        let first = identity(&observed[0], &observed[1]);
        let second = identity(&observed[2], &observed[3]);
        let key = if first <= second {
            (first, second)
        } else {
            (second, first)
        };
        if !seen.insert(key) {
            continue;
        }
        offer(
            &mut found,
            first,
            (&observed[0], &observed[2]),
            votes(second),
        );
        if first != second {
            offer(
                &mut found,
                second,
                (&observed[2], &observed[0]),
                votes(first),
            );
        }
    }
    found
        .into_iter()
        .map(|(id, (pair, _))| (id, pair))
        .collect()
}
