//! Replace the lone primary by its two flanks.
use super::{point, spans, Entry, Reads};

pub(in super::super::super::super) fn collapsed(output: &mut Vec<Entry>, reads: &Reads) {
    let Some((_, sequence)) = output.first() else {
        return;
    };
    let Some(at) = point(&spans(sequence, reads), sequence.len()) else {
        return;
    };
    let (left, right) = sequence.split_at(at);
    eprintln!(
        "IVANKA_COLLAPSED_REPEAT_SPLIT at={at} left={} right={}",
        left.len(),
        right.len()
    );
    *output = vec![
        (format!(">ivanka_1 len={}", left.len()), left.to_vec()),
        (format!(">ivanka_2 len={}", right.len()), right.to_vec()),
    ];
}
