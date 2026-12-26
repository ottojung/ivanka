use super::{comparable, span};

fn genome(n: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..n)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect()
}

#[test]
fn a_walk_past_its_own_start_spans_one_genome() {
    let g = genome(9600, 7);
    let mut walked = g.clone();
    walked.extend_from_slice(&g[..3500]);
    assert_eq!(span(&walked), 9600);
    assert!(comparable(&walked, &genome(9500, 9)));
    assert!(!comparable(
        &walked[..9600 + 3500],
        &genome(9600 * 4 / 5 - 600, 9)
    ));
}

#[test]
fn homologous_copies_in_tandem_keep_their_length() {
    let g = genome(9600, 7);
    let mut strain = g.clone();
    for i in (0..strain.len()).step_by(30) {
        strain[i] = if strain[i] == b'A' { b'C' } else { b'A' };
    }
    let mut both = g.clone();
    both.extend_from_slice(&strain);
    assert_eq!(span(&both), both.len());
    assert_eq!(span(&g), g.len());
    assert_eq!(span(b"ACGT"), 4);
}
