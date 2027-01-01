//! Finding a contig inside a witness (output lock, beta.1 sample).
use super::{offset, rc};

#[test]
fn a_witness_exactly_as_long_as_the_contig_can_hold_it() {
    let contig = b"ACGTTGCAAGGCTAACCGATTGCA".to_vec();
    assert_eq!(offset(&contig, &contig), Some(0));
    assert_eq!(offset(&rc(&contig), &contig), Some(0));
    assert_eq!(offset(&contig[1..], &contig), None);
}
