//! Append a read-supported redundant terminal copy as an extra contig.
//!
//! A collapsed repeat can leave one contig shaped `[copy][middle][copy][tail]`.
//! Replacing it with the trimmed suffix was measured net-negative in the
//! integrated A/B and reverted, because the terminal copy is still alignable
//! sequence. Emitting the suffix as an additional record keeps the original:
//! the exclusive multi-truth maximum cannot fall, and MiCall still receives
//! the untrimmed seed. Only original reads decide that the terminal junction
//! is unsupported while both boundaries of the internal copy are supported.
//! No reference, truth, case, family or genome size enters the decision.
mod detect;
mod support;
#[cfg(test)]
mod tests_classify;
#[cfg(test)]
mod tests_emit;
#[cfg(test)]
mod tests_fixture;

pub(super) use super::rc;
use super::{Entry, Reads, K};

const WINDOW: usize = 100;
const FLANK: usize = WINDOW / 2;

fn unsupported(sequence: &[u8], length: usize, offset: usize, reads: &Reads) -> bool {
    !support::present(&sequence[length - FLANK..length + FLANK], reads)
        && support::present(&sequence[offset - FLANK..offset + FLANK], reads)
        && support::present(
            &sequence[offset + length - FLANK..offset + length + FLANK],
            reads,
        )
}

pub(in super::super) fn append(entries: &mut Vec<Entry>, reads: &Reads, cap: usize) {
    let original = entries.len();
    for index in 0..original {
        if entries.len() >= cap {
            return;
        }
        let sequence = &entries[index].1;
        let Some((length, offset)) = detect::terminal_copy(sequence) else {
            continue;
        };
        if !unsupported(sequence, length, offset, reads) {
            continue;
        }
        let alternate = sequence[length..].to_vec();
        let key = support::canonical(&alternate);
        if entries.iter().any(|(_, s)| support::canonical(s) == key) {
            continue;
        }
        eprintln!(
            "IVANKA_TERMINAL_ALTERNATE source={} trim={} len={}",
            index + 1,
            length,
            alternate.len()
        );
        entries.push((
            format!(">ivanka_terminal_alt_{} len={}", index + 1, alternate.len()),
            alternate,
        ));
    }
}
