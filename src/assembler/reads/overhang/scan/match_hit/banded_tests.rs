use super::banded::suffix;

fn contig() -> Vec<u8> {
    (0..120).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect()
}

#[test]
fn a_read_with_a_missing_base_still_yields_its_suffix() {
    let contig = contig();
    let mut read = contig[40..].to_vec();
    read.remove(50);
    read.extend_from_slice(b"TTTTGGGG");
    assert_eq!(suffix(&contig, &read, 40, 0), Some(&b"TTTTGGGG"[..]));
}

#[test]
fn a_read_with_an_inserted_base_still_yields_its_suffix() {
    let contig = contig();
    let mut read = contig[40..].to_vec();
    read.insert(30, b'A');
    read.extend_from_slice(b"CCAT");
    assert_eq!(suffix(&contig, &read, 40, 0), Some(&b"CCAT"[..]));
}

#[test]
fn too_many_edits_or_no_suffix_yield_nothing() {
    let contig = contig();
    // 80 aligned bases allow three edits; four substitutions are too many.
    let mut read = contig[40..].to_vec();
    for i in [5, 25, 45, 65] {
        read[i] = if read[i] == b'A' { b'C' } else { b'A' };
    }
    read.extend_from_slice(b"GG");
    assert_eq!(suffix(&contig, &read, 40, 0), None);
    // A read that ends where the contig ends adds nothing.
    assert_eq!(suffix(&contig, &contig[40..], 40, 0), None);
}
