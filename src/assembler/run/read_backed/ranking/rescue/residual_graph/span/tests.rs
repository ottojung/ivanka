use super::{cycles, span};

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

fn diverged(seq: &[u8], every: usize) -> Vec<u8> {
    let mut out = seq.to_vec();
    for i in (0..out.len()).step_by(every) {
        out[i] = if out[i] == b'A' { b'C' } else { b'A' };
    }
    out
}

#[test]
fn a_walk_past_its_own_start_spans_one_genome() {
    let g = genome(9600, 7);
    let mut walked = g.clone();
    // The read-on comes from another strain, about 3% different.
    walked.extend_from_slice(&diverged(&g[..3900], 33));
    assert!(span(&walked).abs_diff(9600) <= 100);
    let other = genome(9500, 9);
    let cut = cycles(&[walked.clone(), other.clone()]).unwrap();
    assert_eq!(cut[0], walked[..span(&walked)]);
    assert_eq!(cut[1], other);
}

#[test]
fn a_complete_genome_keeps_both_copies_of_its_terminal_repeat() {
    let g = genome(9100, 3);
    let mut full = g.clone();
    full.extend_from_slice(&g[..600]);
    assert_eq!(span(&full), full.len());
    // Another strain's copy past its own repeat is cut where it differs.
    let mut walked = full.clone();
    walked.extend_from_slice(&diverged(&g[600..3000], 25));
    assert!(span(&walked).abs_diff(full.len()) <= 100);
}

#[test]
fn homologous_copies_in_tandem_keep_their_length() {
    let g = genome(9600, 7);
    let mut both = g.clone();
    both.extend_from_slice(&diverged(&g, 30));
    assert_eq!(span(&both), both.len());
    assert_eq!(span(&g), g.len());
    assert_eq!(span(b"ACGT"), 4);
    assert!(cycles(&[g, both]).is_none());
}
