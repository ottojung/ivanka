//! The redundancy shadows at their exact limits (output lock, beta.1 sample).
use super::redundancy::overlap;

fn dna(len: usize, mut x: u64) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

/// Unrelated filler whose first letter differs from `c`, so no word runs on
/// across the join.
fn pad(c: u8) -> Vec<u8> {
    [vec![if c == b'A' { b'C' } else { b'A' }], dna(800, 6)].concat()
}

#[test]
fn a_short_contig_sharing_exactly_85_percent_is_shadowed() {
    let seq = dna(230, 5); // 200 words
    for (n, short) in [(200, true), (199, false)] {
        let (_, _, s, _) = overlap(&seq, &[[&seq[..n], &pad(seq[n])].concat()]);
        assert_eq!(s, short, "{n}");
    }
}

#[test]
fn a_contig_covered_exactly_95_percent_by_the_union_is_shadowed() {
    let seq = dna(230, 5);
    // 95 words on the first retained contig; 95, 94 or 86 on the second.
    for (end, union) in [(220, true), (219, false), (211, false)] {
        let mut before = pad(seq[94]);
        before.reverse();
        let r = [
            [&seq[..125], &pad(seq[125])].concat(),
            [&before, &seq[95..end]].concat(),
        ];
        assert_eq!(overlap(&seq, &r).3, union, "{end}");
    }
}
