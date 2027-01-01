use super::suffix;

fn contig() -> Vec<u8> {
    (0..120).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect()
}

#[test]
fn a_read_whose_start_differs_is_refused_whatever_its_seed() {
    let contig = contig();
    // The read's first 40 overlap bases belong to something else; its last
    // 40 match the contig end. Aligned from where the read starts on the
    // contig, that is far more than one edit in 25.
    let mut read = b"GATTACAGATTACAGATTACAGATTACAGATTACAGATTA".to_vec();
    read.extend_from_slice(&contig[80..]);
    read.extend_from_slice(b"CCAT");
    assert_eq!(suffix(&contig, &read, 40, 0), None);
}

#[test]
fn a_thin_end_takes_no_read_that_shares_only_its_last_words() {
    let contig = contig();
    let mut read = b"GATTACAGATTACAGATTACAGATTACAGATTACAGATTA".to_vec();
    read.extend_from_slice(&contig[80..]);
    read.extend_from_slice(b"CCAT");
    let rule = crate::assembler::reads::overhang::scan::match_hit::Rule {
        tolerant: true,
        thin: true,
        gapped: true,
    };
    // Seeded by a word 30 bases before the end, the read still starts at
    // contig position 40, and its unrelated start is counted.
    assert_eq!(
        crate::assembler::reads::overhang::scan::match_hit::matching_suffix(
            &contig, &read, 90, 50, rule
        ),
        None
    );
    // The same read with its start matching is taken.
    let mut good = contig[40..].to_vec();
    good.extend_from_slice(b"CCAT");
    assert_eq!(
        crate::assembler::reads::overhang::scan::match_hit::matching_suffix(
            &contig, &good, 90, 50, rule
        ),
        Some(&b"CCAT"[..])
    );
}
