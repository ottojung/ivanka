//! Guard two selected contigs that share only a terminal repeat.
//!
//! A repeat-collapsed assembly can emit the two sides of one genome as
//! separate contigs whose facing ends carry copies of the same repeat
//! (for example the two HIV LTR copies). Downstream referenceless
//! stitching can then join them through the repeat into a circular
//! order whose longest linear segment is one side. When exactly two
//! contigs are selected and their facing ends share a long, weakly
//! matching terminal overlap with no other substantial shared
//! sequence, drop the repeated prefix from the second contig so the
//! circular join is no longer available; both pieces remain separately
//! alignable downstream. A strong overlap is not a repeat artifact and
//! is left intact. The decision uses only the selected sequences; no
//! reference or score enters it. Distinct strains share sequence
//! throughout and fail the shared-kmer guard, so they are never
//! trimmed.
pub(super) use super::rc;
use super::Entry;
#[cfg(feature = "terminal-redundancy-alternate-experiment")]
use super::{Reads, K};

#[cfg(feature = "terminal-redundancy-alternate-experiment")]
pub(super) mod alternate;
#[cfg(test)]
mod helpers;
mod overlap;
pub(super) mod pair_join;
mod search;
mod shared;
#[cfg(test)]
mod strain_tests;
#[cfg(test)]
mod tests;

/// Cap on the trimmed prefix: enough to break exact-read support for
/// a chimeric join through the repeat, small enough that the piece
/// keeps essentially all of its alignable sequence.
const MAX_TRIM: usize = 150;

pub(in super::super) fn trim_repeat(entries: &mut Vec<Entry>) {
    if entries.len() != 2 {
        return;
    }
    let seqs = [&entries[0].1, &entries[1].1];
    let Some((net, x, y, len, matches)) = search::best_pair(seqs) else {
        return;
    };
    if net > overlap::MAX_NET {
        return;
    }
    let trim = len.min(MAX_TRIM);
    let trimmed = y[trim..].to_vec();
    eprintln!(
        "IVANKA_REPEAT_TRIMMED overlap={} trim={} net={} identity_pct={} trimmed_len={}",
        len,
        trim,
        net,
        matches * 100 / len,
        trimmed.len()
    );
    *entries = vec![
        (format!(">ivanka_1 len={}", x.len()), x),
        (format!(">ivanka_2 len={}", trimmed.len()), trimmed),
    ];
}
