use super::rc;

/// A thin end whose next bases the contig already holds has run round a
/// repeat, so it stops there. In a 500-pair HIV mixture the reads of one
/// long terminal repeat carried the other's end on into the genome again
/// (a 0.86 case fell to 0.65); in a genome whose own ends repeat, an end
/// now stops up to a read's few bases short.
pub(super) fn drop_held(seq: &[u8], right: &mut Vec<u8>, left_rc: &mut Vec<u8>) {
    let held = |next: &[u8]| next.len() >= 20 && seq.windows(next.len()).any(|w| w == next);
    if held(&right[..right.len().min(31)]) {
        right.clear();
    }
    if held(&rc(&left_rc[..left_rc.len().min(31)])) {
        left_rc.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::drop_held;

    #[test]
    fn an_end_whose_next_bases_the_contig_holds_stops() {
        let seq: Vec<u8> = (0..200).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect();
        // Right: the next 31 bases are bases 50..81 of the contig itself.
        let mut right = seq[50..90].to_vec();
        let mut left_rc = b"GGGGCCCCAAAATTTTGGGGCCCCAAAATTTT".to_vec();
        drop_held(&seq, &mut right, &mut left_rc);
        assert!(right.is_empty());
        assert_eq!(left_rc.len(), 32);
    }

    #[test]
    fn a_short_or_new_extension_is_kept() {
        let seq: Vec<u8> = (0..200).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect();
        let mut right = seq[50..60].to_vec();
        let mut left_rc = Vec::new();
        drop_held(&seq, &mut right, &mut left_rc);
        assert_eq!(right.len(), 10);
    }
}
