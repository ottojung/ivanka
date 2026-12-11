//! Feature-gated replacement of a fused primary by its two flanks.
use super::detect::{junction, window_junction};
use super::profile::{read_width, spans};
use super::{Entry, Reads};

pub(in super::super::super) fn emit(output: &mut Vec<Entry>, reads: &Reads) {
    let Some((_, sequence)) = output.first() else {
        return;
    };
    let evidence = spans(sequence, reads);
    let (point, method) = match junction(&evidence, sequence.len()) {
        Some(point) => (point, "point"),
        None => match window_junction(&evidence, sequence.len(), read_width(reads)) {
            Some(point) => (point, "window"),
            None => return,
        },
    };
    let (left, right) = sequence.split_at(point);
    eprintln!(
        "IVANKA_FUSION_SPLIT at={point} left={} right={} method={method}",
        left.len(),
        right.len()
    );
    *output = vec![
        (format!(">ivanka_split_1 len={}", left.len()), left.to_vec()),
        (
            format!(">ivanka_split_2 len={}", right.len()),
            right.to_vec(),
        ),
    ];
}
