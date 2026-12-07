use super::helpers::{haplotype, pair, reads};
use super::novel;

fn shared_then_tail() -> (Vec<u8>, Vec<u8>) {
    let base = haplotype(1, 800);
    let mut fresh = base.clone();
    fresh.extend(haplotype(2, 400));
    (base, fresh)
}

#[test]
fn long_shared_block_without_spanning_read_is_rejected() {
    let (base, fresh) = shared_then_tail();
    let all = reads(vec![]);
    let mut contigs = vec![base];
    let mut support = vec![10];
    assert_eq!(
        novel(&all, &mut contigs, &mut support, vec![fresh], vec![5]),
        0
    );
    assert_eq!(contigs.len(), 1);
}

#[test]
fn spanning_read_keeps_shared_block() {
    let (base, fresh) = shared_then_tail();
    let junction = base.len();
    let read = &fresh[junction - 75..junction + 75];
    let all = reads(vec![pair(read, &haplotype(3, 150))]);
    let mut contigs = vec![base];
    let mut support = vec![10];
    assert_eq!(
        novel(&all, &mut contigs, &mut support, vec![fresh], vec![5]),
        1
    );
    assert_eq!(contigs.len(), 2);
}

#[test]
fn short_shared_block_is_ordinary() {
    let base = haplotype(1, 200);
    let mut fresh = base.clone();
    fresh.extend(haplotype(2, 400));
    let all = reads(vec![]);
    let mut contigs = vec![base];
    let mut support = vec![10];
    assert_eq!(
        novel(&all, &mut contigs, &mut support, vec![fresh], vec![5]),
        1
    );
}
