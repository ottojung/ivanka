use super::order;

fn reads(n: usize) -> Vec<Vec<Vec<u8>>> {
    (0..n)
        .map(|i| {
            let s = format!("{i:08b}").replace('0', "A").replace('1', "C");
            let (r1, r2) = (s.as_bytes().to_vec(), format!("G{s}T").into_bytes());
            vec![r1.clone(), r1.repeat(2), r2.clone(), r2.repeat(2)]
        })
        .collect()
}

#[test]
fn any_input_order_gives_the_same_pair_order() {
    let forward = reads(40);
    let mut backward = forward.clone();
    backward.reverse();
    let mut shuffled = forward.clone();
    shuffled.rotate_left(17);
    let a = order(forward.concat());
    assert_eq!(a, order(backward.concat()));
    assert_eq!(a, order(shuffled.concat()));
}

#[test]
fn pairs_stay_whole_and_none_are_lost() {
    let input = reads(40);
    let out = order(input.concat());
    assert_eq!(out.len(), input.len() * 4);
    let mut got: Vec<_> = out.chunks_exact(4).map(<[_]>::to_vec).collect();
    let mut want = input.clone();
    got.sort();
    want.sort();
    assert_eq!(got, want);
}

#[test]
fn a_prefix_of_a_sorted_file_mixes_both_halves() {
    // A file sorted by strain: a prefix of it would see only the first strain.
    let out = order(reads(200).concat());
    let first_half = out[..4 * 50]
        .chunks_exact(4)
        .filter(|p| p[0][..1] == *b"A")
        .count();
    assert!(
        (10..40).contains(&first_half),
        "{first_half} of 50 from the first half"
    );
}
