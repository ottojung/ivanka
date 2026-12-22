use super::pair_prefix::{key, PREFIX};

fn pair(left: &[u8], right: &[u8]) -> Vec<Vec<u8>> {
    vec![left.to_vec(), left.to_vec(), right.to_vec(), right.to_vec()]
}

fn left() -> Vec<u8> {
    b"ACGTACGTACGTACGTACGT".to_vec()
}

fn right() -> Vec<u8> {
    b"TTTTGGGGCCCCAAAATTTT".to_vec()
}

#[test]
fn mate_swap_shares_the_key() {
    assert_eq!(key(&pair(&left(), &right())), key(&pair(&right(), &left())));
}

#[test]
fn one_shared_endpoint_stays_distinct() {
    assert_ne!(key(&pair(&left(), &right())), key(&pair(&left(), b"GGGG")));
}

#[test]
fn short_prefix_cannot_collide_with_a_longer_one() {
    assert_ne!(key(&pair(b"AC", &right())), key(&pair(b"ACGT", &right())));
}

#[test]
fn bases_after_the_prefix_do_not_split_a_key() {
    let mut longer = left();
    longer.extend_from_slice(b"GGGG");
    assert_eq!(key(&pair(&left(), &right())), key(&pair(&longer, &right())));
}

#[test]
fn prefix_constant_is_the_sealed_twenty() {
    assert_eq!(PREFIX, 20);
}
