use super::insert::insert;
use super::position::position;
use super::support::{admissible, COPY_CAP};
use super::K;

mod support;

fn genome(len: usize) -> Vec<u8> {
    let mut state = 0x2545_F491_4F6C_DD1Du64;
    (0..len)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state & 3) as usize]
        })
        .collect()
}

fn rc(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|&b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => other,
        })
        .collect()
}

#[test]
fn insert_is_recovered_with_errors() {
    let genome = genome(1000);
    let first = &genome[200..350];
    let mut second = rc(&genome[320..470]);
    second[100] = if second[100] == b'A' { b'C' } else { b'A' };
    assert_eq!(insert(first, &second), Some(270));
}

#[test]
fn non_overlapping_mates_have_no_insert() {
    let genome = genome(2000);
    assert_eq!(insert(&genome[0..150], &rc(&genome[1200..1350])), None);
}

#[test]
fn both_strand_orientations_of_one_fragment_collide() {
    let offset = 77;
    assert_eq!(position(offset, 270), position(270 - K - offset, 270));
    assert_ne!(position(offset, 270), position(offset + 1, 270));
}
