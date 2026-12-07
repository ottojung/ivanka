use super::{encode, Reads, K};
pub(super) const SPAN: usize = 125;
const FIRST_ANCHOR: usize = 48;
const LAST_ANCHOR: usize = 59;

/// A sampled original read must cover the *whole* window.
pub(super) fn present(window: &[u8], reads: &Reads) -> bool {
    if window.len() < LAST_ANCHOR + K {
        return false;
    }
    // Twelve consecutive anchors cover every phase of the read index.
    for offset in FIRST_ANCHOR..=LAST_ANCHOR {
        let Some(anchor) = encode(&window[offset..offset + K]) else {
            continue;
        };
        let Some(hits) = reads.index.get(&anchor) else {
            continue;
        };
        for hit in hits {
            let Some(start) = usize::from(hit.pos).checked_sub(offset) else {
                continue;
            };
            if reads.seqs[hit.read as usize].get(start..start + window.len()) == Some(window) {
                return true;
            }
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn short_window_is_rejected_before_anchor_slicing() {
        let read = vec![b'A'; 100];
        let reads = Reads {
            seqs: vec![read.clone()],
            index: Default::default(),
            seed_counts: Default::default(),
            max_read_len: read.len(),
            overlength_rejections: Default::default(),
            overhang_cache: Default::default(),
        };
        assert!(!present(&read[..LAST_ANCHOR + K - 1], &reads));
    }
}
