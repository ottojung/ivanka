use super::{counts, pairs};
use super::{reads, sequence};

fn rc(seq: &[u8]) -> Vec<u8> {
    let flip = |b: &u8| match b {
        b'A' => b'T',
        b'C' => b'G',
        b'G' => b'C',
        _ => b'A',
    };
    seq.iter().rev().map(flip).collect()
}

fn library(order: &[(&[u8], &[u8])]) -> super::Reads {
    let mut data = reads();
    for (first, second) in order {
        data.seqs
            .extend([first.to_vec(), rc(first), second.to_vec(), rc(second)]);
    }
    data
}

#[test]
fn the_mate_with_more_pair_support_wins_whatever_the_order() {
    let (read, other) = (sequence(60, 1), sequence(60, 2));
    let (clean, once) = (sequence(60, 3), sequence(60, 4));
    for order in [
        vec![(&read[..], &once[..]), (&read, &clean), (&other, &clean)],
        vec![(&other[..], &clean[..]), (&read, &clean), (&read, &once)],
    ] {
        let data = library(&order);
        let (support, _) = counts(&data);
        let found = pairs(&data, &support);
        let id = super::mates::identity(&read, &rc(&read)).to_vec();
        let (_, mate) = found[id.as_slice()];
        assert_eq!(
            super::mates::identity(mate, &rc(mate)),
            super::mates::identity(&clean, &rc(&clean))
        );
    }
}

#[test]
fn equally_supported_mates_keep_the_first_pair() {
    let (read, first, second) = (sequence(60, 5), sequence(60, 6), sequence(60, 7));
    let data = library(&[(&read, &first), (&read, &second)]);
    let (support, _) = counts(&data);
    let found = pairs(&data, &support);
    let id = super::mates::identity(&read, &rc(&read)).to_vec();
    assert_eq!(found[id.as_slice()].1, &first[..]);
}
